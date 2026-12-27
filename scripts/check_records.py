"""選手個人とチームの成績を、2つの出どころで突き合わせて確かめる（2026-12-28〜）。

利用者「各個人の成績は公式もしくはファンサイトなどと確認して、最終的に正しいかどうかを確認できる体制にしておいて」。

出どころ
    公式    data/match_results.csv … 公式サイト SCHEDULE & RESULTS の「試合結果詳細」（scrape_ps_results.py）。個人戦 BATTLE1〜3
            data/schedule.csv      … 公式サイトの各ROUNDのスコア（チームバトルを含む。scrape_schedule.py）
    svlabo  data/battle_details.csv … svlabo.jp の「N節 試合詳細結果」記事（scrape_svlabo_battle_details.py）。BATTLE1〜5

確かめること
    1. 公式の個人戦が、1バトルにつき勝ち1人・負け1人で、相手の名前も両側で合っているか
    2. 公式の個人戦と svlabo の個人戦で、出た選手と勝ったチームが同じか（バトルごと）
    3. 公式のスコアが「公式の個人戦の勝ち数 ＋ svlabo のチームバトルの勝ち数」と同じか（試合ごと）
    4. 選手ごとの勝敗が、公式と svlabo で同じか
    5. 終わった節の試合が、公式・svlabo の両方にそろっているか

出力: data/record_check.json（サイトの check.html が読む）。標準出力にも要約を出す。
食い違いがあっても終了コードは 0（毎日の取得を止めない）。
"""
import csv
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get("CHECK_DATA") or os.path.join(HERE, "..", "data")  # 試しに壊したデータで確かめるとき用
JST = timezone(timedelta(hours=9))


def read(name):
    path = os.path.join(DATA, name)
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def norm(name):
    return (name or "").strip().replace("　", "").replace(" ", "").lower()


def main():
    schedule = read("schedule.csv")
    official = read("match_results.csv")
    svlabo = read("battle_details.csv")
    players = read("players.csv")
    team_of = {norm(p["player_name"]): p["team_tag"] for p in players}
    display = {norm(p["player_name"]): p["player_name"] for p in players}

    problems = []  # {kind, section, match, detail}

    def add(kind, section, match, detail):
        problems.append({"kind": kind, "section": section, "match": match, "detail": detail})

    # 試合のキー: 節と2チーム（1節に同じチームは1試合だけ）
    def mkey(section, a, b):
        return (int(section), tuple(sorted([a, b])))

    def mlabel(k):
        return f"{k[1][0]}-{k[1][1]}"

    done = {}
    for r in schedule:
        if r.get("score1", "") == "" or r.get("score2", "") == "":
            continue
        done[mkey(r["section"], r["team1"], r["team2"])] = {r["team1"]: int(r["score1"]), r["team2"]: int(r["score2"])}

    # 公式の個人戦: キー -> battle_no -> {team: row}
    off = defaultdict(lambda: defaultdict(dict))
    for r in official:
        k = mkey(r["section"], r["team_tag"], r["opponent_team_tag"])
        off[k][int(r["battle_no"])][r["team_tag"]] = r
    # svlabo: キー -> battle_no -> {"winner": team, "p": {team: name}}
    sv = defaultdict(dict)
    for r in svlabo:
        k = mkey(r["section"], r["team1"], r["team2"])
        win = r["team1"] if r["winlose"] == "WIN" else r["team2"]
        sv[k][int(r["battle_no"])] = {"winner": win, "p": {r["team1"]: r["player1"], r["team2"]: r["player2"]}}

    # 5. そろっているか
    for k in sorted(done):
        if k not in off:
            add("公式の個人戦がない", k[0], mlabel(k), "公式サイトの試合結果詳細がまだ取り込まれていない")
        if k not in sv:
            add("svlaboの記録がない", k[0], mlabel(k), "svlabo の試合詳細結果の記事がまだ取り込まれていない")

    # 1. 公式の個人戦の形
    for k, bs in off.items():
        if sorted(bs) != [1, 2, 3]:
            add("公式の個人戦の数", k[0], mlabel(k), f"BATTLE {sorted(bs)} しかない")
        for no, sides in bs.items():
            if len(sides) != 2:
                add("公式の個人戦の形", k[0], mlabel(k), f"BATTLE{no} の行が {len(sides)} 件")
                continue
            (ta, ra), (tb, rb) = sides.items()
            if {ra["result"], rb["result"]} != {"WIN", "LOSE"}:
                add("公式の個人戦の形", k[0], mlabel(k), f"BATTLE{no} の勝敗が {ra['result']} と {rb['result']}")
            if norm(ra["opponent_name"]) != norm(rb["player_name"]) or norm(rb["opponent_name"]) != norm(ra["player_name"]):
                add("公式の個人戦の形", k[0], mlabel(k), f"BATTLE{no} の相手の名前が合わない")
            for t, r in sides.items():
                if team_of.get(norm(r["player_name"])) not in (None, t):
                    add("選手のチーム", k[0], mlabel(k), f"{r['player_name']} が {t} 側に入っている")
                if norm(r["player_name"]) not in team_of:
                    add("知らない選手", k[0], mlabel(k), f"{r['player_name']} が players.csv にない")

    # 2. 公式と svlabo のバトルごとの突き合わせ ／ 3. スコア
    checked_battles = 0
    for k in sorted(done):
        score = done[k]
        o, s = off.get(k), sv.get(k)
        if o and s:
            for no in (1, 2, 3):
                if no not in o or no not in s or len(o[no]) != 2:
                    continue
                checked_battles += 1
                owin = next(t for t, r in o[no].items() if r["result"] == "WIN") if any(r["result"] == "WIN" for r in o[no].values()) else None
                if owin != s[no]["winner"]:
                    add("勝ったチームが違う", k[0], mlabel(k), f"BATTLE{no}: 公式 {owin}、svlabo {s[no]['winner']}")
                for t, r in o[no].items():
                    if norm(r["player_name"]) != norm(s[no]["p"].get(t)):
                        add("出た選手が違う", k[0], mlabel(k), f"BATTLE{no} {t}: 公式 {r['player_name']}、svlabo {s[no]['p'].get(t)}")
        if o and s:
            for t, sc in score.items():
                ind = sum(1 for no in (1, 2, 3) if no in o and o[no].get(t, {}).get("result") == "WIN")
                tb = sum(1 for no in (4, 5) if no in s and s[no]["winner"] == t)
                if ind + tb != sc:
                    add("スコアが合わない", k[0], mlabel(k), f"{t}: 公式スコア {sc}、個人戦の勝ち {ind}＋チームバトルの勝ち {tb}")
            n = sum(score.values())
            if n != len(s):
                add("バトルの数が合わない", k[0], mlabel(k), f"スコアの合計 {n}、svlabo のバトル {len(s)}")
            if 5 in s and sorted(score.values()) != [2, 3]:
                add("バトルの数が合わない", k[0], mlabel(k), "2-2 になっていないのに BATTLE5 がある")

    # 4. 選手ごとの勝敗
    rec = defaultdict(lambda: {"official": [0, 0], "svlabo": [0, 0]})
    for k, bs in off.items():
        for no, sides in bs.items():
            for t, r in sides.items():
                rec[norm(r["player_name"])]["official"][0 if r["result"] == "WIN" else 1] += 1
    for k, bs in sv.items():
        for no, b in bs.items():
            if no > 3:
                continue
            for t, name in b["p"].items():
                rec[norm(name)]["svlabo"][0 if b["winner"] == t else 1] += 1
    # svlabo に節そのものが無い場合は、その節を除いた公式の勝敗とも比べられるようにする
    sv_sections = {k for k in sv}
    off_common = defaultdict(lambda: [0, 0])
    for k, bs in off.items():
        if k not in sv_sections:
            continue
        for no, sides in bs.items():
            for t, r in sides.items():
                off_common[norm(r["player_name"])][0 if r["result"] == "WIN" else 1] += 1
    player_rows = []
    for p in players:
        n = norm(p["player_name"])
        r = rec.get(n, {"official": [0, 0], "svlabo": [0, 0]})
        same = off_common.get(n, [0, 0]) == r["svlabo"]
        if not same:
            add("選手の勝敗が違う", None, p["team_tag"], f"{p['player_name']}: 公式 {off_common.get(n, [0, 0])[0]}勝{off_common.get(n, [0, 0])[1]}敗、svlabo {r['svlabo'][0]}勝{r['svlabo'][1]}敗（両方にある試合だけで比べた）")
        player_rows.append({"team": p["team_tag"], "name": p["player_name"], "official": r["official"], "svlabo": r["svlabo"],
                            "official_common": off_common.get(n, [0, 0]), "same": same})
    for n in rec:
        if n not in team_of:
            add("知らない選手", None, "", f"{n} が players.csv にない")

    last = max((k[0] for k in done), default=0)
    out = {
        "checked_at": datetime.now(JST).strftime("%Y-%m-%d %H:%M"),
        "done_section": last,
        "matches": len(done),
        "official_matches": len([k for k in done if k in off]),
        "svlabo_matches": len([k for k in done if k in sv]),
        "checked_battles": checked_battles,
        "ok": not problems,
        "problems": problems,
        "players": player_rows,
    }
    with open(os.path.join(DATA, "record_check.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"[check_records] 第{last}節まで {len(done)}試合。公式 {out['official_matches']}試合、svlabo {out['svlabo_matches']}試合、"
          f"突き合わせたバトル {checked_battles}。食い違い {len(problems)}件")
    for p in problems:
        print(f"  - {p['kind']}　第{p['section']}節 {p['match']}　{p['detail']}" if p["section"] else f"  - {p['kind']}　{p['match']}　{p['detail']}")


if __name__ == "__main__":
    main()
