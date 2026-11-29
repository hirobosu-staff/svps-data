"""公開サイト用に、ページが読む小さな集計済みファイルを作る（GitHub Pages のビルド時に実行）。

背景: 以前は全ページが data/history.csv（2026-11 時点で約8MB）を毎回読み込んでいて、
スマホ回線では表示まで数秒かかっていた。history.csv の大半は、更新が止まった
shadowverse-reference.com の期間集計を毎日記録し直した行で、画面ではもう使っていない。
選手詳細の配信分析も、全選手分の data/streams.json（約1.8MB）を読んでから1人分に絞っていた。

使い方: python build_site_data.py <出力先ディレクトリ>   （ワークフローでは _site/data を渡す）
標準ライブラリだけで動く（deploy-pages.yml では pip install をしないため）。

作るもの（いずれもリポジトリには入れず、公開用の出力先にだけ置く）:
    timeseries.json    … 選手ごとの Xフォロワー数・YouTube登録者数の日次推移（history.csv から2指標だけ）
    stream_stats.json  … 選手ごとの配信集計（直近30日・直近90日・2026年6月〜・全期間）。比較ページが使う
    streams/{channel_id}.json … 選手1人分の配信一覧。選手詳細の配信分析が使う
    streams/index.json … streams/ にあるチャンネルIDの一覧
    video_ranking.json … レギュラーシーズン中の投稿動画（YouTube の uploads.json と Bilibili の bilibili_videos.json）。
                         配信ランキングページの動画の列と「投稿動画ランキング」が使う（2026-11-30〜）
    stream_ranking.json … 2026年6月以降の全配信（配信ランキングページ streams.html が月・チームごとに集計する）
    contribution.json  … 貢献度（scripts/build_contribution.py。contribution.html と選手詳細が使う）

2026-11-30 から、配信には YouTube に加えて Twitch（data/twitch_streams.json）と Bilibili（data/bilibili_videos.json の
ライブ配信の録画）の配信も入れる（scripts/other_streams.py）。Twitch の再生数は換算値（view_est=True）、
Bilibili の再生数は空（過去の配信の視聴者数が公開されていないため）。チャンネルIDは twitch_{ログイン名} /
bilibili_{ユーザーID} の形で、streams/{channel_id}.json もこの名前で書く。
"""
import csv
import json
import os
import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(REPO_ROOT, "data")
JST = timezone(timedelta(hours=9))
TIMESERIES_METRICS = ("followers", "youtube_subscribers")
# 値が数字なら「直近その日数」、日付文字列なら「その日（日本時間）以降」、None なら全期間。
# since202606 は選手詳細の配信分析の初期表示（2026年6月〜）と同じ期間（2026-11-18 追加）。
STAT_WINDOWS = {"30": 30, "90": 90, "since202606": "2026-06-01", "all": None}
# 配信ランキング（streams.html）: 日本時間の月ごとに、再生数の多い順に RANKING_TOP_N 本（チームごと・チームランキングもページ側で集計）。
# RANKING_FROM_MONTH より前の月は入れない。初回取得でさかのぼれる本数に上限があり
# （scrape_streams.py の MAX_PAGES_BACKFILL）、配信の多い選手は2026年1月ごろより前が欠けているため。
RANKING_FROM_MONTH = "2026-06"
RANKING_TOP_N = 50


def write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))


def build_timeseries(out_dir):
    series = defaultdict(lambda: defaultdict(dict))
    latest = ""
    with open(os.path.join(DATA_DIR, "history.csv"), encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["metric"] not in TIMESERIES_METRICS or r["period"] != "current" or r["value"] == "":
                continue
            try:
                v = float(r["value"])
            except ValueError:
                continue
            series[r["player_name"]][r["metric"]][r["date"]] = int(v) if v.is_integer() else v
            latest = max(latest, r["date"])
    players = {name: {m: sorted(d.items()) for m, d in metrics.items()} for name, metrics in series.items()}
    write_json(os.path.join(out_dir, "timeseries.json"), {"updated": latest, "players": players})
    return sum(len(v) for m in players.values() for v in m.values())


def stream_stats(streams, now, days):
    if isinstance(days, str):
        since = datetime.fromisoformat(days + "T00:00:00+09:00")
        streams = [s for s in streams if datetime.fromisoformat(s["start_at"].replace("Z", "+00:00")) >= since]
    elif days is not None:
        since = now - timedelta(days=days)
        streams = [s for s in streams if datetime.fromisoformat(s["start_at"].replace("Z", "+00:00")) >= since]
    if not streams:
        return None
    durations = [s["duration_sec"] for s in streams if s.get("duration_sec") is not None]
    with_views = [s for s in streams if s.get("view_count") is not None]
    views = [s["view_count"] for s in with_views]
    timed = [s for s in with_views if s.get("duration_sec")]
    hours = sum(s["duration_sec"] for s in timed) / 3600
    jst_days = {datetime.fromisoformat(s["start_at"].replace("Z", "+00:00")).astimezone(JST).date() for s in streams}
    platforms = sorted({s.get("platform") or "youtube" for s in streams})
    return {
        "platforms": platforms,
        "views_est": any(s.get("view_est") for s in with_views),
        "count": len(streams),
        "days": len(jst_days),
        "total_sec": sum(durations),
        "avg_views": round(sum(views) / len(views)) if views else None,
        # 時間あたり再生数 = 再生数の合計 ÷ 配信時間の合計（長時間配信の多い人と短い人を公平に比べるため）
        "views_per_hour": round(sum(s["view_count"] for s in timed) / hours) if hours > 0 else None,
    }


def build_stream_ranking(streams, out_dir, updated):
    """配信ランキング用に、RANKING_FROM_MONTH 以降の配信を全部（メンバー限定など再生数が無いものも含めて）書き出す。
    月ごとの上位・チームごとの上位・チームランキングはページ側（streams.html）で集計する
    （2026-11-18 から。それまでは月ごとの上位50本だけを書いていた）。"""
    keep = ("video_id", "title", "player_name", "team_tag", "start_at", "duration_sec", "view_count", "views_at",
            "platform", "url", "view_est", "avg_viewers", "max_viewers")
    rows = []
    for s in streams:
        month = datetime.fromisoformat(s["start_at"].replace("Z", "+00:00")).astimezone(JST).strftime("%Y-%m")
        if month >= RANKING_FROM_MONTH:
            rows.append({k: s.get(k) for k in keep if s.get(k) is not None or k in ("video_id", "view_count")})
    rows.sort(key=lambda s: s["start_at"], reverse=True)
    write_json(os.path.join(out_dir, "stream_ranking.json"), {
        "updated": updated, "top_n": RANKING_TOP_N, "from_month": RANKING_FROM_MONTH, "streams": rows,
    })


def build_streams(out_dir):
    path = os.path.join(DATA_DIR, "streams.json")
    if not os.path.exists(path):
        return 0, 0
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    by_channel = defaultdict(list)
    from other_streams import all_other_streams  # 同じ scripts/ にある（Twitch・Bilibili の配信）
    for s in data.get("streams", []) + all_other_streams():
        if s.get("status") != "ok" or not s.get("start_at"):
            continue
        by_channel[s["channel_id"]].append(s)

    now = datetime.now(timezone.utc)
    windows = {k: {} for k in STAT_WINDOWS}
    keep = ("video_id", "title", "start_at", "end_at", "duration_sec", "view_count",
            "platform", "url", "view_est", "avg_viewers", "max_viewers", "replay_views")
    by_player = defaultdict(list)
    written = []
    for cid, items in by_channel.items():
        items.sort(key=lambda s: s["start_at"], reverse=True)
        name = items[0]["player_name"]
        if not re.fullmatch(r"[A-Za-z0-9_-]+", cid):
            continue  # ファイル名に使えないIDは飛ばす（YouTubeのチャンネルIDなら必ず通る）
        write_json(os.path.join(out_dir, "streams", f"{cid}.json"), {
            "player_name": name,
            "streams": [{k: s.get(k) for k in keep if s.get(k) is not None or k in ("video_id", "view_count")} for s in items],
        })
        by_player[name].extend(items)
        written.append(cid)
    # 配信データのあるチャンネルの一覧（選手詳細が、無いチャンネルのファイルを読みに行かないため）
    write_json(os.path.join(out_dir, "streams", "index.json"), {"channels": sorted(written)})
    # 比較の表の集計は選手ごと（YouTube と Twitch・Bilibili の両方で配信している選手は合算する）
    for name, items in by_player.items():
        items.sort(key=lambda s: s["start_at"], reverse=True)
        for key, days in STAT_WINDOWS.items():
            st = stream_stats(items, now, days)
            if st:
                windows[key][name] = st
        # 取得できている最古の配信（「全期間」がいつからなのかを画面に出すため）
        windows["all"].setdefault(name, {})["since"] = items[-1]["start_at"][:10]
    build_stream_ranking([s for items in by_channel.values() for s in items], out_dir, data.get("updated"))
    write_json(os.path.join(out_dir, "stream_stats.json"), {
        "as_of": now.astimezone(JST).strftime("%Y-%m-%d"),
        "updated": data.get("updated"),
        "windows": windows,
    })
    return len(by_channel), sum(len(v) for v in by_channel.values())


def build_video_ranking(out_dir):
    """配信ランキング（streams.html）の動画の指標用に、投稿動画を1本1行で書く。
    YouTube は uploads.json（ライブ配信・プレミア公開以外。is_short でショートを分ける）、
    Bilibili は bilibili_videos.json の kind="video"（本人が共同クレジットに入っている動画を含み、ライブ配信の録画は除く）。
    貢献度の「投稿動画」「ショート」と同じ範囲。"""
    rows, since, updated = [], None, None
    path = os.path.join(DATA_DIR, "uploads.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            up = json.load(f)
        since, updated = up.get("since"), up.get("updated")
        for v in up.get("videos", []):
            rows.append({"platform": "youtube", "video_id": v["video_id"], "title": v.get("title", ""),
                         "player_name": v["player_name"], "team_tag": v.get("team_tag"),
                         "published_at": v["published_at"], "duration_sec": v.get("duration_sec"),
                         "is_short": bool(v.get("is_short")), "view_count": v.get("view_count"), "views_at": v.get("views_at")})
    path = os.path.join(DATA_DIR, "bilibili_videos.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            bb = json.load(f)
        for v in bb.get("videos", []):
            if v.get("kind") != "video":
                continue
            rows.append({"platform": "bilibili", "video_id": None, "url": f"https://www.bilibili.com/video/{v['bvid']}/",
                         "title": v.get("title", ""), "player_name": v["player_name"], "team_tag": v.get("team_tag"),
                         "published_at": v["published_at"], "duration_sec": v.get("duration_sec"),
                         "is_short": False, "view_count": v.get("view_count"), "views_at": v.get("views_at"),
                         "role": v.get("role")})
    rows.sort(key=lambda v: v["published_at"], reverse=True)
    write_json(os.path.join(out_dir, "video_ranking.json"), {"since": since, "updated": updated, "videos": rows})
    return len(rows)


def build_twitch_summary(out_dir):
    """data/twitch_summary.json（TwitchTracker 公開APIの直近30日の集計）の、選手ごとの最新の日の値だけを書く。
    選手詳細の配信分析で、Twitch の配信を取り込んでいない同時配信の選手にも Twitch の規模を出すため。"""
    path = os.path.join(DATA_DIR, "twitch_summary.json")
    if not os.path.exists(path):
        return 0
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    players = {}
    for login, ch in doc.get("channels", {}).items():
        days = ch.get("days") or {}
        if days:
            date = max(days)
            players[ch["player_name"]] = {"login": login, "date": date, **days[date]}
    write_json(os.path.join(out_dir, "twitch_summary.json"), {"players": players})
    return len(players)


def main():
    if len(sys.argv) != 2:
        print("usage: python build_site_data.py <output dir>", file=sys.stderr)
        sys.exit(2)
    out_dir = sys.argv[1]
    points = build_timeseries(out_dir)
    channels, streams = build_streams(out_dir)
    build_twitch_summary(out_dir)
    build_video_ranking(out_dir)
    from build_contribution import write as write_contribution  # 同じ scripts/ にある
    contrib_players = write_contribution(out_dir)
    print(f"[build_site_data] timeseries.json: {points} points / streams: {channels} channels, {streams} streams / contribution.json: {contrib_players} players -> {out_dir}")


if __name__ == "__main__":
    main()
