"""PS選手のレート rating.json を作る（2026-12-24〜）。

サイトには出さない（2026-12-24 利用者の判断）。build_site_data.py からは呼ばず、手元で見るときだけ
python scripts/build_rating.py 〈出力先〉 で動かす。標準ライブラリだけで動く。
設定は data/rating_settings.json。

方式は Glicko（Elo に「どれだけ確かか」の幅 RD を足したもの）。全員 1500・RD 200 から始め、古い試合から順に計算する。
試合が少ない選手ほど RD が大きく、レートが動きやすい。試合の無い日が続くと RD は少しずつ広がる。
画面では「レート ± 2RD」（だいたい95%の範囲）を幅として出す。

使う試合
    PS の個人戦        … data/battle_details.csv の BATTLE1〜3（BO1）。試合は「節と2チーム」で schedule.csv の日付と結びつける
    WGP予選 決勝T      … data/contribution_manual.json の wgp_qualifier.detail（「1回戦 Winter、準々決勝 TBTに勝利」の形）から、PS 選手同士の対戦
    WGP予選 スイス      … wgp_qualifier.swiss（「4勝2敗」）。相手が記録に無いので、その時点の PS 選手の平均と戦ったとみなす
    ほかの大会          … tournaments・wgp。相手は外の選手で、大会の格ごとの固定のレート。成績は勝ち・負けの数に直す
"""
import csv
import json
import math
import os
import re
from collections import defaultdict
from datetime import date

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(REPO_ROOT, "data")
Q = math.log(10) / 400
KIND_ORDER = {"PS個人戦": 0, "WGP予選 スイス": 1, "WGP予選 決勝T": 2, "外の大会": 3}


def _read_csv(name):
    with open(os.path.join(DATA_DIR, name), encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _g(rd):
    return 1 / math.sqrt(1 + 3 * Q * Q * rd * rd / (math.pi ** 2))


def win_prob(r1, rd1, r2, rd2):
    """r1 の選手が r2 の選手に勝つ確率（両方の RD を合わせた幅で、差を少し割り引く）"""
    return 1 / (1 + 10 ** (-_g(math.sqrt(rd1 * rd1 + rd2 * rd2)) * (r1 - r2) / 400))


def _update(r, rd, opps):
    """Glicko の1回分の更新。opps は [(相手のレート, 相手のRD, 結果 1/0, 重み)]"""
    d_inv, delta = 0.0, 0.0
    for ro, rdo, s, w in opps:
        g = _g(rdo)
        e = 1 / (1 + 10 ** (-g * (r - ro) / 400))
        d_inv += w * Q * Q * g * g * e * (1 - e)
        delta += w * g * (s - e)
    if d_inv == 0:
        return r, rd
    denom = 1 / (rd * rd) + d_inv
    return r + Q / denom * delta, math.sqrt(1 / denom)


def collect_games(cfg):
    players = {r["player_name"]: r["team_tag"] for r in _read_csv("players.csv")}
    sched = {(r["section"], frozenset((r["team1"], r["team2"]))): (r["date"], int(r["round_no"])) for r in _read_csv("schedule.csv")}
    games = []
    for b in _read_csv("battle_details.csv"):
        if int(b["battle_no"]) > 3 or b["player1"] not in players or b["player2"] not in players:
            continue
        d, rno = sched.get((b["section"], frozenset((b["team1"], b["team2"]))), ("", 0))
        if not d:
            continue
        games.append({"date": d, "order": (rno, int(b["battle_no"])), "kind": "PS個人戦", "a": b["player1"], "b": b["player2"],
                      "score": 1.0 if b["winlose"] == "WIN" else 0.0, "w": cfg["weights"]["ps"],
                      "note": f"第{b['section']}節 BATTLE{b['battle_no']}（{b['class1_used']} 対 {b['class2_used']}）"})
    with open(os.path.join(DATA_DIR, "contribution_manual.json"), encoding="utf-8") as f:
        manual = json.load(f)
    wq_date = cfg["dates"]["wgp_qualifier"]
    seen = set()
    for e in manual["players"]:
        name, q = e["player"], e.get("wgp_qualifier") or {}
        pending = []
        for seg in (q.get("detail") or "").split("、"):
            seg = seg.strip()
            m = re.match(r"^(1回戦|準々決勝|準決勝|決勝)\s*(.+?)(に勝利|に敗退)?$", seg)
            if not m or "シード" in seg:
                continue
            pending.append((m.group(1), m.group(2).strip()))
            if m.group(3):
                for i, (rnd, opp) in enumerate(pending):
                    win = m.group(3) == "に勝利" or i < len(pending) - 1
                    key = (rnd, frozenset((name, opp)))
                    if win and opp in players and key not in seen:
                        seen.add(key)
                        games.append({"date": wq_date, "order": (["1回戦", "準々決勝", "準決勝", "決勝"].index(rnd), 0), "kind": "WGP予選 決勝T",
                                      "a": name, "b": opp, "score": 1.0, "w": cfg["weights"]["wgpq_bracket"], "note": f"WGP予選 {rnd}"})
                pending = []
        m = re.match(r"(\d+)勝(\d+)敗", q.get("swiss") or "")
        if m and name in players:
            games.append({"date": wq_date, "order": (-1, 0), "kind": "WGP予選 スイス", "a": name, "b": "PS選手の平均",
                          "wins": int(m.group(1)), "losses": int(m.group(2)), "w": cfg["weights"]["wgpq_swiss"], "note": f"WGP予選 予選 {q['swiss']}"})
    ext = cfg["external"]
    for e in manual["players"]:
        name = e["player"]
        if name not in players:
            continue
        for t in e.get("tournaments", []):
            wl = ext["results"].get(t.get("kind"))
            md = re.search(r"(\d{1,2})月(\d{1,2})日?(?:\s*[〜~～-]\s*(\d{1,2})日)?", t.get("event", ""))
            if not wl or not md:
                continue
            tier = next((v for k, v in ext["tiers"].items() if k in t["event"]), ext["tiers"]["その他"])
            ev = t["event"].split("（")[0]
            games.append({"date": f"{cfg['season_year']}-{int(md.group(1)):02d}-{int(md.group(3) or md.group(2)):02d}", "order": (0, 0),
                          "kind": "外の大会", "a": name, "b": f"{ev}の相手", "fixed": tier, "wins": wl[0], "losses": wl[1],
                          "w": cfg["weights"]["external"], "note": f"{ev} {t.get('result', '')}"})
        g = e.get("wgp") or {}
        wl = ext["wgp"].get(g.get("result", ""))
        if wl:
            games.append({"date": cfg["dates"]["wgp"], "order": (0, 0), "kind": "外の大会", "a": name, "b": "WGP 2026の相手",
                          "fixed": ext["tiers"]["World Grand Prix"], "wins": wl[0], "losses": wl[1], "w": cfg["weights"]["external"],
                          "note": f"WGP 2026 {g.get('detail', '')}"})
    games.sort(key=lambda g: (g["date"], KIND_ORDER[g["kind"]], g["order"]))
    return players, games


def compute(cfg, players, games, weights=None):
    w_over = weights or {}
    R = {p: float(cfg["initial"]) for p in players}
    RD = {p: float(cfg["initial_rd"]) for p in players}
    last = {}
    n = defaultdict(int)
    hist = defaultdict(list)
    h2h = defaultdict(lambda: [0, 0])

    def age(p, d):
        # 前の試合から日がたつと RD が広がる（c² × 日数。上限は初期値）
        if p in last and d:
            days = (date.fromisoformat(d) - date.fromisoformat(last[p])).days
            RD[p] = min(math.sqrt(RD[p] ** 2 + cfg["rd_growth_per_day"] ** 2 * max(days, 0)), cfg["initial_rd"])
        last[p] = d
    for g in games:
        w = w_over.get(g["kind"], g["w"])
        if w <= 0:
            continue
        a = g["a"]
        age(a, g["date"])
        if "score" in g:
            b = g["b"]
            age(b, g["date"])
            ra, rda, rb, rdb = R[a], RD[a], R[b], RD[b]
            R[a], RD[a] = _update(ra, rda, [(rb, rdb, g["score"], w)])
            R[b], RD[b] = _update(rb, rdb, [(ra, rda, 1 - g["score"], w)])
            n[a] += 1; n[b] += 1
            if g["kind"] != "外の大会":
                h2h[(a, b)][0 if g["score"] == 1 else 1] += 1
                h2h[(b, a)][1 if g["score"] == 1 else 0] += 1
            for p, o, s, before in ((a, b, g["score"], ra), (b, a, 1 - g["score"], rb)):
                hist[p].append({"date": g["date"], "kind": g["kind"], "opponent": o, "result": "勝ち" if s == 1 else "負け",
                                "change": round(R[p] - before, 1), "rating": round(R[p], 1), "rd": round(RD[p], 1), "note": g["note"]})
        else:
            opp = g.get("fixed", sum(R.values()) / len(R))
            before = R[a]
            res = [(opp, 0.0, 1.0, w)] * g["wins"] + [(opp, 0.0, 0.0, w)] * g["losses"]
            R[a], RD[a] = _update(R[a], RD[a], res)
            n[a] += g["wins"] + g["losses"]
            hist[a].append({"date": g["date"], "kind": g["kind"], "opponent": f"{g['b']}（{round(opp)}）", "result": f"{g['wins']}勝{g['losses']}敗",
                            "change": round(R[a] - before, 1), "rating": round(R[a], 1), "rd": round(RD[a], 1), "note": g["note"]})
    return R, RD, n, hist, h2h


def build(out_dir):
    with open(os.path.join(DATA_DIR, "rating_settings.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    players, games = collect_games(cfg)
    R, RD, n, hist, h2h = compute(cfg, players, games)
    R2, RD2, n2, _, _ = compute(cfg, players, games, weights={"WGP予選 決勝T": 0, "WGP予選 スイス": 0, "外の大会": 0})
    order = sorted(players, key=lambda p: -R[p])
    order2 = sorted(players, key=lambda p: -R2[p])
    ps_games = defaultdict(int)
    for g in games:
        if g["kind"] == "PS個人戦":
            ps_games[g["a"]] += 1; ps_games[g["b"]] += 1
    rows = []
    for i, p in enumerate(order):
        rows.append({"rank": 1 + sum(1 for q in players if round(R[q], 1) > round(R[p], 1)), "player": p, "team": players[p],
                     "rating": round(R[p], 1), "rd": round(RD[p], 1), "low": round(R[p] - 2 * RD[p]), "high": round(R[p] + 2 * RD[p]),
                     "games": n[p], "ps_games": ps_games[p],
                     "ps_only": {"rank": order2.index(p) + 1, "rating": round(R2[p], 1), "rd": round(RD2[p], 1)},
                     "history": hist[p]})
    # 次の節の対戦ごとの、選手同士の勝つ確率と、チームの個人戦の期待（全部の組み合わせの平均）
    sched = _read_csv("schedule.csv")
    remaining = [r for r in sched if r.get("score1", "") == ""]
    next_section = None
    if remaining:
        sec = min(int(r["section"]) for r in remaining)
        matches = []
        for r in [x for x in sched if int(x["section"]) == sec]:
            t1 = [p for p in players if players[p] == r["team1"]]
            t2 = [p for p in players if players[p] == r["team2"]]
            pairs = [{"player": a, "opponent": b, "win_prob": round(win_prob(R[a], RD[a], R[b], RD[b]), 3)} for a in t1 for b in t2]
            avg = sum(x["win_prob"] for x in pairs) / len(pairs) if pairs else None
            matches.append({"date": r["date"], "half": r["half"], "round_no": int(r["round_no"]), "team1": r["team1"], "team2": r["team2"],
                            "team1_battle_win_prob": round(avg, 3) if avg is not None else None, "pairs": pairs})
        next_section = {"section": sec, "matches": matches}
    doc = {
        "updated": max((g["date"] for g in games), default=None),
        "method": "Glicko（初期値 1500・RD 200）。PS の個人戦、WGP予選、ほかの大会の成績から計算",
        "settings": cfg,
        "players": rows,
        "head_to_head": [{"player": a, "opponent": b, "win": x, "lose": y} for (a, b), (x, y) in sorted(h2h.items())],
        "next_section": next_section,
        "counts": {k: sum(1 for g in games if g["kind"] == k) for k in KIND_ORDER},
    }
    with open(os.path.join(out_dir, "rating.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    return rows


if __name__ == "__main__":
    import sys
    for r in build(sys.argv[1] if len(sys.argv) > 1 else "."):
        print(r["rank"], r["player"], r["rating"], "±", round(2 * r["rd"]), r["games"], "PSだけ", r["ps_only"]["rank"])
