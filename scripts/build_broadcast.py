"""配信で使うためのデータ broadcast.json を作る（2026-12-24〜）。

画面の加工は別のところで行う前提で、配信の話題になりそうな値をまとめて出す。
公開時（GitHub Pages のビルド）に scripts/build_site_data.py から呼ばれ、公開先の data/broadcast.json になる。
標準ライブラリだけで動く。chart_events.json と monthly.json は build_site_data.py が先に作ったものを読む。

元のデータ
    data/schedule.csv          … 試合の組み合わせと結果（BATTLE の取得数）
    data/battle_details.csv    … BATTLE ごとの選手・クラス・登録クラス・先攻後攻・勝敗（team1 側から見た値）
                                 BATTLE1〜3 は個人戦、4 はチームバトル、5 は 2-2 のときのチームバトル
    data/players.csv           … 選手とチーム
    data/history.csv           … Xフォロワー数・YouTube登録者数の推移
    data/contribution_history.csv … 貢献度の毎日の記録
    data/svlabo_leaderboards.csv … ランクマッチのクラス別100位以内（ファイルの先頭の期間が一番新しい）

シミュレーションは予想企画（site/yoso/yoso.js の Y.simulate）と同じ決め方。
残りの試合は、各チームのここまでの BATTLE の取得率から勝つ確率を決め、BATTLE を4つ（2-2 なら5つ目）乱数で決める。
順位は勝ち数、W/L DIFF、獲得 BATTLE 数の順。乱数の種は固定しているので、同じデータなら毎回同じ結果になる。
"""
import csv
import json
import os
import random
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from itertools import product

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(REPO_ROOT, "data")
SIM_RUNS = 20000
COND_RUNS = 5000
SEED = 2627
SCORES = ["4-0", "3-1", "3-2", "2-3", "1-3", "0-4"]
TEAM_BATTLE = "チームバトル"
# 区切りのよい数（あと何人で届くか）。今の数より大きい中で一番小さいもの
MILESTONE_STEPS = [(1000, 100), (10000, 1000), (100000, 5000), (10 ** 9, 10000)]


def _read_csv(name):
    path = os.path.join(DATA_DIR, name)
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _rate(w, n):
    return round(w / n * 100, 1) if n else None


def _rec(w, l):
    return {"win": w, "lose": l, "rate": _rate(w, w + l)}


def _comp_rank(values, key, reverse=True):
    """同じ値は同じ順位（2位が2人なら次は4位）。values は dict のリスト。順位を rank キーに入れる"""
    vals = [v for v in values if v.get(key) is not None]
    vals.sort(key=lambda v: v[key], reverse=reverse)
    for i, v in enumerate(vals):
        v["rank"] = 1 + sum(1 for x in vals if (x[key] > v[key] if reverse else x[key] < v[key]))
    return vals


def _played(r):
    return r.get("score1", "") != "" and r.get("score2", "") != ""


def _match_id(r):
    return f'{r["section"]}|{r["half"]}|{r["round_no"]}'


def _streaks(results):
    """results は古い順の True/False。今の連続（勝ちは正、負けは負）と、最長の連勝・連敗"""
    cur = 0
    best_w = best_l = run_w = run_l = 0
    for x in results:
        if x:
            run_w += 1; run_l = 0
        else:
            run_l += 1; run_w = 0
        best_w = max(best_w, run_w); best_l = max(best_l, run_l)
    for x in reversed(results):
        if cur == 0:
            cur = 1 if x else -1
        elif (cur > 0) == x:
            cur += 1 if x else -1
        else:
            break
    return {"current": cur, "longest_win": best_w, "longest_lose": best_l}


def _milestone(v):
    for limit, step in MILESTONE_STEPS:
        if v < limit:
            nxt = (v // step + 1) * step
            return {"next": nxt, "remaining": nxt - v}
    return None


# ---------------------------------------------------------------- 試合・BATTLE
def _load_battles(schedule):
    """battle_details.csv を、チームごとに見た行（自分・相手を入れ替えた2行）にする"""
    # 試合は「節と2チーム」で schedule.csv の行と結びつける。1日で終わる節（第3・6・10節）は、schedule.csv では
    # 前半・後半が空で ROUND が1〜4、battle_details.csv では前半戦・後半戦の ROUND 1〜2 になっていて、番号では結びつかないため。
    # half・round_no は schedule.csv の値にそろえる（2026-12-24 修正。それまではこの3節の日付が空になり、連勝などの並びがずれていた）
    match = {(r["section"], frozenset((r["team1"], r["team2"]))): r for r in schedule}
    rows = []
    for b in _read_csv("battle_details.csv"):
        m = match.get((b["section"], frozenset((b["team1"], b["team2"]))))
        no = int(b["battle_no"])
        kind = "individual" if no <= 3 else ("team" if no == 4 else "decider")
        win1 = b["winlose"] == "WIN"
        first1 = b["fise"] == "先攻"
        base = {"section": int(b["section"]), "half": m["half"] if m else b["half"], "round_no": int(m["round_no"] if m else b["round_no"]),
                "battle_no": no, "kind": kind, "date": m["date"] if m else "", "video_url": b.get("video_url", "")}
        for me, op, w, fst in ((1, 2, win1, first1), (2, 1, not win1, not first1)):
            rows.append({**base, "team": b[f"team{me}"], "opponent_team": b[f"team{op}"],
                         "player": b[f"player{me}"] if kind == "individual" else "", "opponent": b[f"player{op}"] if kind == "individual" else "",
                         "class": b[f"class{me}_used"], "pool": [c for c in b[f"class{me}_pool"].split("|") if c],
                         "opponent_class": b[f"class{op}_used"], "first": fst, "win": w})
    rows.sort(key=lambda r: (r["date"], r["section"], r["half"], r["round_no"], r["battle_no"]))
    return rows


def _team_games(schedule, tag):
    out = []
    for r in schedule:
        if not _played(r) or tag not in (r["team1"], r["team2"]):
            continue
        me = r["team1"] == tag
        s = (int(r["score1"]), int(r["score2"])) if me else (int(r["score2"]), int(r["score1"]))
        out.append({"section": int(r["section"]), "half": r["half"], "round_no": int(r["round_no"]), "date": r["date"],
                    "opponent": r["team2"] if me else r["team1"], "score": f"{s[0]}-{s[1]}", "win": s[0] > s[1]})
    out.sort(key=lambda g: (g["date"], g["section"], g["round_no"]))
    return out


def _base_table(schedule, tags):
    t = {x: {"w": 0, "l": 0, "diff": 0, "bp": 0, "lost": 0} for x in tags}
    for r in schedule:
        if not _played(r) or r["team1"] not in t or r["team2"] not in t:
            continue
        s1, s2 = int(r["score1"]), int(r["score2"])
        a, b = t[r["team1"]], t[r["team2"]]
        a["bp"] += s1; b["bp"] += s2; a["lost"] += s2; b["lost"] += s1; a["diff"] += s1 - s2; b["diff"] += s2 - s1
        if s1 > s2:
            a["w"] += 1; b["l"] += 1
        else:
            b["w"] += 1; a["l"] += 1
    return t


def _order(table):
    return sorted(table, key=lambda x: (-table[x]["w"], -table[x]["diff"], -table[x]["bp"]))


# ---------------------------------------------------------------- シミュレーション
def _simulate(schedule, tags, fixed, runs, rng):
    base = _base_table(schedule, tags)
    rate = {x: (base[x]["bp"] + 1) / (base[x]["bp"] + base[x]["lost"] + 2) for x in tags}
    rem = [r for r in schedule if not _played(r)]
    pos = {x: [0] * len(tags) for x in tags}
    for _ in range(runs):
        t = {x: dict(base[x]) for x in tags}
        for r in rem:
            f = fixed.get(_match_id(r))
            if f:
                s1, s2 = map(int, f.split("-"))
            else:
                ra, rb = rate[r["team1"]], rate[r["team2"]]
                p = ra * (1 - rb) / (ra * (1 - rb) + rb * (1 - ra))
                a = sum(1 for _ in range(4) if rng.random() < p)
                if a == 2:
                    s1, s2 = (3, 2) if rng.random() < p else (2, 3)
                else:
                    s1, s2 = a, 4 - a
            A, B = t[r["team1"]], t[r["team2"]]
            A["bp"] += s1; B["bp"] += s2; A["diff"] += s1 - s2; B["diff"] += s2 - s1
            if s1 > s2:
                A["w"] += 1; B["l"] += 1
            else:
                B["w"] += 1; A["l"] += 1
        order = sorted(tags, key=lambda x: (-t[x]["w"], -t[x]["diff"], -t[x]["bp"], rng.random()))
        for i, x in enumerate(order):
            pos[x][i] += 1
    return {x: [round(c / runs, 4) for c in pos[x]] for x in tags}, rate


def _possible_ranks(schedule, tags):
    """残りの試合の勝ち負けを全部試して、勝ち数だけで見た最高・最低の順位を出す（W/L DIFF などで並びが変わる分は
    「並ぶ」として扱う）。残りが16試合より多いときは数が多すぎるので出さない"""
    base = _base_table(schedule, tags)
    rem = [r for r in schedule if not _played(r)]
    if len(rem) > 16:
        return None
    out = {x: {"best": len(tags), "worst": 1, "best_if_win_all": len(tags), "worst_if_win_all": 1} for x in tags}
    for res in product((True, False), repeat=len(rem)):
        w = {x: base[x]["w"] for x in tags}
        for r, a in zip(rem, res):
            w[r["team1" if a else "team2"]] += 1
        for x in tags:
            above = sum(1 for y in tags if y != x and w[y] > w[x])
            tied = sum(1 for y in tags if y != x and w[y] == w[x])
            best, worst = above + 1, above + tied + 1
            o = out[x]
            o["best"] = min(o["best"], best); o["worst"] = max(o["worst"], worst)
            mine = [a if r["team1"] == x else (not a) for r, a in zip(rem, res) if x in (r["team1"], r["team2"])]
            if all(mine):
                o["best_if_win_all"] = min(o["best_if_win_all"], best); o["worst_if_win_all"] = max(o["worst_if_win_all"], worst)
    return out


def _scenarios(schedule, tags, next_rows):
    """次の節の勝ち負けの組み合わせ（2^試合数）ごとに、チームの順位が確定・消滅するかを、残りの試合を全部試して出す。
    勝ち数だけで見る（並んだ相手は、最高では上、最低では下として数える）。k は 1位、3位以内、4位以内"""
    base = _base_table(schedule, tags)
    rem = [r for r in schedule if not _played(r)]
    if len(rem) > 16 or not next_rows:
        return None
    ids = [_match_id(r) for r in next_rows if not _played(r)]
    pos = {_match_id(r): i for i, r in enumerate(rem)}
    agg = {}
    for res in product((True, False), repeat=len(rem)):
        w = {x: base[x]["w"] for x in tags}
        for r, a in zip(rem, res):
            w[r["team1" if a else "team2"]] += 1
        key = tuple(res[pos[i]] for i in ids)
        a = agg.setdefault(key, {x: [len(tags), 1] for x in tags})
        for x in tags:
            above = sum(1 for y in tags if y != x and w[y] > w[x])
            tied = sum(1 for y in tags if y != x and w[y] == w[x])
            a[x][0] = min(a[x][0], above + 1); a[x][1] = max(a[x][1], above + tied + 1)
    rows_by_id = {_match_id(r): r for r in next_rows}
    out = []
    for key, a in sorted(agg.items(), reverse=True):
        winners = [rows_by_id[i]["team1" if k else "team2"] for i, k in zip(ids, key)]
        st = {}
        for x in tags:
            best, worst = a[x]
            st[x] = {"best": best, "worst": worst,
                     **{f"top{k}": ("clinched" if worst <= k else "eliminated" if best > k else "open") for k in (1, 3, 4)}}
        out.append({"winners": winners, "teams": st})
    return out


def _results_list(schedule, tags, battles):
    """消化した全試合。試合の前の順位（前の節が終わった時点）と、下位が上位に勝った試合、個人戦で負け越して勝った試合の印"""
    played = sorted([r for r in schedule if _played(r)], key=lambda r: (int(r["section"]), r["date"], int(r["round_no"])))
    out = []
    for r in played:
        sec = int(r["section"])
        before = [x for x in schedule if _played(x) and int(x["section"]) < sec]
        order = _order(_base_table(before, tags)) if before else None
        s1, s2 = int(r["score1"]), int(r["score2"])
        win, lose = (r["team1"], r["team2"]) if s1 > s2 else (r["team2"], r["team1"])
        bs = [b for b in battles if b["team"] == win and b["section"] == sec and b["half"] == r["half"] and b["round_no"] == int(r["round_no"])]
        ind = sum(1 for b in bs if b["kind"] == "individual" and b["win"])
        out.append({"section": sec, "half": r["half"], "date": r["date"], "round_no": int(r["round_no"]),
                    "team1": r["team1"], "team2": r["team2"], "score": f"{s1}-{s2}", "winner": win,
                    "rank_before": {r["team1"]: order.index(r["team1"]) + 1, r["team2"]: order.index(r["team2"]) + 1} if order else None,
                    "upset": bool(order) and order.index(win) - order.index(lose) >= 3,
                    "winner_individual": f"{ind}-{3 - ind}" if bs else None,
                    "comeback": bool(bs) and ind <= 1,
                    "decider": s1 + s2 == 5})
    return out


def _standings_by_section(schedule, tags):
    """節が終わるごとの順位"""
    secs = sorted({int(r["section"]) for r in schedule if _played(r)})
    out = []
    for sec in secs:
        rows = [r for r in schedule if _played(r) and int(r["section"]) <= sec]
        t = _base_table(rows, tags)
        out.append({"section": sec, "teams": [{"rank": i + 1, "tag": x, "win": t[x]["w"], "lose": t[x]["l"], "diff": t[x]["diff"], "battles_won": t[x]["bp"]}
                                              for i, x in enumerate(_order(t))]})
    return out


def _section_report(schedule, tags, battles, results, standings_by_section):
    """節ごとのまとめ（2026-12-24〜。配信の「節ごとの自動レポート」用）。
    その節の試合、前の節からの順位の上下、首位、その節で3連勝以上になったチームと選手、その節の個人戦の勝ち負け、
    記録の更新（通算の最多勝・最長連勝で、その節に出た選手が上位3位に入った・1位に立った・並んだ・1位のまま伸ばした）"""
    order = {x["section"]: [t["tag"] for t in x["teams"]] for x in standings_by_section}
    secs = [x["section"] for x in standings_by_section]
    out = []
    team_runs = defaultdict(int)
    player_runs = defaultdict(int)
    # 記録の更新（2026-12-24〜）: 節が終わった時点の通算の最多勝・最長連勝で、上位3位に新しく入った、1位に立った・並んだ選手
    REC = (("most_wins", "最多勝"), ("longest_win_streak", "最長連勝"))
    wins, best_run = defaultdict(int), defaultdict(int)
    team_of = {}
    prev_rank = {k: {} for k, _ in REC}
    prev_val = {k: {} for k, _ in REC}

    def ranks(values):
        vals = {p: v for p, v in values.items() if v > 0}
        return {p: 1 + sum(1 for q in vals.values() if q > v) for p, v in vals.items()}, vals
    for i, sec in enumerate(secs):
        after = order[sec]
        before = order[secs[i - 1]] if i > 0 else None
        ms = [r for r in results if r["section"] == sec]
        for r in ms:
            loser = r["team2"] if r["winner"] == r["team1"] else r["team1"]
            team_runs[r["winner"]] = max(team_runs[r["winner"]], 0) + 1
            team_runs[loser] = min(team_runs[loser], 0) - 1
        ind = [b for b in battles if b["section"] == sec and b["kind"] == "individual"]
        for b in sorted(ind, key=lambda b: (b["date"], b["round_no"], b["battle_no"])):
            p = b["player"]
            team_of[p] = b["team"]
            player_runs[p] = (max(player_runs[p], 0) + 1) if b["win"] else (min(player_runs[p], 0) - 1)
            if b["win"]:
                wins[p] += 1
            best_run[p] = max(best_run[p], player_runs[p])
        played_players = {b["player"] for b in ind}
        updates = []
        for key, label in REC:
            cur = wins if key == "most_wins" else best_run
            rk, vals = ranks(cur)
            top = [p for p, r in rk.items() if r == 1]
            for p, r in sorted(rk.items(), key=lambda kv: (kv[1], kv[0])):
                pr, pv = prev_rank[key].get(p), prev_val[key].get(p, 0)
                if r > 3 or p not in played_players or vals[p] == pv:
                    continue  # その節に出て、値が増えた選手だけ
                if sum(1 for v in vals.values() if v >= vals[p]) > 3:
                    continue  # 同じ値の選手が多い（シーズン序盤など）ときは、上位3人に入っていないとみなして出さない
                if r == 1:
                    was_alone = sum(1 for q in prev_rank[key].values() if q == 1) == 1
                    status = (("1位に並んだ" if len(top) > 1 else "1位に立った") if pr != 1
                              else "1位で並んだまま" if len(top) > 1 else "1位を伸ばした" if was_alone else "単独1位に立った")
                elif pr is None or pr > 3:
                    status = "上位3位に入った"
                else:
                    continue
                updates.append({"record": key, "label": label, "player": p, "team": team_of.get(p, ""), "value": vals[p], "rank": r, "status": status})
            prev_val[key] = dict(cur)
            prev_rank[key] = rk
        out.append({
            "section": sec,
            "dates": sorted({r["date"] for r in ms}),
            "matches": [{k: r[k] for k in ("half", "round_no", "team1", "team2", "score", "winner", "upset", "comeback", "decider", "winner_individual")} for r in ms],
            "leader": after[0],
            "leader_changed": bool(before) and before[0] != after[0],
            "rank_changes": [{"tag": t, "before": (before.index(t) + 1) if before else None, "after": after.index(t) + 1,
                              "move": (before.index(t) - after.index(t)) if before else 0} for t in after],
            "team_streaks": [{"tag": t, "streak": team_runs[t]} for t in tags if abs(team_runs[t]) >= 3],
            "player_streaks": [{"name": p, "streak": player_runs[p]} for p in sorted(played_players) if abs(player_runs[p]) >= 3],
            "record_updates": updates,
            "individual": [{"player": b["player"], "team": b["team"], "opponent": b["opponent"], "opponent_team": b["opponent_team"],
                            "class": b["class"], "opponent_class": b["opponent_class"], "first": b["first"], "win": b["win"], "battle_no": b["battle_no"]}
                           for b in ind if b["win"]],
        })
    return out


# ---------------------------------------------------------------- 選手のフォロワー
def _followers():
    """選手ごとの X・YouTube の今の数、7日前・30日前からの増加、次の区切りの数"""
    series = defaultdict(dict)
    for r in _read_csv("history.csv"):
        if r["period"] != "current" or r["metric"] not in ("followers", "youtube_subscribers"):
            continue
        try:
            series[(r["player_name"], r["metric"])][r["date"]] = int(float(r["value"]))
        except ValueError:
            pass
    out = defaultdict(dict)
    for (name, metric), s in series.items():
        days = sorted(s)
        last = days[-1]
        cur = s[last]

        def ago(n):
            target = (date.fromisoformat(last) - timedelta(days=n)).isoformat()
            prev = [d for d in days if d <= target]
            return cur - s[prev[-1]] if prev and (date.fromisoformat(last) - date.fromisoformat(prev[-1])).days <= n + 3 else None
        key = "x" if metric == "followers" else "youtube"
        out[name][key] = {"value": cur, "date": last, "inc_7d": ago(7), "inc_30d": ago(30), "milestone": _milestone(cur)}
    return out


def _contribution():
    rows = _read_csv("contribution_history.csv")
    dates = sorted({r["date"] for r in rows})
    if not dates:
        return {}, None, None
    last = dates[-1]
    prev = None
    for d in reversed(dates[:-1]):
        if (date.fromisoformat(last) - date.fromisoformat(d)).days >= 7:
            prev = d
            break
    by = defaultdict(dict)
    for r in rows:
        by[r["player_name"]][r["date"]] = r
    out = {}
    for name, d in by.items():
        if last not in d:
            continue
        r = d[last]
        out[name] = {"total": float(r["total"]), "rank": int(r["rank"]),
                     "rank_7d_ago": int(d[prev]["rank"]) if prev and prev in d else None,
                     "total_7d_ago": float(d[prev]["total"]) if prev and prev in d else None}
    return out, last, prev


def _ladder(names):
    """一番新しい期間の100位以内（クラスごと）と、記録のある全期間の回数・最高レート。選手名が players.csv と同じ行だけ"""
    rows = _read_csv("svlabo_leaderboards.csv")
    if not rows:
        return {}, None
    latest = rows[0]["period"]
    out = {n: {"latest": [], "count_all": 0, "best_rating": None} for n in names}
    for r in rows:
        n = r["player_name"]
        if n not in out:
            continue
        o = out[n]
        o["count_all"] += 1
        try:
            v = int(r["rating"])
        except ValueError:
            v = None
        if v is not None and (o["best_rating"] is None or v > o["best_rating"]["rating"]):
            o["best_rating"] = {"rating": v, "period": r["period"], "class": r["class"], "rank": int(r["rank"])}
        if r["period"] == latest:
            o["latest"].append({"class": r["class"], "rank": int(r["rank"]), "rating": v})
    for o in out.values():
        o["latest"].sort(key=lambda x: x["rank"])
    return out, latest


# ---------------------------------------------------------------- まとめ
def build(out_dir):
    schedule = _read_csv("schedule.csv")
    players = _read_csv("players.csv")
    team_name = {}
    roster = defaultdict(list)
    for p in players:
        team_name[p["team_tag"]] = p["team_name"]
        roster[p["team_tag"]].append(p["player_name"])
    tags = list(team_name)
    battles = _load_battles(schedule)
    played = [r for r in schedule if _played(r)]
    remaining = [r for r in schedule if not _played(r)]
    done_section = max((int(r["section"]) for r in played), default=0)

    # ---- チーム
    base = _base_table(schedule, tags)
    order = _order(base)
    teams = []
    for tag in tags:
        g = _team_games(schedule, tag)
        mine = [b for b in battles if b["team"] == tag]
        kinds = {k: _rec(sum(1 for b in mine if b["kind"] == k and b["win"]), sum(1 for b in mine if b["kind"] == k and not b["win"]))
                 for k in ("individual", "team", "decider")}
        fs = {k: _rec(sum(1 for b in mine if b["first"] == f and b["win"]), sum(1 for b in mine if b["first"] == f and not b["win"]))
              for k, f in (("first", True), ("second", False))}
        # 個人戦（BATTLE1〜3）が終わった時点の取得数ごとの、試合の勝ち負け
        after3 = defaultdict(lambda: [0, 0])
        by_match = defaultdict(list)
        for b in mine:
            by_match[(b["section"], b["half"], b["round_no"])].append(b)
        for key, bs in by_match.items():
            ind = sum(1 for b in bs if b["kind"] == "individual" and b["win"])
            game = next((x for x in g if (x["section"], x["half"], x["round_no"]) == key), None)
            if game:
                after3[f"{ind}-{3 - ind}"][0 if game["win"] else 1] += 1
        classes = defaultdict(lambda: {"used": 0, "win": 0, "registered": 0})
        for b in mine:
            for c in b["pool"]:
                classes[(b["kind"], c)]["registered"] += 1
            if b["class"]:
                c = classes[(b["kind"], b["class"])]
                c["used"] += 1; c["win"] += 1 if b["win"] else 0
        st = base[tag]
        teams.append({
            "tag": tag, "name": team_name[tag], "rank": order.index(tag) + 1,
            "win": st["w"], "lose": st["l"], "diff": st["diff"], "battles_won": st["bp"], "battles_lost": st["lost"],
            "battle_rate": _rate(st["bp"], st["bp"] + st["lost"]),
            "form": [{"section": x["section"], "opponent": x["opponent"], "score": x["score"], "win": x["win"]} for x in g[-5:]],
            "streak": _streaks([x["win"] for x in g]),
            "score_counts": {s: sum(1 for x in g if x["score"] == s) for s in SCORES},
            "battles": kinds, "first_second": fs,
            "after_individual": {k: {"match_win": v[0], "match_lose": v[1]} for k, v in sorted(after3.items(), reverse=True)},
            "classes": [{"kind": k, "class": c, "used": v["used"], "registered": v["registered"], "win": v["win"], "lose": v["used"] - v["win"],
                         "rate": _rate(v["win"], v["used"])} for (k, c), v in sorted(classes.items(), key=lambda kv: (kv[0][0], -kv[1]["used"]))],
            "remaining": [{"section": int(r["section"]), "date": r["date"], "opponent": r["team2"] if r["team1"] == tag else r["team1"]}
                          for r in remaining if tag in (r["team1"], r["team2"])],
        })
    teams.sort(key=lambda t: t["rank"])

    # ---- 選手（個人戦だけ）
    contrib, contrib_date, contrib_prev = _contribution()
    follow = _followers()
    monthly = _read_json(os.path.join(out_dir, "monthly.json")) or {}
    month = (monthly.get("months") or [None])[-1]
    ladder, ladder_period = _ladder([p["player_name"] for p in players])
    month_rank = defaultdict(dict)
    if month:
        for m in monthly.get("metrics", []):
            vals = [{"name": n, "v": p["months"][month][m["key"]]} for n, p in monthly.get("players", {}).items()
                    if p.get("months", {}).get(month, {}).get(m["key"]) is not None]
            for v in _comp_rank(vals, "v"):
                month_rank[v["name"]][m["key"]] = {"value": v["v"], "rank": v["rank"], "of": len(vals)}
    team_matches = Counter()
    for r in played:
        team_matches[r["team1"]] += 1; team_matches[r["team2"]] += 1
    plist = []
    for p in players:
        name, tag = p["player_name"], p["team_tag"]
        mine = [b for b in battles if b["kind"] == "individual" and b["player"] == name]
        w = sum(1 for b in mine if b["win"])
        cls = defaultdict(lambda: {"used": 0, "win": 0, "registered": 0})
        for b in mine:
            for c in b["pool"]:
                cls[c]["registered"] += 1
            cls[b["class"]]["used"] += 1; cls[b["class"]]["win"] += 1 if b["win"] else 0
        by_no = {str(n): _rec(sum(1 for b in mine if b["battle_no"] == n and b["win"]), sum(1 for b in mine if b["battle_no"] == n and not b["win"])) for n in (1, 2, 3)}
        vs_team = defaultdict(lambda: [0, 0])
        for b in mine:
            vs_team[b["opponent_team"]][0 if b["win"] else 1] += 1
        plist.append({
            "name": name, "team": tag,
            "games": len(mine), "win": w, "lose": len(mine) - w, "rate": _rate(w, len(mine)),
            "team_matches": team_matches[tag], "appearance_rate": _rate(len(mine), team_matches[tag]),
            "streak": _streaks([b["win"] for b in mine]),
            "first_second": {k: _rec(sum(1 for b in mine if b["first"] == f and b["win"]), sum(1 for b in mine if b["first"] == f and not b["win"])) for k, f in (("first", True), ("second", False))},
            "by_battle_no": by_no,
            "classes": sorted([{"class": c, "used": v["used"], "registered": v["registered"], "win": v["win"], "lose": v["used"] - v["win"], "rate": _rate(v["win"], v["used"])}
                               for c, v in cls.items()], key=lambda x: (-x["used"], -x["registered"])),
            "vs_team": {k: _rec(*v) for k, v in sorted(vs_team.items())},
            "vs_class": {c: _rec(sum(1 for b in mine if b["opponent_class"] == c and b["win"]), sum(1 for b in mine if b["opponent_class"] == c and not b["win"]))
                         for c in sorted({b["opponent_class"] for b in mine if b["opponent_class"]})},
            "results": [{"section": b["section"], "date": b["date"], "battle_no": b["battle_no"], "opponent": b["opponent"], "opponent_team": b["opponent_team"],
                         "class": b["class"], "opponent_class": b["opponent_class"], "first": b["first"], "win": b["win"], "video_url": b["video_url"]} for b in mine],
            "x": follow.get(name, {}).get("x"), "youtube": follow.get(name, {}).get("youtube"),
            "contribution": contrib.get(name),
            "ladder": ladder.get(name),
            "monthly": month_rank.get(name, {}),
        })
    for key in ("win", "rate"):
        vals = [{"p": p, "v": p[key] if (key != "rate" or p["games"] >= 3) else None} for p in plist]
        for v in _comp_rank(vals, "v"):
            v["p"][f"{key}_rank"] = v["rank"]

    # ---- クラス（個人戦とチームバトル）
    def class_table(kind):
        t = defaultdict(lambda: {"used": 0, "win": 0, "registered": 0})
        for b in battles:
            if (b["kind"] == "individual") != (kind == "individual"):
                continue
            for c in b["pool"]:
                t[c]["registered"] += 1
            if b["class"]:
                t[b["class"]]["used"] += 1; t[b["class"]]["win"] += 1 if b["win"] else 0
        return sorted([{"class": c, "used": v["used"], "registered": v["registered"], "pick_rate": _rate(v["used"], v["registered"]),
                        "win": v["win"], "lose": v["used"] - v["win"], "rate": _rate(v["win"], v["used"])} for c, v in t.items()], key=lambda x: -x["used"])
    vs = defaultdict(lambda: [0, 0])
    for b in battles:
        if b["kind"] == "individual" and b["class"] and b["opponent_class"] and b["class"] != b["opponent_class"]:
            vs[(b["class"], b["opponent_class"])][0 if b["win"] else 1] += 1
    first_all = [b for b in battles if b["first"]]
    classes = {
        "individual": class_table("individual"), "team_battle": class_table("team"),
        "matchups": [{"class": a, "opponent_class": c, **_rec(*v)} for (a, c), v in sorted(vs.items())],
        "first_player_rate": {k: _rate(sum(1 for b in first_all if b["kind"] in ks and b["win"]), sum(1 for b in first_all if b["kind"] in ks))
                              for k, ks in (("all", ("individual", "team", "decider")), ("individual", ("individual",)), ("team_battle", ("team", "decider")))},
    }

    # ---- シミュレーション
    rng = random.Random(SEED)
    pos, rate = _simulate(schedule, tags, {}, SIM_RUNS, rng) if remaining else ({}, {})
    possible = _possible_ranks(schedule, tags) if remaining else None
    sim = None
    if remaining:
        sim = {"runs": SIM_RUNS, "remaining_matches": len(remaining),
               "battle_rate_used": {x: round(rate[x], 4) for x in tags},
               "teams": [{"tag": x, "positions": pos[x], "first": pos[x][0], "top3": round(sum(pos[x][:3]), 4), "top4": round(sum(pos[x][:4]), 4),
                          "possible": possible[x] if possible else None} for x in sorted(tags, key=lambda x: (-pos[x][0], -sum(pos[x][:3])))]}

    # ---- 次の節
    next_section = None
    if remaining:
        sec = min(int(r["section"]) for r in remaining)
        rows = sorted([r for r in schedule if int(r["section"]) == sec], key=lambda r: (r["date"], r["half"], int(r["round_no"])))
        pmap = {p["name"]: p for p in plist}
        matches = []
        for r in rows:
            t1, t2 = r["team1"], r["team2"]
            h2h = []
            for g in _team_games(schedule, t1):
                if g["opponent"] == t2:
                    bs = [b for b in battles if b["team"] == t1 and b["section"] == g["section"] and b["half"] == g["half"] and b["round_no"] == g["round_no"]]
                    h2h.append({**g, "battles": [{"battle_no": b["battle_no"], "kind": b["kind"], "player": b["player"], "opponent": b["opponent"],
                                                   "class": b["class"], "opponent_class": b["opponent_class"], "win": b["win"]} for b in bs]})
            # 両チームの選手同士の、今季の個人戦の対戦
            pairs = [{"section": b["section"], "player": b["player"], "opponent": b["opponent"], "class": b["class"], "opponent_class": b["opponent_class"], "win": b["win"]}
                     for b in battles if b["kind"] == "individual" and b["team"] == t1 and b["player"] in roster[t1] and b["opponent"] in roster[t2]]
            cond = []
            if not _played(r):
                for s in SCORES:
                    cp, _ = _simulate(schedule, tags, {_match_id(r): s}, COND_RUNS, random.Random(SEED))
                    cond.append({"score": s, "teams": {x: {"first": cp[x][0], "top3": round(sum(cp[x][:3]), 4), "top4": round(sum(cp[x][:4]), 4)} for x in tags}})
            ra, rb = rate.get(t1), rate.get(t2)
            p1 = ra * (1 - rb) / (ra * (1 - rb) + rb * (1 - ra)) if ra and rb else None
            matches.append({
                "section": sec, "half": r["half"], "date": r["date"], "weekday": r["weekday"], "time": r["time"], "round_no": int(r["round_no"]),
                "team1": t1, "team2": t2, "played": _played(r), "score": f'{r["score1"]}-{r["score2"]}' if _played(r) else None,
                "battle_win_prob_team1": round(p1, 4) if p1 else None,
                "head_to_head": h2h, "player_matchups": pairs,
                "players": {t: [{"name": n, "games": pmap[n]["games"], "win": pmap[n]["win"], "lose": pmap[n]["lose"], "rate": pmap[n]["rate"],
                                 "streak": pmap[n]["streak"]["current"], "vs_opponent": pmap[n]["vs_team"].get(t2 if t == t1 else t1),
                                 "classes": [c["class"] for c in pmap[n]["classes"] if c["used"]]} for n in roster[t] if n in pmap] for t in (t1, t2)},
                "if_result": cond,
            })
        next_section = {"section": sec, "matches": matches, "scenarios": _scenarios(schedule, tags, rows)}

    # ---- 全試合と節ごとの順位、節ごとのクラスの使われ方（個人戦・チームバトル）
    results = _results_list(schedule, tags, battles)
    standings_by_section = _standings_by_section(schedule, tags)
    section_report = _section_report(schedule, tags, battles, results, standings_by_section)
    class_by_section = []
    for sec in sorted({b["section"] for b in battles}):
        for kind, ks in (("individual", ("individual",)), ("team_battle", ("team", "decider"))):
            c = Counter(b["class"] for b in battles if b["section"] == sec and b["kind"] in ks and b["class"])
            class_by_section.append({"section": sec, "kind": kind, "counts": dict(c.most_common())})

    # ---- 最近の配信と出演（直近14日。chart_events.json と同じ配信の選び方）
    ev = (_read_json(os.path.join(out_dir, "chart_events.json")) or {}).get("events", [])
    last = max((e["date"] for e in ev), default=None)
    recent = None
    if last:
        frm = (date.fromisoformat(last) - timedelta(days=13)).isoformat()
        recent = {"from": frm, "to": last,
                  "streams": sorted([e for e in ev if e["type"] == "stream" and e["date"] >= frm], key=lambda e: -e.get("views", 0))[:10],
                  "events": sorted([e for e in ev if e["type"] == "event" and e["date"] >= frm], key=lambda e: e["date"], reverse=True)}

    # ---- 記録（シーズンの上位）
    def top(lst, key, n=5, min_games=0):
        vals = [x for x in lst if x.get(key) is not None and x.get("games", 99) >= min_games]
        return [{"name": v.get("name", v.get("tag")), "team": v.get("team", v.get("tag")), "value": v[key], "rank": v["rank"]} for v in _comp_rank(vals, key)[:n]]
    for p in plist:
        p["_lw"] = p["streak"]["longest_win"]
        p["_x7"] = (p["x"] or {}).get("inc_7d")
        p["_cur"] = p["streak"]["current"] if p["streak"]["current"] > 0 else None
        lad = (p["ladder"] or {}).get("latest") or []
        p["_lad"] = -lad[0]["rank"] if lad else None
    records = {
        "most_wins": top(plist, "win"), "best_rate_min5": top(plist, "rate", min_games=5),
        "longest_win_streak": top(plist, "_lw"), "current_win_streak": top(plist, "_cur"),
        "x_inc_7d": top(plist, "_x7"),
        # 一番新しい期間のランクマッチの最高順位（値はマイナスにした順位。-1 が1位）
        "ladder_latest_best_rank": [{**x, "value": -x["value"]} for x in top(plist, "_lad", n=10)],
        "team_battle_rate": [{"tag": t["tag"], **t["battles"]["team"]} for t in sorted(teams, key=lambda t: -(t["battles"]["team"]["rate"] or 0))],
        "decider": [{"tag": t["tag"], **t["battles"]["decider"]} for t in teams if t["battles"]["decider"]["win"] + t["battles"]["decider"]["lose"]],
    }
    for p in plist:
        for k in ("_lw", "_x7", "_cur", "_lad"):
            p.pop(k, None)

    out = {
        "generated": datetime.now(timezone(timedelta(hours=9))).date().isoformat(),
        "last_match_date": max((r["date"] for r in played), default=None),
        "ladder_period": ladder_period,
        "done_section": done_section,
        "contribution_date": contrib_date, "contribution_compared_with": contrib_prev,
        "month": month,
        "teams": teams, "simulation": sim, "next_section": next_section,
        "results": results, "standings_by_section": standings_by_section, "class_by_section": class_by_section,
        "section_report": section_report,
        "players": plist, "classes": classes, "records": records, "recent": recent,
    }
    with open(os.path.join(out_dir, "broadcast.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    return out


if __name__ == "__main__":
    import sys
    build(sys.argv[1] if len(sys.argv) > 1 else ".")
