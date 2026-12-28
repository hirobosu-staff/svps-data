"""配信のタイミングと再生数の調査（stream_timing.json）を作る（2026-12-28〜）。

利用者「再生数ブーストがかかるタイミングを分析したい。新弾初日や、最終日、PSミラー、PS応援、PS直後など、カレンダーと見合わせて」
「各選手について、節目のタイミングでの配信率を調べておいてほしい」「配信タイミングとその分析に関する調査をまとめた記事も配信に載せて」。
ranking-card.html の「配信タイミング」の画像が読む。公開時に build_site_data.py から呼ばれる。標準ライブラリだけで動く。

再生数の伸び
    対象は YouTube の20分以上の配信（再生数のあるもの）。2025-07-17（第2弾）から、再生数がまだ伸びている直近7日を除いた日まで。
    各配信の再生数を、同じ選手の前後30日の配信の再生数の中央値（その配信を除く。5本以上あるときだけ）で割り、何倍かを出す。
    タイミングごとに、その倍率の中央値と、1.5倍以上だった配信の割合を出す。
    日付は日本時間で、朝4時までに始めた配信は前の日に数える。
節目の日の配信率
    選手ごとに、記録の始まり（最初の配信の日）から今日までのうち、その日に10分以上配信した割合。全プラットフォーム。

カレンダー
    新弾（パックの追加日）と後半戦の始まりの日は、おんJシャドビヨ部 wiki の MPランキングのシーズン表
    （https://onjshadowverse-worlds-beyond.game-info.wiki/d/MPランキング）で確かめた。2026-12-24 は小型の追加。
    シーズン最終日は、シーズンが切り替わる日の前日。PS の試合日は data/schedule.csv（結果の入っている試合）。
    PSミラー … PS の試合日のミラー・同時視聴の配信（タイトルで判定）
    PS応援   … PS の試合日の応援・観戦の配信（PS の語があるか、自チームの試合日のもの）
    PS直後   … PS の試合日に、その日の最初の試合の4時間後より後に始めた配信
"""
import collections
import csv
import json
import os
import re
import statistics as stt
from datetime import date, datetime, timedelta, timezone

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(REPO_ROOT, "data")
JST = timezone(timedelta(hours=9))
PACKS = [("2025-07-17", "インフィニティ・エボルヴ"), ("2025-08-28", "絶傑の継承者"), ("2025-10-29", "蒼空の六竜"),
         ("2025-12-29", "花酔遊戯"), ("2026-02-26", "アポカリプス・パクト"), ("2026-04-28", "神殺し・アナテマ"),
         ("2026-06-29", "クロニクル・オブ・デスティニー"), ("2026-08-27", "アズヴォルト・レヴナント"),
         ("2026-10-28", "ニーゲルヘリア神殺事件"), ("2026-12-24", "トゥインクル・スノーフェスタ")]
HALF = ["2025-09-29", "2025-11-27", "2026-01-27", "2026-03-30", "2026-05-28", "2026-07-29", "2026-09-29", "2026-11-26"]
PS_OPEN = date(2026, 7, 11)
FINAL_DRAFT = date(2026, 6, 21)  # 最終ドラフト（PS の選手が決まった日）
T0 = date(2025, 7, 17)
MIRROR = re.compile(r"ミラー|同時視聴|同視|ウォッチパーティ|watch ?party", re.I)
CHEER = re.compile(r"応援|観戦|見守")
PSWORD = re.compile(r"PS|プレミア|Premier|プレシリ", re.I)
CATS = [("normal", "ふだん"), ("pack1", "新弾初日"), ("pack2", "新弾2日目"), ("half1", "後半戦初日"), ("last", "シーズン最終日"),
        ("mirror", "PSミラー"), ("cheer", "PS応援"), ("after", "PS直後")]
RATE_COLS = [("normal", "ふだん"), ("pack1", "新弾初日"), ("pack2", "新弾2日目"), ("half1", "後半戦初日"), ("last", "シーズン最終日"),
             ("own", "自チームの試合日"), ("other", "他チームだけの試合日")]


def _p(x):
    return datetime.fromisoformat(x.replace("Z", "+00:00"))


def _day(s):
    return (_p(s["start_at"]).astimezone(JST) - timedelta(hours=4)).date()


def build(out_dir):
    path = os.path.join(DATA_DIR, "streams.json")
    if not os.path.exists(path):
        return 0
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    from other_streams import all_other_streams  # 同じ scripts/ にある
    with open(os.path.join(DATA_DIR, "players.csv"), encoding="utf-8-sig", newline="") as f:
        players = {p["player_name"]: p for p in csv.DictReader(f)}
    streams = [s for s in doc.get("streams", []) + all_other_streams()
               if s.get("status") == "ok" and s.get("start_at") and s.get("player_name") in players]
    today = datetime.now(JST).date()
    t1 = today - timedelta(days=7)
    packs = [date.fromisoformat(d) for d, _ in PACKS]
    half = [date.fromisoformat(d) for d in HALF]
    starts = sorted([d for d in packs if d != date(2026, 12, 24)] + half)
    lastday = {d - timedelta(days=1) for d in starts[1:]}
    ps = {}
    with open(os.path.join(DATA_DIR, "schedule.csv"), encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r.get("score1", "") == "":
                continue
            st = datetime.fromisoformat(f"{r['date']}T{r.get('time') or '17:30'}:00+09:00")
            d = date.fromisoformat(r["date"])
            e = ps.setdefault(d, {"start": st, "teams": set()})
            e["start"] = min(e["start"], st)
            e["teams"] |= {r["team1"], r["team2"]}

    def cats(s):
        d, t, out = _day(s), s.get("title") or "", []
        if d in packs:
            out.append("pack1")
        if d in {x + timedelta(days=1) for x in packs}:
            out.append("pack2")
        if d in half:
            out.append("half1")
        if d in lastday:
            out.append("last")
        if d in ps:
            own = s.get("team_tag") in ps[d]["teams"]
            if MIRROR.search(t):
                out.append("mirror")
            elif CHEER.search(t) and (PSWORD.search(t) or own):
                out.append("cheer")
            elif _p(s["start_at"]) >= ps[d]["start"] + timedelta(hours=4):
                out.append("after")
        return out or ["normal"]

    # 再生数の伸び
    by = collections.defaultdict(list)
    for s in streams:
        if (s.get("platform") or "youtube") == "youtube" and s.get("view_count") is not None and (s.get("duration_sec") or 0) >= 1200 and T0 <= _day(s):
            by[s["player_name"]].append(s)
    ratios = []  # (倍率, 配信)
    for name, items in by.items():
        times = [(_p(x["start_at"]), x["view_count"], x) for x in items]
        for t, v, s in times:
            if _day(s) > t1:
                continue
            near = [vv for tt, vv, xx in times if xx is not s and abs((tt - t).days) <= 30]
            if len(near) < 5:
                continue
            b = stt.median(near)
            if b > 0:
                ratios.append((v / b, s))
    res = collections.defaultdict(list)
    for r, s in ratios:
        for c in cats(s):
            res[c].append(r)

    def summary(v):
        return {"n": len(v), "median": round(stt.median(v), 3), "share15": round(sum(x >= 1.5 for x in v) / len(v), 3)} if v else {"n": 0, "median": None, "share15": None}
    out_cats = [{"key": k, "label": l, **summary(res.get(k, []))} for k, l in CATS]
    days = []
    for k in range(14):
        targets = {p + timedelta(days=k) for p in packs}
        v = [r for r, s in ratios if _day(s) in targets]
        days.append({"day": k + 1, **summary(v)})
    out_packs = []
    for (d, label), pd in zip(PACKS, packs):
        v = [r for r, s in ratios if _day(s) == pd]
        if v:
            out_packs.append({"date": d, "label": label, "after_draft": pd > FINAL_DRAFT, **summary(v)})

    # 節目の日の配信率
    sdays = collections.defaultdict(set)
    for s in streams:
        if (s.get("duration_sec") or 0) >= 600 and _day(s) >= T0:
            sdays[s["player_name"]].add(_day(s))
    psd = sorted(ps)
    prow = []
    for name, p in players.items():
        if name not in sdays:
            continue
        first = min(sdays[name])
        span = [first + timedelta(days=i) for i in range((today - first).days + 1)]
        own = [d for d in psd if p["team_tag"] in ps[d]["teams"]]
        other = [d for d in psd if p["team_tag"] not in ps[d]["teams"]]
        sets = {"normal": span, "pack1": packs, "pack2": [x + timedelta(days=1) for x in packs], "half1": half,
                "last": sorted(lastday), "own": own, "other": other}
        row = {"name": name, "team": p["team_tag"], "from": first.isoformat()}
        for k, _ in RATE_COLS:
            ds = [d for d in sets[k] if first <= d <= today]
            row[k] = [sum(d in sdays[name] for d in ds), len(ds)]
        prow.append(row)
    avg = {}
    for k, _ in RATE_COLS:
        v = [r[k][0] / r[k][1] for r in prow if r[k][1]]
        avg[k] = round(sum(v) / len(v), 3) if v else None
    out = {
        "updated": today.isoformat(), "from": T0.isoformat(), "to": t1.isoformat(), "n": len(ratios), "ps_open": PS_OPEN.isoformat(), "final_draft": FINAL_DRAFT.isoformat(),
        "cats": out_cats, "days": days, "packs": out_packs,
        "rate": {"cols": [{"key": k, "label": l} for k, l in RATE_COLS], "avg": avg, "players": prow},
    }
    with open(os.path.join(out_dir, "stream_timing.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    return len(ratios)


if __name__ == "__main__":
    import sys
    print(build(sys.argv[1] if len(sys.argv) > 1 else "."))
