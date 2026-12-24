"""チームの年表（site/timeline.html）の元データ timeline.json を作る（2026-12-24〜）。

公開時（GitHub Pages のビルド）に scripts/build_site_data.py から呼ばれる。標準ライブラリだけで動く。
出来事は次の3つを合わせて日付順に並べる。

    手入力        … data/team_timeline.json の events（選手・アナリスト・ストリーマー・スタッフの加入、部門の設立など。出典付き）
    大会の成績    … data/contribution_manual.json の選手ごとの大会（tournaments）・WGP予選（wgp_qualifier）・世界大会（wgp）。
                     大会名の「（9月26〜27日）」のような日付を読み、範囲なら最後の日にする。日付の無い大会は
                     team_timeline.json の tournament_dates を使う
    公式戦        … data/schedule.csv から、開幕戦・初勝利・4-0の勝利・3連勝以上・首位に立った節を作る
"""
import csv
import json
import os
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(REPO_ROOT, "data")
JST = timezone(timedelta(hours=9))
SEASON_YEAR = 2026
TOUR_LABEL = {"win": "優勝", "second": "準優勝", "third": "3位", "top8": "ベスト8"}
WQ_LABEL = {"win": "優勝", "second": "準優勝", "top4": "ベスト4"}
WG_LABEL = {"win": "優勝", "second": "準優勝", "top4": "3位（ベスト4）", "top8": "ベスト8", "day1": "出場"}
DATE_RE = re.compile(r"(\d{1,2})月(\d{1,2})日?(?:\s*[〜~～-]\s*(?:(\d{1,2})月)?(\d{1,2})日)?")


def _read_csv(name):
    path = os.path.join(DATA_DIR, name)
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _read_json(name):
    try:
        with open(os.path.join(DATA_DIR, name), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _event_date(text):
    """「（9月26〜27日）」「（12月6日）」「（10月25日決勝）」から日付を読む。範囲なら最後の日"""
    m = DATE_RE.search(text or "")
    if not m:
        return None
    mo, d = int(m.group(1)), int(m.group(2))
    if m.group(4):
        mo, d = int(m.group(3) or mo), int(m.group(4))
    return f"{SEASON_YEAR}-{mo:02d}-{d:02d}"


def _tournament_events(team_of, dates):
    manual = _read_json("contribution_manual.json") or {}
    out = []
    for e in manual.get("players", []):
        name = e.get("player")
        team = team_of.get(name)
        if not team:
            continue
        for t in e.get("tournaments", []):
            d = _event_date(t.get("event"))
            if not d or t.get("kind") not in TOUR_LABEL:
                continue
            ev = re.sub(r"（[^）]*）$", "", t["event"]).strip()
            out.append({"team": team, "date": d, "kind": "tournament", "rank": t["kind"],
                        "title": f"{name}が{ev}で{t.get('result') or TOUR_LABEL[t['kind']]}", "people": [name], "source": t.get("url", "")})
        q = e.get("wgp_qualifier") or {}
        if q.get("result") in WQ_LABEL and dates.get("wgp_qualifier"):
            dq = dates["wgp_qualifier"]
            extra = "。世界大会の出場権を獲得" if q["result"] == "win" else ""
            out.append({"team": team, "date": dq["date"], "kind": "tournament", "rank": q["result"],
                        "title": f"{name}が{dq['name']}で{WQ_LABEL[q['result']]}{extra}", "people": [name], "source": dq.get("source", "")})
        g = e.get("wgp") or {}
        if g.get("result") in WG_LABEL:
            key = "wgp_day1" if g["result"] == "day1" else "wgp_finals"
            dg = dates.get(key)
            if dg:
                wgp = dg["name"].replace(" Day 1", "").replace(" Grand Finals", "")
                title = f"{name}が{wgp}に出場（Grand Finals 進出ならず）" if g["result"] == "day1" else f"{name}が{wgp}で{WG_LABEL[g['result']]}"
                out.append({"team": team, "date": dg["date"], "kind": "tournament", "rank": g["result"],
                            "title": title,
                            "people": [name], "source": dg.get("source", "")})
    return out


def _match_events(schedule, tags, names):
    played = [r for r in schedule if r.get("score1", "") != "" and r.get("score2", "") != ""]
    played.sort(key=lambda r: (r["date"], int(r["section"]), int(r["round_no"])))
    out = []
    games = defaultdict(list)
    for r in played:
        s1, s2 = int(r["score1"]), int(r["score2"])
        for me, op, a, b in ((r["team1"], r["team2"], s1, s2), (r["team2"], r["team1"], s2, s1)):
            games[me].append({"date": r["date"], "section": int(r["section"]), "opp": op, "score": f"{a}-{b}", "win": a > b})
    for tag in tags:
        g = games.get(tag, [])
        if not g:
            continue
        first = g[0]
        out.append({"team": tag, "date": first["date"], "kind": "match",
                    "title": f"開幕戦（第{first['section']}節）で{names.get(first['opp'], first['opp'])}に{first['score']}で{'勝利' if first['win'] else '敗戦'}"})
        if not first["win"]:
            fw = next((x for x in g if x["win"]), None)
            if fw:
                out.append({"team": tag, "date": fw["date"], "kind": "match",
                            "title": f"第{fw['section']}節で{names.get(fw['opp'], fw['opp'])}に{fw['score']}で勝ち、初勝利"})
        for x in g:
            if x["score"] == "4-0":
                out.append({"team": tag, "date": x["date"], "kind": "match",
                            "title": f"第{x['section']}節で{names.get(x['opp'], x['opp'])}に4-0で勝利（BATTLE全勝）"})
        # 3連勝以上（連勝が止まった試合の前、または今も続いている連勝）
        run = []
        for x in g + [None]:
            if x and x["win"]:
                run.append(x)
                continue
            if len(run) >= 3:
                out.append({"team": tag, "date": run[-1]["date"], "kind": "match",
                            "title": f"第{run[0]['section']}節から第{run[-1]['section']}節まで{len(run)}連勝{'（継続中）' if x is None else ''}"})
            run = []
    # 首位に立った節（その節が全部終わった時点の順位。勝ち数・W/L DIFF・獲得BATTLEの順）
    secs = sorted({int(r["section"]) for r in played})
    prev_top = None
    for sec in secs:
        rows = [r for r in schedule if int(r["section"]) == sec]
        if any(r.get("score1", "") == "" for r in rows):
            break
        t = {x: [0, 0, 0] for x in tags}
        for r in played:
            if int(r["section"]) > sec:
                continue
            s1, s2 = int(r["score1"]), int(r["score2"])
            for me, a, b in ((r["team1"], s1, s2), (r["team2"], s2, s1)):
                if me in t:
                    t[me][0] += a > b; t[me][1] += a - b; t[me][2] += a
        order = sorted(tags, key=lambda x: (-t[x][0], -t[x][1], -t[x][2]))
        top = order[0]
        if top != prev_top:
            out.append({"team": top, "date": max(r["date"] for r in rows), "kind": "match",
                        "title": f"第{sec}節終了時点で首位に立つ（{t[top][0]}勝）"})
        prev_top = top
    return out


def build(out_dir):
    players = _read_csv("players.csv")
    team_of = {p["player_name"]: p["team_tag"] for p in players}
    names = {}
    for p in players:
        names.setdefault(p["team_tag"], p["team_name"])
    tags = list(names)
    manual = _read_json("team_timeline.json") or {}
    events = [dict(e, auto=False) for e in manual.get("events", [])]
    events += [dict(e, auto=True) for e in _tournament_events(team_of, manual.get("tournament_dates", {}))]
    events += [dict(e, auto=True) for e in _match_events(_read_csv("schedule.csv"), tags, names)]
    order = {"league": 0, "team": 1, "staff": 2, "player": 3, "analyst": 4, "streamer": 5, "tournament": 6, "match": 7}
    events.sort(key=lambda e: (e["date"], order.get(e["kind"], 9), e["team"]))
    doc = {"updated": datetime.now(JST).strftime("%Y-%m-%d"), "teams": names, "events": events}
    with open(os.path.join(out_dir, "timeline.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    return len(events)


if __name__ == "__main__":
    import sys
    print(build(sys.argv[1] if len(sys.argv) > 1 else "."))
