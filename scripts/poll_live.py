"""配信中の同時接続数（同接）を数分おきに記録し、配信1本ごとの平均同接・最大同接・視聴時間を作る。

過去の配信の同接は、YouTube・Twitch・Bilibili のどれも公式には提供していない。配信中に記録するしかないため、
GitHub Actions（.github/workflows/live-poll.yml）で数時間ずつ動かし続け、POLL_INTERVAL 秒おきに読む。

取得元（2026-12-09〜）: Shadowverse Vision の配信状況API https://shadowverse-vision.com/api/live
    {"updatedAt": ISO時刻, "channels": [{"playerId", "platform"(youtube/twitch/bilibili), "isLive",
                                         "title", "url", "viewerCount", "startedAt"}, ...]}
    PS選手全員（YouTube・Twitch・Bilibili）とアナリスト（playerId が "staff:チーム/名前"）が1回で取れる。
    Shadowverse Vision 側で最大8分ほどキャッシュされるため、同じ updatedAt の値は1回だけ記録する。
    playerId は players.csv の ps_slug と同じ。
    （2026-11-29〜12-08 は YouTube Data API・Twitch API・Bilibili API を直接読んでいたが、Twitch のキーが無く、
      YouTube は新しい配信の発見が遅れて記録の取りこぼしが多かったため切り替えた）

配信の終わりの判定: 配信中の一覧から、updatedAt が新しくなった2回続けて消えた時点。終了時刻は最後に配信中だった updatedAt。

保存先（コミットを増やさないため、リポジトリには直接書かない）:
    <STATE_DIR>/state.json    … 配信中のセッション
    <STATE_DIR>/sessions.json … 終わった配信（直近 KEEP_DAYS 日分）
    STATE_DIR はワークフローの actions/cache で次の実行に引き継ぐ。毎日の更新（daily-update.yml）が
    同じキャッシュを読み、merge_live_sessions.py で data/live_sessions/YYYY-MM.json に取り込んでコミットする。

セッションの形式（data/live_sessions/YYYY-MM.json の "sessions" の1件）:
    {key, platform, player_name, team_tag, channel(playerId), staff, id, url, title, started_at, ended_at,
     duration_sec, samples: [[開始からの秒, 同接], ...], avg_viewers, peak_viewers, viewer_hours, coverage, source}
    key は yt:動画ID、tw:ログイン名:開始UNIX秒、bb:ルーム番号:開始UNIX秒（旧方式と同じ形）。
    avg_viewers は記録した値の時間加重平均。前後の記録の間が GAP_LIMIT 秒を超える区間は数えない。
    coverage は記録できた時間 ÷ 配信時間（1に近いほど取りこぼしが少ない）。
"""
import csv
import json
import os
import re
import sys
import time
from datetime import datetime, timezone

import requests

from common import DATA_DIR

STATE_DIR = os.environ.get("LIVE_STATE_DIR") or os.path.join(os.path.dirname(DATA_DIR), "live_state")
STATE_JSON = os.path.join(STATE_DIR, "state.json")
SESSIONS_JSON = os.path.join(STATE_DIR, "sessions.json")
REPO_SESSIONS_DIR = os.path.join(DATA_DIR, "live_sessions")
KEEP_DAYS = 14

API_URL = "https://shadowverse-vision.com/api/live"
UA = "svps-data (https://hirobosu-staff.github.io/svps-data/)"
RUN_SECONDS = int(os.environ.get("LIVE_RUN_SECONDS", str(57 * 60)))
POLL_INTERVAL = int(os.environ.get("LIVE_POLL_INTERVAL", "120"))
# これより長い記録の空白は平均・記録率の計算に入れない。Shadowverse Vision の updatedAt は実際には約15分15秒おきに
# 新しくなる（2026-12-09 の実測）ため、15分ちょうどにしていた間は記録の間隔がほぼ全部「空白」扱いになり、
# 記録率（coverage）が0.13前後と実際より低く出ていた。1回分の揺れを許して20分にする（2026-12-12）。
GAP_LIMIT = 20 * 60
MISS_LIMIT = 2                   # 何回続けて消えたら終わりとみなすか
# アナリストなどの playerId（"staff:varrel/Yua"）のチーム部分 → players.csv の team_tag
STAFF_TEAM = {"crazy-raccoon": "CR", "zeta-division": "ZETA", "detonation-focusme": "DFM", "varrel": "VRL",
              "murash-gaming": "MRG", "reject": "RC", "riddle-order": "RDL", "levanga-hokkaido": "LVH"}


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


def players_by_slug():
    with open(os.path.join(DATA_DIR, "players.csv"), encoding="utf-8-sig", newline="") as f:
        return {p["ps_slug"]: p for p in csv.DictReader(f) if p.get("ps_slug")}


def who(player_id, by_slug):
    """playerId から (選手名, チーム) を引く。アナリストは "staff:チーム/名前"。"""
    if player_id.startswith("staff:"):
        team, _, name = player_id[6:].partition("/")
        return name or player_id, STAFF_TEAM.get(team, ""), True
    p = by_slug.get(player_id)
    return (p["player_name"], p["team_tag"], False) if p else (player_id, "", False)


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


def finish(state, done, key):
    sess = state["active"].pop(key)
    ended = sess.pop("last_seen")
    sess.pop("misses", None)
    sess["ended_at"] = iso(ended)
    sess["duration_sec"] = max(0, int(ended - parse_ts(sess["started_at"])))
    done[key] = summarize(sess)
    log("finished", key, sess["player_name"], sess["duration_sec"], "sec avg", sess["avg_viewers"], "peak", sess["peak_viewers"])


def poll(state, done, by_slug):
    r = requests.get(API_URL, timeout=30, headers={"User-Agent": UA, "Cache-Control": "no-cache"})
    r.raise_for_status()
    j = r.json()
    updated = j.get("updatedAt")
    if not updated:
        raise RuntimeError("updatedAt が無い")
    up_ts = parse_ts(updated)
    if up_ts <= state.get("last_updated", 0):
        return  # API側のキャッシュがまだ新しくなっていない
    state["last_updated"] = up_ts
    seen = set()
    for c in j.get("channels", []):
        if not c.get("isLive"):
            continue
        pid, platform = c.get("playerId", ""), c.get("platform", "")
        url = c.get("url") or ""
        started = c.get("startedAt")
        if not started:  # 開始時刻が無いときは、同じチャンネルで配信中のセッションの続きとみなす
            prev = [v for v in state["active"].values() if v.get("channel") == pid and v["platform"] == platform]
            started = prev[0]["started_at"] if prev else updated
        # キーは旧方式と同じ形にそろえる（YouTube は動画ID、Twitch・Bilibili はチャンネルと開始時刻）
        if platform == "youtube":
            m = re.search(r"(?:v=|youtu\.be/|/live/)([A-Za-z0-9_-]{11})", url)
            ident = m.group(1) if m else started
            key = f"yt:{ident}"
        else:
            m = re.search(r"(?:twitch\.tv|bilibili\.com)/([A-Za-z0-9_]+)", url)
            ident = f"{m.group(1) if m else pid}:{int(parse_ts(started))}"
            key = f"{'tw' if platform == 'twitch' else 'bb'}:{ident}"
        seen.add(key)
        sess = state["active"].get(key)
        if sess is None:
            name, team, staff = who(pid, by_slug)
            sess = {"key": key, "platform": platform, "channel": pid, "id": ident, "url": url,
                    "player_name": name, "team_tag": team, "staff": staff, "title": c.get("title", ""),
                    "started_at": started, "samples": [], "source": "shadowverse-vision"}
            state["active"][key] = sess
            log("started", key, name, (c.get("title") or "")[:40])
        sess["title"] = c.get("title") or sess["title"]
        if c.get("viewerCount") is not None:
            sess["samples"].append([max(0, int(up_ts - parse_ts(sess["started_at"]))), int(c["viewerCount"])])
        sess["last_seen"] = up_ts
        sess["misses"] = 0
    for key in [k for k in state["active"] if k not in seen]:
        sess = state["active"][key]
        sess["misses"] = sess.get("misses", 0) + 1
        if sess["misses"] >= MISS_LIMIT:
            finish(state, done, key)


def main():
    by_slug = players_by_slug()
    state = load_json(STATE_JSON, {"active": {}})
    state.setdefault("active", {})
    # 旧方式（YouTube/Twitch/Bilibili を直接読んでいた頃）の配信中セッションはそのまま引き継ぐ。
    # YouTube はキーが同じなので続きを記録し、配信が終わっていれば2回後に終わった配信として保存される
    for k in ("yt_candidates", "yt_closed", "rss_checked_at", "bb_rooms"):
        state.pop(k, None)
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
            poll(state, done, by_slug)
        except Exception as e:  # 1回の失敗で全体を止めない
            log("poll error", type(e).__name__, e)
        keep_from = iso(now() - KEEP_DAYS * 86400)
        for k in [k for k, s in done.items() if (s.get("ended_at") or "") < keep_from]:
            done.pop(k)
        save_json(STATE_JSON, state)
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
