"""TwitchTracker の公開API（直近30日の集計）を毎日記録し、data/twitch_summary.json に保存する（2026-11-29〜）。

配信ごとの同接は poll_live.py（Twitch公式API）で記録する。こちらはその検算用と、記録を始める前の
期間の参考値。TwitchTracker はサイトの読み取り（スクレイピング）を禁止しており、許可されているのは
この集計APIだけなので、配信ごとの一覧ページは読まない。

取得元: https://twitchtracker.com/api/channels/summary/{login}（キー不要）
    minutes_streamed（配信時間・分）, avg_viewers（平均同接）, max_viewers（最大同接）,
    hours_watched（視聴時間）, followers（期間中の増加）, followers_total, rank
    直近30日に配信が無いチャンネルは空（{}）が返る。その日は streamed=false として記録する。

出力: data/twitch_summary.json
    {"updated": "YYYY-MM-DD",
     "channels": {login: {"player_name", "team_tag", "days": {"YYYY-MM-DD": {...上の項目...}}}}}
"""
import json
import os
import re
import sys
import time

import requests

from common import DATA_DIR, load_players, today_str

OUT = os.path.join(DATA_DIR, "twitch_summary.json")
API = "https://twitchtracker.com/api/channels/summary/{}"
UA = "svps-data (https://hirobosu-staff.github.io/svps-data/)"
FIELDS = ("rank", "minutes_streamed", "avg_viewers", "max_viewers", "hours_watched", "followers", "followers_total")


def main():
    doc = {"channels": {}}
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8") as f:
            doc = json.load(f)
    date_str = today_str()
    ok = 0
    for p in load_players():
        m = re.search(r"twitch\.tv/([A-Za-z0-9_]+)", p.get("twitch_url") or "")
        if not m:
            continue
        login = m.group(1).lower()
        try:
            r = requests.get(API.format(login), timeout=20, headers={"User-Agent": UA})
            r.raise_for_status()
            j = r.json()
        except (requests.RequestException, ValueError) as e:
            print(f"[twitch-summary] {login}: 失敗（この日は書かない）: {e}", file=sys.stderr)
            continue
        ch = doc["channels"].setdefault(login, {"days": {}})
        ch["player_name"], ch["team_tag"] = p["player_name"], p["team_tag"]
        row = {k: j[k] for k in FIELDS if k in j}
        row["streamed"] = bool(row.get("minutes_streamed"))
        ch["days"][date_str] = row
        ok += 1
        time.sleep(1)
    if not ok:
        print("[twitch-summary] 1件も取れなかったため書き換えない", file=sys.stderr)
        return 1
    doc["updated"] = date_str
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    print(f"[twitch-summary] {ok}チャンネル")
    return 0


if __name__ == "__main__":
    sys.exit(main())
