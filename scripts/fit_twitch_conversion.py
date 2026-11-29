"""Twitch の配信を YouTube の配信と同じ尺度で比べるための換算式を求め、data/twitch_conversion.json に書く
（手動で実行する。2026-11-30〜）。

Twitch には配信ごとの再生数が無い。そこで、YouTube だけで配信している選手について
「配信1本あたりの再生数」と「平均同接」「1本あたりの配信時間」の関係を求め、Twitch の配信の
平均同接と配信時間を当てはめて、再生数に換算する。

    log10(1本あたり再生数) = a + b × log10(平均同接) + c × log10(1本あたりの配信時間〔時間〕)

使うデータ（どちらもリポジトリにある。期間を揃えるため 2026-07-11〜2026-10-15 の分だけ使う）:
    平均同接 … history.csv の shadowverse-reference.com の視聴時間（watch_time, regular_season）
               ÷ 同期間の配信時間の合計。shadowverse-reference.com は2026年10月中旬で更新が止まっており、
               regular_season の値は 2026-07-11〜10月15日ごろの集計。
               Chappy の値（29,989時間）は TwitchTracker の配信ごとの平均同接×配信時間の合計
               （同期間 30,054時間）と0.2%の差で一致しており、同じ「同接×時間」の数字と確認できる。
    再生数・配信時間 … streams.json の同期間（日本時間の開始日）の配信
    Twitch でも配信している選手は、視聴時間に Twitch の分が入っているため使わない。

使い方: python fit_twitch_conversion.py
"""
import csv
import json
import math
import os
import re
import sys
from datetime import datetime, timedelta, timezone

from common import DATA_DIR, load_players, today_str

OUT = os.path.join(DATA_DIR, "twitch_conversion.json")
JST = timezone(timedelta(hours=9))
FROM, TO = "2026-07-11", "2026-10-15"
MIN_STREAMS = 3


def jst_date(iso):
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(JST).strftime("%Y-%m-%d")


def ols(X, Y):
    k = len(X[0])
    M = [[sum(x[i] * x[j] for x in X) for j in range(k)] + [sum(x[i] * y for x, y in zip(X, Y))] for i in range(k)]
    for i in range(k):
        p = max(range(i, k), key=lambda r: abs(M[r][i]))
        M[i], M[p] = M[p], M[i]
        for r in range(k):
            if r != i:
                f = M[r][i] / M[i][i]
                M[r] = [a - f * b for a, b in zip(M[r], M[i])]
    return [M[i][k] / M[i][i] for i in range(k)]


def main():
    watch = {}
    with open(os.path.join(DATA_DIR, "history.csv"), encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["metric"] == "watch_time" and r["period"] == "regular_season" and r["value"]:
                if r["player_name"] not in watch or watch[r["player_name"]][0] < r["date"]:
                    watch[r["player_name"]] = (r["date"], float(r["value"]))
    with open(os.path.join(DATA_DIR, "streams.json"), encoding="utf-8") as f:
        streams = json.load(f)["streams"]
    rows = []
    for p in load_players():
        m = re.search(r"/channel/([A-Za-z0-9_-]+)", p.get("youtube_url") or "")
        if not m or p.get("twitch_url"):
            continue
        ss = [s for s in streams if s["channel_id"] == m.group(1) and s.get("status") == "ok" and s.get("start_at")
              and s.get("view_count") is not None and s.get("duration_sec") and FROM <= jst_date(s["start_at"]) <= TO]
        wh = watch.get(p["player_name"], (None, 0))[1]
        if len(ss) < MIN_STREAMS or wh <= 0:
            continue
        hours = sum(s["duration_sec"] for s in ss) / 3600
        rows.append({"player_name": p["player_name"], "streams": len(ss), "hours": round(hours, 1),
                     "watch_hours": wh, "avg_viewers": round(wh / hours, 1),
                     "views_per_stream": round(sum(s["view_count"] for s in ss) / len(ss))})
    X = [(1.0, math.log10(r["avg_viewers"]), math.log10(r["hours"] / r["streams"])) for r in rows]
    Y = [math.log10(r["views_per_stream"]) for r in rows]
    a, b, c = ols(X, Y)
    pred = [a + b * x[1] + c * x[2] for x in X]
    my = sum(Y) / len(Y)
    r2 = 1 - sum((y - q) ** 2 for y, q in zip(Y, pred)) / sum((y - my) ** 2 for y in Y)
    rmse = math.sqrt(sum((y - q) ** 2 for y, q in zip(Y, pred)) / len(Y))
    for r, q in zip(rows, pred):
        r["predicted"] = round(10 ** q)
    out = {
        "updated": today_str(), "period": [FROM, TO],
        "formula": "log10(1本あたり再生数) = a + b × log10(平均同接) + c × log10(1本あたりの配信時間〔時間〕)",
        "a": round(a, 4), "b": round(b, 4), "c": round(c, 4),
        "n": len(rows), "r2": round(r2, 3), "rmse_log10": round(rmse, 3),
        "players": rows,
    }
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"[twitch-conversion] n={len(rows)} a={a:.4f} b={b:.4f} c={c:.4f} R2={r2:.3f} -> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
