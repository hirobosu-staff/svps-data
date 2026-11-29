"""TwitchTracker の配信一覧ページ（twitchtracker.com/{login}/streams）を保存したHTMLから、
配信1本ごとの記録を data/twitch_streams.json に取り込む（手動で実行する。2026-11-30〜）。

Twitch には配信ごとの再生数が無く、過去の配信の同接は Twitch 公式からは取れない。TwitchTracker は
配信ごとの平均同接・最大同接を載せているが、自動での読み取りを禁止しているため、利用者がブラウザで
ページを開いてHTMLを保存（またはページのソースをコピー）し、このスクリプトに渡す。
ページのHTMLには、ページ送りの先の分も含めた全配信が入っている。

使い方: python import_twitchtracker.py <保存したHTMLのパス> [<HTML> ...]
    チャンネル名はHTMLの <title>（「chappy916 - Streams List ...」）から読む。
    同じチャンネルの同じ開始時刻の配信は新しい値で上書きし、それ以外の既存の行は消さない。

出力: data/twitch_streams.json
    {"channels": {login: {"player_name", "team_tag", "imported": "YYYY-MM-DD", "count"}},
     "streams": [{login, player_name, team_tag, start_at（UTC）, duration_sec, avg_viewers, max_viewers,
                  followers, title, viewer_hours}, ...]}
    TwitchTracker のHTML内の開始時刻は UTC（画面では閲覧者のタイムゾーンに直して表示される）。
    配信時間は分単位。viewer_hours は 平均同接 × 配信時間。
"""
import html
import json
import os
import re
import sys
from datetime import datetime

from common import DATA_DIR, load_players, today_str

OUT = os.path.join(DATA_DIR, "twitch_streams.json")
ROW_RE = re.compile(r"<tr>(.*?)</tr>", re.S)
TD_RE = re.compile(r"<td([^>]*)>(.*?)</td>", re.S)


def number(cell):
    s = re.sub(r"<[^>]+>|,|\s", "", cell)
    return int(s) if s.isdigit() else 0


def parse(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    m = re.search(r"<title>\s*([A-Za-z0-9_]+)\s*-\s*Streams List", text)
    if not m:
        raise SystemExit(f"{path}: TwitchTracker の配信一覧ページではない（<title> にチャンネル名が無い）")
    login = m.group(1).lower()
    i = text.find('id="streams"')
    if i < 0:
        raise SystemExit(f"{path}: 配信一覧の表（id=streams）が見つからない")
    table = text[i:text.index("</table>", i)]
    rows = []
    for tr in ROW_RE.findall(table):
        tds = TD_RE.findall(tr)
        if len(tds) < 7:
            continue  # 見出し行
        start = re.search(r'data-order="(\d{4}-\d{2}-\d{2} \d{2}:\d{2})"', tds[0][0])
        if not start:
            continue
        minutes, avg, peak = number(tds[1][1]), number(tds[2][1]), number(tds[3][1])
        rows.append({
            "login": login,
            "start_at": datetime.strptime(start.group(1), "%Y-%m-%d %H:%M").strftime("%Y-%m-%dT%H:%M:00Z"),
            "duration_sec": minutes * 60, "avg_viewers": avg, "max_viewers": peak,
            "followers": number(tds[4][1]),
            "title": html.unescape(re.sub(r"<[^>]+>", "", tds[6][1])).strip(),
            "viewer_hours": round(avg * minutes / 60, 1),
        })
    if not rows:
        raise SystemExit(f"{path}: 配信が1本も読めなかった")
    return login, rows


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    by_login = {}
    for p in load_players():
        m = re.search(r"twitch\.tv/([A-Za-z0-9_]+)", p.get("twitch_url") or "")
        if m:
            by_login[m.group(1).lower()] = p
    doc = {"channels": {}, "streams": []}
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8") as f:
            doc = json.load(f)
    merged = {(s["login"], s["start_at"]): s for s in doc["streams"]}
    for path in sys.argv[1:]:
        login, rows = parse(path)
        p = by_login.get(login)
        if not p:
            raise SystemExit(f"{login}: players.csv の twitch_url に無いチャンネル")
        for r in rows:
            r["player_name"], r["team_tag"] = p["player_name"], p["team_tag"]
            merged[(login, r["start_at"])] = r
        doc["channels"][login] = {"player_name": p["player_name"], "team_tag": p["team_tag"],
                                  "imported": today_str(), "count": sum(1 for k in merged if k[0] == login)}
        print(f"[twitchtracker] {login}（{p['player_name']}）: {len(rows)}本を読み込み "
              f"{rows[0]['start_at'][:10]}〜{rows[-1]['start_at'][:10]}")
    keys = ("login", "player_name", "team_tag", "start_at", "duration_sec", "avg_viewers", "max_viewers",
            "followers", "title", "viewer_hours")
    doc["streams"] = sorted(({k: s.get(k) for k in keys} for s in merged.values()),
                            key=lambda s: (s["login"], s["start_at"]))
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    print(f"[twitchtracker] 合計{len(doc['streams'])}本 -> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
