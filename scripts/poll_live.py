"""配信中の同時接続数（同接）を数分おきに記録し、配信1本ごとの平均同接・最大同接・視聴時間を作る。

過去の配信の同接は、YouTube・Twitch・Bilibili のどれも公式には提供していない。正確に集めるには
配信中に自分たちで記録するしかないため、GitHub Actions（.github/workflows/live-poll.yml）で
1時間ごとに起動し、約57分間、POLL_INTERVAL 秒おきに全選手の配信状況を読む（2026-11-29〜）。

取得元（すべて公式の公開API）:
    YouTube  … 各チャンネルの動画フィード（RSS、APIの消費なし）で新しい動画IDを見つけ、
               videos.list（part=snippet,liveStreamingDetails、50本まで1ユニット）で
               配信中かどうかと concurrentViewers を読む。環境変数 YOUTUBE_API_KEY が必要。
               1回の確認で1ユニット、1日およそ700ユニット（上限は1日1万）。
    Twitch   … Helix API の Get Streams（user_login を最大100件まとめて1回）。viewer_count を読む。
               環境変数 TWITCH_CLIENT_ID / TWITCH_CLIENT_SECRET が必要（無ければTwitchだけ飛ばす）。
    Bilibili … 配信ルームの公開API（キー不要）。Bilibili は配信中の正確な同接を公開していないため、
               次の3つをそのまま記録する。
                 online   … room/v1/Room/get_info の online（ルームに表示される人気値）
                 watched  … getH5InfoByRoom の watched_show.num（その配信を見た人数の累計「〇人看过」）
                 onlineNum… getOnlineGoldRank の onlineNum（視聴者一覧に出る、今いる視聴者の人数）

配信の終わりの判定:
    YouTube は actualEndTime が入った時点。Twitch と Bilibili は、配信中の一覧から2回続けて消えた時点。

保存先（コミットを増やさないため、リポジトリには直接書かない）:
    <STATE_DIR>/state.json    … 配信中のセッションと、YouTube の確認対象の動画ID
    <STATE_DIR>/sessions.json … 終わった配信（直近 KEEP_DAYS 日分）
    STATE_DIR はワークフローの actions/cache で次の実行に引き継ぐ。毎日の更新（daily-update.yml）が
    同じキャッシュを読み、merge_live_sessions.py で data/live_sessions/YYYY-MM.json（配信開始日の月ごと）に
    取り込んでコミットする。

セッションの形式（sessions.json / data/live_sessions/YYYY-MM.json の "sessions" の1件）:
    {key, platform, player_name, team_tag, channel, id, title, started_at, ended_at,
     duration_sec, samples: [[開始からの秒, 値], ...], avg_viewers, peak_viewers, viewer_hours,
     coverage, extra}
    avg_viewers は記録した値の時間加重平均。前後の記録の間が GAP_LIMIT 秒を超える区間は数えない。
    coverage は記録できた時間 ÷ 配信時間（1に近いほど取りこぼしが少ない）。
    Bilibili は samples の値に onlineNum を使い、extra に online と watched の推移と最終値を入れる。
"""
import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

import requests

from common import DATA_DIR, load_players

STATE_DIR = os.environ.get("LIVE_STATE_DIR") or os.path.join(os.path.dirname(DATA_DIR), "live_state")
STATE_JSON = os.path.join(STATE_DIR, "state.json")
SESSIONS_JSON = os.path.join(STATE_DIR, "sessions.json")
REPO_SESSIONS_DIR = os.path.join(DATA_DIR, "live_sessions")
KEEP_DAYS = 14                   # キャッシュに残す「終わった配信」の日数（毎日の更新でリポジトリに取り込み済み）

RUN_SECONDS = int(os.environ.get("LIVE_RUN_SECONDS", str(57 * 60)))
POLL_INTERVAL = int(os.environ.get("LIVE_POLL_INTERVAL", "120"))
RSS_INTERVAL = 10 * 60           # YouTube のフィードを読み直す間隔
GAP_LIMIT = 10 * 60              # これより長い記録の空白は平均の計算に入れない
CANDIDATE_DAYS = 3               # フィードに出てから何日までの動画を確認対象にするか
UPCOMING_DAYS = 7                # 予約枠（upcoming）を何日先まで追うか
MISS_LIMIT = 2                   # Twitch / Bilibili で何回続けて消えたら終わりとみなすか
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"

YT_API = "https://www.googleapis.com/youtube/v3/videos"
YT_RSS = "https://www.youtube.com/feeds/videos.xml?channel_id={}"
ATOM = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}


def now():
    return time.time()


def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def log(*a):
    print(f"[live {datetime.now(timezone.utc).strftime('%H:%M:%S')}]", *a, flush=True)


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, path)


def targets():
    yt, tw, bb = {}, {}, {}
    for p in load_players():
        info = {"player_name": p["player_name"], "team_tag": p["team_tag"]}
        m = re.search(r"/channel/([A-Za-z0-9_-]+)", p.get("youtube_url") or "")
        if m:
            yt[m.group(1)] = info
        m = re.search(r"twitch\.tv/([A-Za-z0-9_]+)", p.get("twitch_url") or "")
        if m:
            tw[m.group(1).lower()] = info
        m = re.search(r"space\.bilibili\.com/(\d+)", p.get("bilibili_url") or "")
        if m:
            bb[m.group(1)] = info  # キーはBilibiliのユーザーID（mid）。配信ルームの番号は bilibili_rooms() で引く
    return yt, tw, bb


def bilibili_rooms(state, bb_mids):
    """ユーザーID（mid）から配信ルームの番号を引く。一度引いたものは state に残す。"""
    rooms = state.setdefault("bb_rooms", {})
    out = {}
    for mid, info in bb_mids.items():
        if mid not in rooms:
            try:
                d = bb_get("https://api.live.bilibili.com/room/v1/Room/getRoomInfoOld", {"mid": mid})
                if d.get("roomid"):
                    rooms[mid] = str(d["roomid"])
            except (requests.RequestException, RuntimeError, ValueError) as e:
                log("bilibili room lookup error", mid, e)
        if mid in rooms:
            out[rooms[mid]] = {**info, "mid": mid}
    return out


# ---------------------------------------------------------------- 集計

def summarize(sess):
    """samples から平均同接・最大同接・視聴時間・記録率を計算して sess に書き込む。"""
    s = sess["samples"]
    dur = sess.get("duration_sec") or 0
    total_w = weighted = 0.0
    for i, (t, v) in enumerate(s):
        # 各記録の値を、前後の記録との中間点までの区間の値とみなす（空白が長い区間は数えない）
        left = (t - s[i - 1][0]) / 2 if i > 0 else POLL_INTERVAL / 2
        right = (s[i + 1][0] - t) / 2 if i + 1 < len(s) else POLL_INTERVAL / 2
        w = (left if left * 2 <= GAP_LIMIT else POLL_INTERVAL / 2) + (right if right * 2 <= GAP_LIMIT else POLL_INTERVAL / 2)
        total_w += w
        weighted += v * w
    avg = weighted / total_w if total_w else None
    sess["avg_viewers"] = round(avg, 1) if avg is not None else None
    sess["peak_viewers"] = max((v for _, v in s), default=None)
    sess["viewer_hours"] = round(avg * dur / 3600, 1) if avg is not None and dur else None
    sess["coverage"] = round(min(total_w, dur) / dur, 3) if dur else None
    return sess


def finish(state, done, key, ended_ts):
    sess = state["active"].pop(key)
    sess["ended_at"] = iso(ended_ts)
    sess["duration_sec"] = max(0, int(ended_ts - parse_ts(sess["started_at"])))
    sess.pop("misses", None)
    sess.pop("last_seen", None)
    if sess["platform"] == "bilibili":
        finalize_bilibili_extra(sess)
    done[key] = summarize(sess)
    log("finished", key, sess["player_name"], sess["duration_sec"], "sec avg", sess["avg_viewers"], "peak", sess["peak_viewers"])


def add_sample(state, key, base, value, ts, extra=None):
    sess = state["active"].get(key)
    if sess is None:
        sess = {**base, "key": key, "samples": [], "extra": {}}
        state["active"][key] = sess
        log("started", key, sess["player_name"], sess.get("title", "")[:40])
    sess["title"] = base.get("title") or sess.get("title")
    offset = int(ts - parse_ts(sess["started_at"]))
    if value is not None:
        sess["samples"].append([offset, int(value)])
    if extra:  # 補足の値は、前回と変わったときだけ記録する
        for k, v in extra.items():
            series = sess["extra"].setdefault(k, [])
            if v is not None and (not series or series[-1][1] != v):
                series.append([offset, v])
    sess["last_seen"] = ts
    sess["misses"] = 0


# ---------------------------------------------------------------- YouTube

def refresh_youtube_candidates(state, yt_targets):
    cands = state.setdefault("yt_candidates", {})
    limit = now() - CANDIDATE_DAYS * 86400
    ok = 0
    for cid in yt_targets:
        try:
            r = requests.get(YT_RSS.format(cid), timeout=20, headers={"User-Agent": UA})
            if r.status_code != 200:
                continue
            root = ET.fromstring(r.content)
        except (requests.RequestException, ET.ParseError):
            continue
        ok += 1
        for e in root.findall("a:entry", ATOM):
            vid = e.findtext("yt:videoId", namespaces=ATOM)
            pub = e.findtext("a:published", namespaces=ATOM)
            if not vid or not pub or vid in state.setdefault("yt_closed", {}):
                continue
            if parse_ts(pub) >= limit and vid not in cands:
                cands[vid] = {"channel_id": cid, "first_seen": iso(now())}
    state["rss_checked_at"] = now()
    log(f"rss ok {ok}/{len(yt_targets)} candidates {len(cands)}")


def poll_youtube(state, done, yt_targets, api_key):
    cands = state.setdefault("yt_candidates", {})
    closed = state.setdefault("yt_closed", {})
    # 配信中のセッションを優先し、50本を超えたら新しく見つけたものから確認する
    newest = sorted(cands, key=lambda v: cands[v]["first_seen"], reverse=True)
    ids = ([v for v in newest if f"yt:{v}" in state["active"]] + [v for v in newest if f"yt:{v}" not in state["active"]])[:50]
    if not ids:
        return
    r = requests.get(YT_API, params={"part": "snippet,liveStreamingDetails", "id": ",".join(ids),
                                     "maxResults": 50, "key": api_key}, timeout=30)
    if r.status_code != 200:
        log("youtube HTTP", r.status_code, r.text[:200])
        return
    ts = now()
    items = {it["id"]: it for it in r.json().get("items", [])}
    for vid in ids:
        it = items.get(vid)
        key = f"yt:{vid}"
        if it is None:  # 削除・非公開
            if key in state["active"]:
                finish(state, done, key, state["active"][key]["last_seen"])
            cands.pop(vid, None)
            closed[vid] = iso(ts)
            continue
        sn, lsd = it.get("snippet") or {}, it.get("liveStreamingDetails")
        kind = sn.get("liveBroadcastContent")
        if not lsd:  # 通常の動画
            cands.pop(vid, None)
            closed[vid] = iso(ts)
            continue
        if lsd.get("actualEndTime"):
            if key in state["active"]:
                finish(state, done, key, parse_ts(lsd["actualEndTime"]))
            cands.pop(vid, None)
            closed[vid] = iso(ts)
            continue
        if kind == "live" and lsd.get("actualStartTime"):
            info = yt_targets.get(cands[vid]["channel_id"], {})
            base = {"platform": "youtube", "channel": cands[vid]["channel_id"], "id": vid,
                    "player_name": info.get("player_name"), "team_tag": info.get("team_tag"),
                    "title": sn.get("title", ""), "started_at": lsd["actualStartTime"]}
            cv = lsd.get("concurrentViewers")
            add_sample(state, key, base, int(cv) if cv is not None else None, ts)
        elif kind == "upcoming":
            sched = lsd.get("scheduledStartTime")
            if sched and parse_ts(sched) > ts + UPCOMING_DAYS * 86400:
                cands.pop(vid, None)  # 1週間より先の予約枠は、近づいたらフィードから拾い直す
    # 確認対象が古くなりすぎたら外す（予約枠が放置されている場合など）
    for vid in list(cands):
        if f"yt:{vid}" not in state["active"] and parse_ts(cands[vid]["first_seen"]) < ts - 14 * 86400:
            cands.pop(vid)
    # 閉じた動画IDの記録は30日で捨てる
    for vid in list(closed):
        if parse_ts(closed[vid]) < ts - 30 * 86400:
            closed.pop(vid)


# ---------------------------------------------------------------- Twitch

class Twitch:
    def __init__(self, client_id, secret):
        self.client_id, self.secret, self.token, self.expires = client_id, secret, None, 0

    def headers(self):
        if not self.token or now() > self.expires - 300:
            r = requests.post("https://id.twitch.tv/oauth2/token", timeout=20, data={
                "client_id": self.client_id, "client_secret": self.secret, "grant_type": "client_credentials"})
            r.raise_for_status()
            j = r.json()
            self.token, self.expires = j["access_token"], now() + j.get("expires_in", 3600)
        return {"Client-Id": self.client_id, "Authorization": f"Bearer {self.token}"}

    def streams(self, logins):
        r = requests.get("https://api.twitch.tv/helix/streams", headers=self.headers(), timeout=20,
                         params=[("user_login", l) for l in logins] + [("first", "100")])
        r.raise_for_status()
        return r.json().get("data", [])


def poll_twitch(state, done, tw_targets, tw):
    try:
        live = tw.streams(list(tw_targets))
    except requests.RequestException as e:
        log("twitch error", e)
        return
    ts = now()
    seen = set()
    for s in live:
        if s.get("type") != "live":
            continue
        login = s["user_login"].lower()
        key = f"tw:{s['id']}"
        seen.add(key)
        info = tw_targets.get(login, {})
        base = {"platform": "twitch", "channel": login, "id": s["id"], "player_name": info.get("player_name"),
                "team_tag": info.get("team_tag"), "title": s.get("title", ""), "started_at": s["started_at"]}
        add_sample(state, key, base, s.get("viewer_count"), ts, {"game": s.get("game_name")} if s.get("game_name") else None)
    for key in [k for k, v in state["active"].items() if v["platform"] == "twitch" and k not in seen]:
        sess = state["active"][key]
        sess["misses"] = sess.get("misses", 0) + 1
        if sess["misses"] >= MISS_LIMIT:
            finish(state, done, key, sess["last_seen"])


# ---------------------------------------------------------------- Bilibili

def bb_get(url, params):
    r = requests.get(url, params=params, timeout=20,
                     headers={"User-Agent": UA, "Referer": "https://live.bilibili.com/"})
    r.raise_for_status()
    j = r.json()
    if j.get("code") != 0:
        raise RuntimeError(f"{url} code={j.get('code')} {j.get('message')}")
    return j.get("data") or {}


def poll_bilibili(state, done, bb_targets):
    ts = now()
    for room, info in bb_targets.items():
        try:
            d = bb_get("https://api.live.bilibili.com/room/v1/Room/get_info", {"room_id": room})
        except (requests.RequestException, RuntimeError, ValueError) as e:
            log("bilibili error", room, e)
            continue
        live_keys = [k for k, v in state["active"].items() if v["platform"] == "bilibili" and v["channel"] == room]
        if d.get("live_status") == 1 and d.get("live_time", "0000").startswith("20"):
            # live_time は北京時間（UTC+8）
            started = datetime.strptime(d["live_time"], "%Y-%m-%d %H:%M:%S").replace(
                tzinfo=timezone.utc).timestamp() - 8 * 3600
            key = f"bb:{room}:{int(started)}"
            watched = online_num = None
            try:
                h5 = bb_get("https://api.live.bilibili.com/xlive/web-room/v1/index/getH5InfoByRoom", {"room_id": room})
                watched = ((h5.get("watched_show") or {}).get("num"))
            except (requests.RequestException, RuntimeError, ValueError) as e:
                log("bilibili h5 error", e)
            try:
                g = bb_get("https://api.live.bilibili.com/xlive/general-interface/v1/rank/getOnlineGoldRank",
                           {"ruid": d.get("uid"), "roomId": room, "page": 1, "pageSize": 1})
                online_num = g.get("onlineNum")
            except (requests.RequestException, RuntimeError, ValueError) as e:
                log("bilibili rank error", e)
            base = {"platform": "bilibili", "channel": room, "id": f"{room}:{int(started)}",
                    "player_name": info.get("player_name"), "team_tag": info.get("team_tag"),
                    "title": d.get("title", ""), "started_at": iso(started)}
            add_sample(state, key, base, online_num, ts, {"online": d.get("online"), "watched": watched})
            for k in live_keys:
                if k != key:
                    finish(state, done, k, state["active"][k]["last_seen"])
        else:
            for k in live_keys:
                sess = state["active"][k]
                sess["misses"] = sess.get("misses", 0) + 1
                if sess["misses"] >= MISS_LIMIT:
                    finish(state, done, k, sess["last_seen"])


def finalize_bilibili_extra(sess):
    ex = sess.get("extra") or {}
    for k in ("watched", "online"):
        if ex.get(k):
            ex[f"{k}_last"] = ex[k][-1][1]
            ex[f"{k}_max"] = max(v for _, v in ex[k])
    return sess


# ---------------------------------------------------------------- 本体

def main():
    yt_targets, tw_targets, bb_targets = targets()
    yt_key = os.environ.get("YOUTUBE_API_KEY")
    tw = None
    if os.environ.get("TWITCH_CLIENT_ID") and os.environ.get("TWITCH_CLIENT_SECRET"):
        tw = Twitch(os.environ["TWITCH_CLIENT_ID"], os.environ["TWITCH_CLIENT_SECRET"])
    else:
        log("TWITCH_CLIENT_ID / TWITCH_CLIENT_SECRET が無いため Twitch は記録しない")
    if not yt_key:
        log("YOUTUBE_API_KEY が無いため YouTube は記録しない")
    log(f"targets youtube {len(yt_targets)} twitch {len(tw_targets)} bilibili {len(bb_targets)}")

    state = load_json(STATE_JSON, {"active": {}})
    state.setdefault("active", {})
    bb_targets = bilibili_rooms(state, bb_targets)
    done = {s["key"]: s for s in load_json(SESSIONS_JSON, {"sessions": []}).get("sessions", [])}
    if not done:  # キャッシュが消えた場合は、リポジトリに入っている直近の月の分から始める
        months = sorted(f for f in os.listdir(REPO_SESSIONS_DIR) if f.endswith(".json")) if os.path.isdir(REPO_SESSIONS_DIR) else []
        for f in months[-2:]:
            for s in load_json(os.path.join(REPO_SESSIONS_DIR, f), {"sessions": []}).get("sessions", []):
                done[s["key"]] = s

    started = now()
    while True:
        loop_start = now()
        try:
            if yt_key:
                if now() - state.get("rss_checked_at", 0) >= RSS_INTERVAL:
                    refresh_youtube_candidates(state, yt_targets)
                poll_youtube(state, done, yt_targets, yt_key)
            if tw and tw_targets:
                poll_twitch(state, done, tw_targets, tw)
            if bb_targets:
                poll_bilibili(state, done, bb_targets)
        except Exception as e:  # 1回の失敗で全体を止めない
            log("poll error", type(e).__name__, e)
        save_json(STATE_JSON, state)
        keep_from = iso(now() - KEEP_DAYS * 86400)
        for k in [k for k, s in done.items() if (s.get("ended_at") or "") < keep_from]:
            done.pop(k)
        save_json(SESSIONS_JSON, {"updated": iso(now()), "sessions": sorted(done.values(), key=lambda s: s["started_at"])})
        live_now = [f'{v["player_name"]}({v["platform"]}:{v["samples"][-1][1] if v["samples"] else "-"})' for v in state["active"].values()]
        log("live:", ", ".join(live_now) or "なし")
        if now() - started + POLL_INTERVAL > RUN_SECONDS:
            break
        time.sleep(max(5, POLL_INTERVAL - (now() - loop_start)))
    # 配信中のまま実行が終わったセッションは state に残り、次の実行で続きを記録する
    log(f"done. active {len(state['active'])} finished total {len(done)}")


if __name__ == "__main__":
    sys.exit(main())
