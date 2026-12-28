"""月間ランキング（site/monthly.html）の元データ monthly.json を作る（2026-12-23〜）。

公開時（GitHub Pages のビルド）に scripts/build_site_data.py から呼ばれる。標準ライブラリだけで動く。
月は日本時間。選手ごと・月ごとに次の値を出し、ページ側で月と指標を選んで順位を付ける。

    PS成績     … data/match_results.csv の個人戦（試合日 round の月）。勝ち・負け（獲得ポイントは勝ち数と同じなので出さない）
    配信       … data/streams.json と Twitch・Bilibili（other_streams.py）の、その月に始まった10分以上の配信。
                 配信時間・本数・配信した日数・再生数の合計（今の再生数。Twitch は換算値）
    同接       … data/live_sessions（poll_live.py が配信中に記録した同接。2026-11 下旬〜）の、記録率5割以上の配信。
                 平均同接（配信時間で重み付けした平均）と最大同接。記録の無い月は出さない
    フォロワー … data/history.csv の Xフォロワー数・YouTube登録者数の、その月の最初と最後の記録の差（記録が7日未満の月は出さない）
"""
import csv
import json
import os
from collections import defaultdict
from datetime import datetime, timedelta, timezone

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(REPO_ROOT, "data")
JST = timezone(timedelta(hours=9))
FROM_MONTH = "2026-06"
MIN_STREAM_SEC = 600

METRICS = [
    {"key": "ps_wins", "group": "PS成績", "label": "個人戦の勝ち数", "unit": "勝"},
    {"key": "ps_rate", "group": "PS成績", "label": "個人戦の勝率（2戦以上）", "unit": "%"},
    {"key": "hours", "group": "配信", "label": "配信時間", "unit": "時間"},
    {"key": "streams", "group": "配信", "label": "配信本数", "unit": "本"},
    {"key": "days", "group": "配信", "label": "配信した日数", "unit": "日"},
    {"key": "views", "group": "視聴", "label": "配信の再生数の合計", "unit": "回"},
    {"key": "views_per_stream", "group": "視聴", "label": "配信1本あたりの再生数", "unit": "回"},
    {"key": "live_avg", "group": "視聴", "label": "平均同接", "unit": "人"},
    {"key": "live_peak", "group": "視聴", "label": "最大同接", "unit": "人"},
    {"key": "x_inc", "group": "フォロワー", "label": "Xフォロワーの増加", "unit": "人"},
    {"key": "yt_inc", "group": "フォロワー", "label": "YouTube登録者の増加", "unit": "人"},
]


def _month(iso):
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(JST).strftime("%Y-%m")


def _read_csv(name):
    path = os.path.join(DATA_DIR, name)
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def build(out_dir):
    players = {r["player_name"]: r["team_tag"] for r in _read_csv("players.csv")}
    data = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))  # 選手 -> 月 -> 値

    # PS成績
    for r in _read_csv("match_results.csv"):
        d = r.get("round") or ""
        if len(d) < 7 or r["player_name"] not in players:
            continue
        m = data[r["player_name"]][d[:7]]
        m["ps_wins" if r["result"] == "WIN" else "ps_losses"] += 1
        try:
            m["ps_points"] += float(r.get("point") or 0)
        except ValueError:
            pass

    # 配信
    path = os.path.join(DATA_DIR, "streams.json")
    streams = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            streams = json.load(f).get("streams", [])
    try:
        from other_streams import all_other_streams  # 同じ scripts/ にある
        streams += all_other_streams()
    except Exception:  # Twitch・Bilibili が読めなくても YouTube だけで出す
        pass
    days = defaultdict(set)
    spans = defaultdict(list)  # 配信時間は同時配信の重なりを1回分にする（other_streams.union_seconds。2026-12-28〜）
    for s in streams:
        if s.get("status") != "ok" or not s.get("start_at") or s.get("player_name") not in players:
            continue
        if (s.get("duration_sec") or 0) < MIN_STREAM_SEC:
            continue
        mo = _month(s["start_at"])
        if mo < FROM_MONTH:
            continue
        m = data[s["player_name"]][mo]
        spans[(s["player_name"], mo)].append(s)
        m["streams"] += 1
        m["views"] += s.get("view_count") or 0
        days[(s["player_name"], mo)].add(datetime.fromisoformat(s["start_at"].replace("Z", "+00:00")).astimezone(JST).date())
    for (name, mo), ds in days.items():
        data[name][mo]["days"] = len(ds)
    from other_streams import union_seconds
    for (name, mo), items in spans.items():
        data[name][mo]["hours"] = union_seconds(items) / 3600

    # 同接（配信中の記録）
    sessions = {}
    # live_sessions_manual は live-poll の記録が無い日を手で記録した分（2026-12-09 の BO3リーグ。2026-12-24〜）
    for folder in (os.path.join(DATA_DIR, "live_sessions"), os.path.join(DATA_DIR, "live_sessions_manual")):
        if not os.path.isdir(folder):
            continue
        for fn in sorted(os.listdir(folder)):
            if not fn.endswith(".json"):
                continue
            try:
                with open(os.path.join(folder, fn), encoding="utf-8") as f:
                    for s in json.load(f).get("sessions", []):
                        k = s.get("key")
                        if k and s.get("avg_viewers") is not None and (k not in sessions or (s.get("coverage") or 0) > (sessions[k].get("coverage") or 0)):
                            sessions[k] = s
            except (OSError, ValueError):
                continue
    wsum = defaultdict(float)
    for s in sessions.values():
        if (s.get("coverage") or 0) < 0.5 or s.get("player_name") not in players or not s.get("started_at"):
            continue
        dur = s.get("duration_sec") or ((s["samples"][-1][0] - s["samples"][0][0]) if s.get("samples") else 0) or 1
        key = (s["player_name"], _month(s["started_at"]))
        m = data[key[0]][key[1]]
        m["_live_w"] += s["avg_viewers"] * dur
        wsum[key] += dur
        m["live_peak"] = max(m.get("live_peak", 0), s.get("peak_viewers") or 0)
    for (name, mo), w in wsum.items():
        m = data[name][mo]
        m["live_avg"] = round(m.pop("_live_w") / w, 1)

    # フォロワー
    series = defaultdict(lambda: defaultdict(list))
    path = os.path.join(DATA_DIR, "history.csv")
    if os.path.exists(path):
        with open(path, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                if r["period"] != "current" or r["metric"] not in ("followers", "youtube_subscribers") or r["player_name"] not in players:
                    continue
                try:
                    series[(r["player_name"], r["metric"])][r["date"][:7]].append((r["date"], float(r["value"])))
                except ValueError:
                    pass
    for (name, metric), months in series.items():
        for mo, vals in months.items():
            if len(vals) < 7:
                continue
            vals.sort()
            data[name][mo]["x_inc" if metric == "followers" else "yt_inc"] = vals[-1][1] - vals[0][1]

    # 仕上げ（勝率・1本あたり・丸め）
    out_players = {}
    months = set()
    for name, by_month in data.items():
        rows = {}
        for mo, m in by_month.items():
            if mo < FROM_MONTH:
                continue
            g = m.get("ps_wins", 0) + m.get("ps_losses", 0)
            row = {k: v for k, v in m.items() if not k.startswith("_")}
            if g:
                row["ps_wins"] = int(m.get("ps_wins", 0))
                row["ps_losses"] = int(m.get("ps_losses", 0))
                if g >= 2:
                    row["ps_rate"] = round(m.get("ps_wins", 0) / g * 100, 1)
            if m.get("streams"):
                row["hours"] = round(m["hours"], 1)
                row["streams"] = int(m["streams"])
                row["views"] = int(m["views"])
                row["views_per_stream"] = round(m["views"] / m["streams"])
            for k in ("x_inc", "yt_inc", "live_peak", "days"):
                if k in row:
                    row[k] = int(row[k])
            if row:
                rows[mo] = row
                months.add(mo)
        if rows:
            out_players[name] = {"team": players.get(name, ""), "months": rows}
    out = {"metrics": METRICS, "months": sorted(months), "players": out_players}
    with open(os.path.join(out_dir, "monthly.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    return len(months)


if __name__ == "__main__":
    import sys
    print(build(sys.argv[1]))
