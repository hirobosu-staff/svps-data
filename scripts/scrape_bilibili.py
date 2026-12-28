"""Bilibili で活動している選手（players.csv の bilibili_url がある選手）の投稿動画の再生数を取得し、
data/bilibili_videos.json に保存する（2026-11-29〜）。

貢献度の「投稿動画」に YouTube の投稿動画と合わせて数える（build_contribution.py 参照）。
本人が投稿者の動画に加え、本人が共同クレジット（staff。毎週の環境考察動画の「配音」など）に
入っている動画も、本人の投稿一覧に表示される動画として同じに数える（2026-11-29 に決定）。
ライブ配信の録画（タイトルが【直播回放】で始まるもの）は kind="live_replay" として分け、
投稿動画には数えない。

取得方法（キー不要）:
    1. 動画一覧: x/space/wbi/arc/search（wbi署名つき）で、レギュラーシーズン開始日以降の動画を新しい順に読む。
       海外のサーバーからは弾かれることがあるため、失敗しても前回までに見つけた動画は残す。
    2. 再生数: 各動画の視聴ページ（www.bilibili.com/video/BV…）に埋め込まれた __INITIAL_STATE__ から
       stat.view などを読む。失敗した動画は前回の値を残す。

出力: data/bilibili_videos.json
    {"updated": "YYYY-MM-DD", "since": "YYYY-MM-DD",
     "users": {mid: {"player_name", "list_ok", "fetched"}},
     "videos": [{bvid, mid, player_name, team_tag, title, published_at, duration_sec, kind,
                 owner_mid, role, view_count, views_at}, ...]}
    kind: "video"（投稿動画） / "live_replay"（ライブ配信の録画）
    role: "owner"（本人が投稿者） / 共同クレジットでの役割（"配音" など）
"""
import hashlib
import json
import os
import re
import sys
import time
import urllib.parse
from datetime import datetime, timezone

import requests

from common import DATA_DIR, load_players, today_str
from scrape_uploads import season_start

OUT = os.path.join(DATA_DIR, "bilibili_videos.json")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
MIXIN_KEY_ENC_TAB = [46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35, 27, 43, 5, 49, 33, 9, 42,
                     19, 29, 28, 14, 39, 12, 38, 41, 13, 37, 48, 7, 16, 24, 55, 40, 61, 26, 17, 0, 1, 60, 51,
                     30, 4, 22, 25, 54, 21, 56, 59, 6, 63, 57, 62, 11, 36, 20, 34, 44, 52]
STATE_RE = re.compile(r"window\.__INITIAL_STATE__\s*=\s*(\{.*?\});\s*\(function", re.S)
LIVE_REPLAY_RE = re.compile(r"^\s*【直播回放】")


def session():
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Referer": "https://www.bilibili.com/"})
    try:  # 端末ID（buvid3 / buvid4）が無いと弾かれやすい
        d = s.get("https://api.bilibili.com/x/frontend/finger/spi", timeout=20).json().get("data") or {}
        if d.get("b_3"):
            s.cookies.set("buvid3", d["b_3"], domain=".bilibili.com")
        if d.get("b_4"):
            s.cookies.set("buvid4", d["b_4"], domain=".bilibili.com")
    except (requests.RequestException, ValueError):
        pass
    return s


def mixin_key(s):
    d = s.get("https://api.bilibili.com/x/web-interface/nav", timeout=20).json()["data"]["wbi_img"]
    raw = "".join(os.path.splitext(os.path.basename(d[k]))[0] for k in ("img_url", "sub_url"))
    return "".join(raw[i] for i in MIXIN_KEY_ENC_TAB)[:32]


def wbi_sign(params, key):
    params = {**params, "wts": int(time.time())}
    params = {k: re.sub(r"[!'()*]", "", str(v)) for k, v in sorted(params.items())}
    query = urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
    params["w_rid"] = hashlib.md5((query + key).encode()).hexdigest()
    return params


def list_bvids(s, mid, since_ts):
    """本人の投稿一覧（共同クレジットの動画を含む）から、since_ts 以降の BV番号を返す。"""
    key = mixin_key(s)
    out = []
    for pn in range(1, 11):
        params = wbi_sign({"mid": mid, "ps": 30, "pn": pn, "order": "pubdate", "platform": "web",
                           "dm_img_list": "[]", "dm_img_str": "V2ViR0wgMS4w",
                           "dm_cover_img_str": "QU5HTEUgKEdvb2dsZSwgVnVsa2FuIDEuMy4wKQ"}, key)
        r = s.get("https://api.bilibili.com/x/space/wbi/arc/search", params=params, timeout=20,
                  headers={"Referer": f"https://space.bilibili.com/{mid}/upload/video"})
        j = r.json()
        if j.get("code") != 0:
            raise RuntimeError(f"arc/search code={j.get('code')} {j.get('message')}")
        vlist = ((j.get("data") or {}).get("list") or {}).get("vlist") or []
        older = False
        for v in vlist:
            if v.get("created", 0) < since_ts:
                older = True
                continue
            out.append(v["bvid"])
        if older or not vlist:
            break
        time.sleep(1)
    return out


def list_bvids_archives(s, mid, since_ts):
    """本人が投稿者の動画の一覧を x/series/recArchivesByKeywords から読む（2026-12-28〜）。
    arc/search が 412（アクセス制限）で 11-29 から読めていなかったため、その代わりに使う。
    共同クレジットの動画はここには出ないので、arc/search が読めたときはそちらを優先する。"""
    r = s.get("https://api.bilibili.com/x/series/recArchivesByKeywords",
              params={"mid": mid, "keywords": "", "ps": 100}, timeout=20,
              headers={"Referer": f"https://space.bilibili.com/{mid}/upload/video"})
    j = r.json()
    if j.get("code") != 0:
        raise RuntimeError(f"recArchivesByKeywords code={j.get('code')} {j.get('message')}")
    return [v["bvid"] for v in (j.get("data") or {}).get("archives") or [] if v.get("pubdate", 0) >= since_ts]


def video_info(s, bvid):
    r = s.get(f"https://www.bilibili.com/video/{bvid}/", timeout=30)
    r.raise_for_status()
    m = STATE_RE.search(r.text)
    if not m:
        raise RuntimeError(f"{bvid}: __INITIAL_STATE__ が見つからない（HTTP {r.status_code}）")
    v = json.loads(m.group(1))["videoData"]
    return v


def main():
    players = [p for p in load_players() if re.search(r"space\.bilibili\.com/(\d+)", p.get("bilibili_url") or "")]
    if not players:
        print("[bilibili] bilibili_url のある選手がいない")
        return 0
    since = season_start()
    since_ts = datetime.fromisoformat(since + "T00:00:00+09:00").timestamp()
    old = {"videos": [], "users": {}}
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8") as f:
            old = json.load(f)
    by_bv = {v["bvid"]: v for v in old.get("videos", [])}
    users = old.get("users", {})
    s = session()
    date_str = today_str()
    ok_count = 0
    for p in players:
        mid = re.search(r"space\.bilibili\.com/(\d+)", p["bilibili_url"]).group(1)
        u = users.setdefault(mid, {"player_name": p["player_name"]})
        u["player_name"] = p["player_name"]
        try:
            found = list_bvids(s, mid, since_ts)
            u["list_ok"] = date_str
            print(f"[bilibili] {p['player_name']}: 一覧から{len(found)}本")
        except (requests.RequestException, RuntimeError, ValueError, KeyError) as e:
            print(f"[bilibili] {p['player_name']}: arc/search の一覧の取得に失敗、別の一覧を試す: {e}", file=sys.stderr)
            try:
                found = list_bvids_archives(s, mid, since_ts)
                u["list_ok"] = date_str
                print(f"[bilibili] {p['player_name']}: 投稿者の一覧から{len(found)}本")
            except (requests.RequestException, RuntimeError, ValueError, KeyError) as e2:
                found = []
                print(f"[bilibili] {p['player_name']}: 一覧の取得に失敗（前回までの動画だけ更新する）: {e2}", file=sys.stderr)
        bvids = list(dict.fromkeys(found + [b for b, v in by_bv.items() if v["mid"] == mid]))
        for bv in bvids:
            try:
                v = video_info(s, bv)
            except (requests.RequestException, RuntimeError, ValueError, KeyError) as e:
                print(f"[bilibili] {bv}: 取得に失敗（前回の値を残す）: {e}", file=sys.stderr)
                time.sleep(2)
                continue
            if v.get("pubdate", 0) < since_ts:
                by_bv.pop(bv, None)
                continue
            owner = str((v.get("owner") or {}).get("mid", ""))
            role = "owner" if owner == mid else next(
                (st.get("title") for st in (v.get("staff") or []) if str(st.get("mid")) == mid), "other")
            by_bv[bv] = {
                "bvid": bv, "mid": mid, "player_name": p["player_name"], "team_tag": p["team_tag"],
                "title": v.get("title", ""),
                "published_at": datetime.fromtimestamp(v["pubdate"], timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "duration_sec": v.get("duration"),
                "kind": "live_replay" if LIVE_REPLAY_RE.search(v.get("title", "")) else "video",
                "owner_mid": owner, "role": role,
                "view_count": (v.get("stat") or {}).get("view"), "views_at": date_str,
            }
            ok_count += 1
            time.sleep(1)
        u["fetched"] = date_str
    if ok_count == 0:
        print("[bilibili] 1本も取得できなかったため書き換えない", file=sys.stderr)
        return 1
    videos = sorted(by_bv.values(), key=lambda v: v["published_at"], reverse=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"updated": date_str, "since": since, "users": users, "videos": videos}, f, ensure_ascii=False, indent=1)
    print(f"[bilibili] {ok_count}本を更新、合計{len(videos)}本")
    return 0


if __name__ == "__main__":
    sys.exit(main())
