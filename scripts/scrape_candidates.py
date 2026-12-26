"""PS候補生（data/candidates.csv）の数字を毎日取得し、data/candidates_history.csv に記録する（2026-12-27〜）。

PS選手のデータ（data/history.csv など）とは混ぜない。候補生のページ（site/candidates.html）の元データ。
名簿は PS候補生のチャットが `Claude outputs/共有_PS候補生/PS候補生/candidates.csv` に作り、選手データのチャットが
data/candidates.csv に写す。

取るもの:
    x_followers          … X のフォロワー数（FxTwitter API。scrape_x.py と同じ取り方）
    youtube_subscribers  … YouTube の登録者数（YouTube Data API の channels.list）
    yt_live_30d_count    … 直近30日のライブ配信の回数
    yt_live_30d_hours    … 直近30日のライブ配信の時間（時間）
    yt_live_30d_views    … 直近30日のライブ配信の再生数の合計
    yt_video_30d_count   … 直近30日の投稿動画（ライブ以外）の本数
    yt_video_30d_views   … 直近30日の投稿動画の再生数の合計
YouTube は「アップロード」の再生リストの新しい50本を playlistItems.list で読み、videos.list で詳細を取る。
1人あたり1日3〜4ユニット（59人で200ユニットほど）。search.list（1回100ユニット）は使わない。
@ の URL（https://www.youtube.com/@xxx）は channels.list の forHandle でチャンネルIDに直し、
data/candidates_state.json に覚えておく（2回目からは問い合わせない）。

出力: data/candidates_history.csv（date, player_name, metric, value）。同じ日に何度動かしても、その日の行を置き換える。
取れなかった項目は書かない（前の日の値はそのまま残る）。
data/candidates_videos.json: 候補生ごとの投稿（ライブ配信のアーカイブと動画）。初回はすべてさかのぼり、その後は新しい50本を足す。候補生の個人ページ
（site/candidate.html）の配信の一覧に使う。取れた候補生の分だけ置き換え、取れなかった候補生は前回の分を残す（2026-12-27〜）。
"""
import csv
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone

import requests

from common import DATA_DIR, today_str
from scrape_x import fetch_followers

CANDIDATES_CSV = os.path.join(DATA_DIR, "candidates.csv")
HISTORY_CSV = os.path.join(DATA_DIR, "candidates_history.csv")
STATE_JSON = os.path.join(DATA_DIR, "candidates_state.json")
VIDEOS_JSON = os.path.join(DATA_DIR, "candidates_videos.json")
FIELDS = ["date", "player_name", "metric", "value"]
YT = "https://www.googleapis.com/youtube/v3/"
X_INTERVAL_SEC = 1.0
X_RETRY_WAIT_SEC = 60
DAYS = 30


def load_candidates():
    if not os.path.exists(CANDIDATES_CSV):
        return []
    with open(CANDIDATES_CSV, encoding="utf-8-sig", newline="") as f:
        return [r for r in csv.DictReader(f) if (r.get("player_name") or "").strip()]


def load_state():
    if os.path.exists(STATE_JSON):
        with open(STATE_JSON, encoding="utf-8") as f:
            return json.load(f)
    return {"channel_ids": {}}


def yt_get(endpoint, params, key):
    resp = requests.get(YT + endpoint, params={**params, "key": key}, timeout=30)
    resp.raise_for_status()
    return resp.json()


def channel_id_of(url, state, key):
    """YouTube の URL からチャンネルID（UC...）を返す。@ の URL は forHandle で問い合わせて覚えておく。"""
    url = (url or "").strip()
    if not url:
        return None
    m = re.search(r"/channel/(UC[\w-]{22})", url)
    if m:
        return m.group(1)
    m = re.search(r"/@([^/?#]+)", url)
    if not m:
        return None
    handle = requests.utils.unquote(m.group(1))
    cache = state.setdefault("channel_ids", {})
    if handle in cache:
        return cache[handle]
    data = yt_get("channels", {"part": "id", "forHandle": "@" + handle}, key)
    items = data.get("items") or []
    cid = items[0]["id"] if items else None
    if cid:
        cache[handle] = cid
    return cid


def parse_duration(iso):
    """ISO 8601 の長さ（PT1H2M3S）を秒にする。"""
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    if not m:
        return 0
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + s


# 初めての候補生（とチャンネルが変わった候補生）は、投稿をすべてさかのぼって読む（2026-12-27 利用者「配信の記録とかも初回は全部取れよ」）。
# 2回目からは新しい50本だけ読み、前の記録に足す（再生数はその50本だけ新しくなる）。
# さかのぼるのは1チャンネル最大 FULL_MAX_PAGES ページ（50本ずつ）。1回の実行でさかのぼりに使うのは最大 FULL_BUDGET ユニットで、
# 超えた分の候補生は次の実行でさかのぼる（YouTube Data API の1日の上限 10,000 ユニットを PS選手の取得と分け合うため）。
FULL_MAX_PAGES = 40
FULL_BUDGET = 3000


def video_row(v):
    """videos.list の1件を記録の形にする。配信中・予約中は None。"""
    sn = v.get("snippet") or {}
    if sn.get("liveBroadcastContent") in ("live", "upcoming"):
        return None
    views = int((v.get("statistics") or {}).get("viewCount") or 0)
    lsd = v.get("liveStreamingDetails") or {}
    dur = parse_duration((v.get("contentDetails") or {}).get("duration"))
    if lsd.get("actualStartTime"):
        st_ = datetime.fromisoformat(lsd["actualStartTime"].replace("Z", "+00:00"))
        en = lsd.get("actualEndTime")
        sec = (datetime.fromisoformat(en.replace("Z", "+00:00")) - st_).total_seconds() if en else dur
        return {"id": v["id"], "title": sn.get("title", ""), "at": lsd["actualStartTime"], "sec": int(max(0, sec)),
                "views": views, "live": True}
    return {"id": v["id"], "title": sn.get("title", ""), "at": sn.get("publishedAt", ""), "sec": dur,
            "views": views, "live": False}


def youtube_metrics(cands, state, key, old_videos, videos_out):
    """{player_name: {metric: value}} を返す。videos_out に {player_name: {channel, full, items}} を入れる。"""
    out = {}
    ids = {}
    for c in cands:
        try:
            cid = channel_id_of(c.get("youtube_url"), state, key)
        except Exception as e:
            print(f"[candidates] youtube id {c['player_name']}: {e!r}", file=sys.stderr)
            cid = None
        if cid:
            ids[cid] = c["player_name"]
    since = (datetime.now(timezone.utc) - timedelta(days=DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    used = 0  # さかのぼりに使ったユニット
    cid_list = list(ids)
    for i in range(0, len(cid_list), 50):
        batch = cid_list[i:i + 50]
        try:
            data = yt_get("channels", {"part": "statistics,contentDetails", "id": ",".join(batch)}, key)
        except Exception as e:
            print(f"[candidates] channels.list: {e!r}", file=sys.stderr)
            continue
        for item in data.get("items") or []:
            cid = item["id"]
            name = ids.get(cid)
            if not name:
                continue
            m = out.setdefault(name, {})
            st = item.get("statistics") or {}
            if not st.get("hiddenSubscriberCount") and st.get("subscriberCount") is not None:
                m["youtube_subscribers"] = int(st["subscriberCount"])
            uploads = ((item.get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads")
            if not uploads:
                continue
            prev = old_videos.get(name)
            if not isinstance(prev, dict) or prev.get("channel") != cid:
                prev = None
            full = not (prev and prev.get("full")) and used < FULL_BUDGET
            try:
                vids, token, pages = [], None, 0
                while True:
                    params = {"part": "contentDetails", "playlistId": uploads, "maxResults": 50}
                    if token:
                        params["pageToken"] = token
                    pl = yt_get("playlistItems", params, key)
                    pages += 1
                    vids += [x["contentDetails"]["videoId"] for x in pl.get("items") or [] if (x.get("contentDetails") or {}).get("videoId")]
                    token = pl.get("nextPageToken")
                    if not full or not token or pages >= FULL_MAX_PAGES:
                        break
                fetched = []
                for j in range(0, len(vids), 50):
                    vd = yt_get("videos", {"part": "contentDetails,statistics,liveStreamingDetails,snippet",
                                           "id": ",".join(vids[j:j + 50])}, key)
                    fetched += [r for r in (video_row(v) for v in vd.get("items") or []) if r]
                if full:
                    used += pages * 2
                    items = {r["id"]: r for r in fetched}
                else:
                    items = {r["id"]: r for r in (prev["items"] if prev else [])}
                    items.update({r["id"]: r for r in fetched})
                rows = sorted(items.values(), key=lambda x: x["at"], reverse=True)
                videos_out[name] = {"channel": cid, "full": bool(full or (prev and prev.get("full"))), "items": rows}
                live = [r for r in rows if r["live"] and r["at"] >= since]
                video = [r for r in rows if not r["live"] and r["at"] >= since]
                m.update({"yt_live_30d_count": len(live), "yt_live_30d_hours": round(sum(r["sec"] for r in live) / 3600, 1),
                          "yt_live_30d_views": sum(r["views"] for r in live), "yt_video_30d_count": len(video),
                          "yt_video_30d_views": sum(r["views"] for r in video)})
            except Exception as e:
                print(f"[candidates] videos {name}: {e!r}", file=sys.stderr)
    print(f"[candidates] youtube full backfill units: {used}")
    return out


def x_metrics(cands):
    out = {}
    targets = [c for c in cands if (c.get("x_handle") or "").strip().lstrip("@")]
    missed = []
    for c in targets:
        v = fetch_followers(c["x_handle"].strip().lstrip("@"))
        if v is None:
            missed.append(c)
        else:
            out[c["player_name"]] = v
        time.sleep(X_INTERVAL_SEC)
    if missed:
        time.sleep(X_RETRY_WAIT_SEC)
        for c in missed:
            v = fetch_followers(c["x_handle"].strip().lstrip("@"))
            if v is not None:
                out[c["player_name"]] = v
            time.sleep(X_INTERVAL_SEC)
    print(f"[candidates] x: {len(out)}/{len(targets)}")
    return out


def write_history(date_str, rows):
    old = []
    if os.path.exists(HISTORY_CSV):
        with open(HISTORY_CSV, encoding="utf-8", newline="") as f:
            old = [r for r in csv.DictReader(f) if r["date"] != date_str]
    with open(HISTORY_CSV, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for r in old + rows:
            w.writerow(r)


def main():
    cands = load_candidates()
    if not cands:
        print("[candidates] data/candidates.csv が無いか空なので何もしない")
        return
    date_str = today_str()
    state = load_state()
    rows = []
    for name, v in x_metrics(cands).items():
        rows.append({"date": date_str, "player_name": name, "metric": "x_followers", "value": v})
    key = os.environ.get("YOUTUBE_API_KEY")
    if key:
        videos = {}
        old = {}
        if os.path.exists(VIDEOS_JSON):
            with open(VIDEOS_JSON, encoding="utf-8") as f:
                old = json.load(f).get("players", {})
        yt = youtube_metrics(cands, state, key, old, videos)
        names = {c["player_name"] for c in cands}
        merged = {n: v for n, v in old.items() if n in names}
        merged.update(videos)
        with open(VIDEOS_JSON, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"updated": date_str, "players": merged}, f, ensure_ascii=False, separators=(",", ":"))
        for name, ms in yt.items():
            for k, v in ms.items():
                rows.append({"date": date_str, "player_name": name, "metric": k, "value": v})
        print(f"[candidates] youtube: {len(yt)} channels")
    else:
        print("[candidates] YOUTUBE_API_KEY が無いので YouTube は取らない", file=sys.stderr)
    if rows:
        write_history(date_str, rows)
    with open(STATE_JSON, "w", encoding="utf-8", newline="\n") as f:
        json.dump(state, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")
    print(f"[candidates] wrote {len(rows)} rows for {date_str}")


if __name__ == "__main__":
    main()
