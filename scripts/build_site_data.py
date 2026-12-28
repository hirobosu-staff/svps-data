"""公開サイト用に、ページが読む小さな集計済みファイルを作る（GitHub Pages のビルド時に実行）。

背景: 以前は全ページが data/history.csv（2026-11 時点で約8MB）を毎回読み込んでいて、
スマホ回線では表示まで数秒かかっていた。history.csv の大半は、更新が止まった
shadowverse-reference.com の期間集計を毎日記録し直した行で、画面ではもう使っていない。
選手詳細の配信分析も、全選手分の data/streams.json（約1.8MB）を読んでから1人分に絞っていた。

使い方: python build_site_data.py <出力先ディレクトリ>   （ワークフローでは _site/data を渡す）
標準ライブラリだけで動く（deploy-pages.yml では pip install をしないため）。

作るもの（いずれもリポジトリには入れず、公開用の出力先にだけ置く）:
    timeseries.json    … 選手ごとの Xフォロワー数・YouTube登録者数の日次推移（history.csv から2指標だけ）。
                         2026-12-17 から Twitch・Bilibili のフォロワー数（data/vision_channels.json）も入れる
    stream_stats.json  … 選手ごとの配信集計（直近30日・直近90日・2026年6月〜・全期間）。比較ページが使う
    streams/{channel_id}.json … 選手1人分の配信一覧。選手詳細の配信分析が使う。配信中に記録した同接
                                （data/live_sessions）がある YouTube の配信には live_avg・live_peak・live_cov を付ける（2026-12-12〜）
    streams/index.json … streams/ にあるチャンネルIDの一覧
    period_compare.json … 選手ごとの、期間別の配信量（WBリリース〜PS発表・発表〜ドラフト会議・ドラフト会議〜最終ドラフト・
                          最終ドラフト後と、選手ごとの「平常時・選考期間・プロ入り後」）。periods.html が使う（2026-11-30〜）
    video_ranking.json … レギュラーシーズン中の投稿動画（YouTube の uploads.json と Bilibili の bilibili_videos.json）。
                         配信ランキングページの動画の列と「投稿動画ランキング」が使う（2026-11-30〜）
    stream_ranking.json … 2026年6月以降の全配信（配信ランキングページ streams.html が月・チームごとに集計する）
    contribution.json  … 貢献度（scripts/build_contribution.py。contribution.html と選手詳細が使う）
    monthly.json       … 月間指標ランキング（monthly.html）の選手ごと・月ごとの値（scripts/build_monthly.py、2026-12-23〜）
    contribution_history.json … 貢献度の順位の推移（data/contribution_history.csv を選手ごとにまとめたもの。2026-12-23〜）
    timeline.json      … チームの年表（timeline.html）の出来事（scripts/build_timeline.py、2026-12-24〜）
    broadcast.json     … 配信で使うデータ（順位・シミュレーション・次の節・選手・クラス・記録。scripts/build_broadcast.py、2026-12-24〜）
    stream_timing.json … 配信のタイミングと再生数の調査（ranking-card.html の配信タイミングの画像。scripts/build_stream_timing.py、2026-12-28〜）
    review.json        … 個人比較（review.html）の項目ごとの値（scripts/build_review.py、2026-12-23〜）
    chart_events.json  … 比較ページのグラフに出す出来事（2026-12-23〜）。プレミアシリーズの試合（data/schedule.csv と
                         data/match_results.csv）、選手ごとの再生数の多い配信（上位 EVENT_STREAMS_PER_PLAYER 本）、
                         大会・イベント・ゲスト出演（data/vision_events.json）

2026-11-30 から、配信には YouTube に加えて Twitch（data/twitch_streams.json）と Bilibili（data/bilibili_videos.json の
ライブ配信の録画）の配信も入れる（scripts/other_streams.py）。Twitch の再生数は換算値（view_est=True）、
Bilibili の再生数は空（過去の配信の視聴者数が公開されていないため）。チャンネルIDは twitch_{ログイン名} /
bilibili_{ユーザーID} の形で、streams/{channel_id}.json もこの名前で書く。
"""
import csv
import hashlib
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
    # Twitch・Bilibili のフォロワー数（scrape_vision.py が Shadowverse Vision から毎日記録。2026-12-17〜）。
    # 選手詳細のグラフの「Twitchフォロワー数」「Bilibiliフォロワー数」。1人が同じ配信先に複数のチャンネルを持つときは合計する
    vis_path = os.path.join(DATA_DIR, "vision_channels.json")
    if os.path.exists(vis_path):
        with open(vis_path, encoding="utf-8") as f:
            vis = json.load(f)
        history_by_url = vis.get("followers", {})
        for c in vis.get("channels", []):
            if c.get("platform") not in ("twitch", "bilibili") or not c.get("player_name"):
                continue
            target = series[c["player_name"]][f"{c['platform']}_followers"]
            for d, n in history_by_url.get(c["channel_url"], {}).items():
                target[d] = target.get(d, 0) + n
    players = {name: {m: sorted(d.items()) for m, d in metrics.items() if d} for name, metrics in series.items()}
    write_json(os.path.join(out_dir, "timeseries.json"), {"updated": latest, "players": players})
    return sum(len(v) for m in players.values() for v in m.values())


def stream_stats(streams, now, days):
    from other_streams import union_seconds  # 同じ scripts/ にある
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
        # 同時配信の重なりは1回分（other_streams.union_seconds。2026-12-28〜）
        "total_sec": union_seconds(streams) if durations else 0,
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


def load_live_sessions():
    """配信中に記録した同接（data/live_sessions/YYYY-MM.json）を key（yt:動画ID など）ごとに読む。
    選手詳細の配信分析の「配信ごとの平均同接」に使う（2026-12-12〜）。同じ key が複数あれば記録率の高い方。"""
    out = {}
    # live_sessions_manual は live-poll の記録が無い日を手で記録した分（2026-12-09 の BO3リーグ。2026-12-24〜）
    paths = [os.path.join(DATA_DIR, d, n) for d in ("live_sessions", "live_sessions_manual")
             if os.path.isdir(os.path.join(DATA_DIR, d)) for n in sorted(os.listdir(os.path.join(DATA_DIR, d))) if n.endswith(".json")]
    for path in paths:
        try:
            with open(path, encoding="utf-8") as f:
                sessions = json.load(f).get("sessions", [])
        except (OSError, ValueError):
            continue
        for s in sessions:
            k = s.get("key")
            if not k or s.get("avg_viewers") is None:
                continue
            if k not in out or (s.get("coverage") or 0) > (out[k].get("coverage") or 0):
                out[k] = s
    return out


def build_streams(out_dir):
    path = os.path.join(DATA_DIR, "streams.json")
    if not os.path.exists(path):
        return 0, 0
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    by_channel = defaultdict(list)
    from other_streams import all_other_streams  # 同じ scripts/ にある（Twitch・Bilibili の配信）
    live = load_live_sessions()
    for s in data.get("streams", []) + all_other_streams():
        if s.get("status") != "ok" or not s.get("start_at"):
            continue
        # YouTube の配信は動画IDで同接の記録と突き合わせる（Twitch・Bilibili は開始時刻の照合が要るので未対応）
        ls = live.get(f"yt:{s['video_id']}") if (s.get("platform") or "youtube") == "youtube" and s.get("video_id") else None
        if ls:
            s = {**s, "live_avg": round(ls["avg_viewers"], 1), "live_peak": ls.get("peak_viewers"), "live_cov": ls.get("coverage")}
        by_channel[s["channel_id"]].append(s)

    now = datetime.now(timezone.utc)
    windows = {k: {} for k in STAT_WINDOWS}
    keep = ("video_id", "title", "start_at", "end_at", "duration_sec", "view_count",
            "platform", "url", "view_est", "avg_viewers", "max_viewers", "replay_views",
            "live_avg", "live_peak", "live_cov")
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


# 期間比較（periods.html）の区切り。日付は日本時間。出典は data/ps_entry.json の sources と periods.html に書いている。
WB_RELEASE = "2025-06-17"      # Shadowverse: Worlds Beyond のリリース
PS_ANNOUNCE = "2026-03-05"     # Premier Series 26-27 の発表・選手公募の開始
# scrape_streams.py の初回のさかのぼり（2026-10-29）は、ライブタブを最大240本・1年前（2025-10-29）まで読んだ。
# 240本に届いたチャンネルと、1年前より前まで出てきたチャンネルは、最古の配信より前が欠けている可能性がある。
# backfill_streams_api.py が済んだチャンネルはこの判定を使わず、WB リリースから揃っているとみなす。
YT_INITIAL_DATE, YT_LIST_CUTOFF, YT_TRUNCATED = "2026-10-29", "2025-10-29", 235
FIXED_PERIODS = [
    ("p1", "WBリリース〜PS発表", WB_RELEASE, "2026-03-04"),
    ("p2", "PS発表〜ドラフト会議", PS_ANNOUNCE, "2026-04-03"),
    ("p3", "ドラフト会議〜最終ドラフト", "2026-04-04", "2026-06-21"),
    ("p4", "最終ドラフト後", "2026-06-22", None),
]


def _jst_day(iso):
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(JST).strftime("%Y-%m-%d")


def _day_add(day, n):
    return (datetime.fromisoformat(day) + timedelta(days=n)).strftime("%Y-%m-%d")


def _days(a, b):
    return (datetime.fromisoformat(b) - datetime.fromisoformat(a)).days + 1


def build_period_compare(out_dir):
    """選手ごとに、期間別の配信本数・配信時間・1本あたり再生数（中央値）を書く。
    データが取れている期間（coverage）だけで数え、days にその日数を入れる（週あたりはページ側で計算する）。
    coverage は選手が使っている配信先ごとの取得範囲の重なり:
        YouTube … backfill_streams_api.py が済んだチャンネルは WB リリースから。済んでいなければ最古の配信から
        Twitch  … twitch_streams.json に取り込んだチャンネルは全期間（TwitchTracker の一覧は最初の配信から載っている）。
                  終わりは取り込んだ日の前日
        Bilibili… bilibili_videos.json の since（レギュラーシーズン開始日）から
    同時配信の選手で Twitch を取り込んでいない場合、Twitch 側は数えない（ページに注記）。"""
    path = os.path.join(DATA_DIR, "ps_entry.json")
    if not os.path.exists(path):
        return 0
    with open(path, encoding="utf-8") as f:
        entry = json.load(f)
    with open(os.path.join(DATA_DIR, "streams.json"), encoding="utf-8") as f:
        yt = json.load(f)
    from other_streams import twitch_streams, bilibili_streams
    tw, bb = twitch_streams(), bilibili_streams()
    tw_doc = {}
    if os.path.exists(os.path.join(DATA_DIR, "twitch_streams.json")):
        with open(os.path.join(DATA_DIR, "twitch_streams.json"), encoding="utf-8") as f:
            tw_doc = json.load(f).get("channels", {})
    bb_since = None
    if os.path.exists(os.path.join(DATA_DIR, "bilibili_videos.json")):
        with open(os.path.join(DATA_DIR, "bilibili_videos.json"), encoding="utf-8") as f:
            bdoc = json.load(f)
        bb_since, bb_until = bdoc.get("since"), bdoc.get("updated")
    yt_end = yt.get("updated") or datetime.now(JST).strftime("%Y-%m-%d")
    yt_streams = [s for s in yt.get("streams", []) if s.get("status") == "ok" and s.get("start_at")]
    with open(os.path.join(DATA_DIR, "players.csv"), encoding="utf-8-sig", newline="") as f:
        players = list(csv.DictReader(f))

    def metrics(items, a, b):
        if not a or not b or a > b:
            return None
        hit = [s for s in items if a <= _jst_day(s["start_at"]) <= b]
        views = [s["view_count"] for s in hit if s.get("view_count") is not None]
        views.sort()
        med = None
        if views:
            m = len(views) // 2
            med = views[m] if len(views) % 2 else (views[m - 1] + views[m]) / 2
        from other_streams import union_seconds  # 同時配信の重なりは1回分（2026-12-28〜）
        return {"days": _days(a, b), "count": len(hit), "sec": union_seconds(hit),
                "med": med, "est": any(s.get("view_est") for s in hit)}

    rows = []
    for p in players:
        name = p["player_name"]
        items, starts, ends, platforms = [], [], [], []
        m = re.search(r"/channel/([A-Za-z0-9_-]+)", p.get("youtube_url") or "")
        if m:
            cid = m.group(1)
            mine = [s for s in yt_streams if s["channel_id"] == cid]
            earliest = min((_jst_day(s["start_at"]) for s in mine), default=None)
            initial = sum(1 for s in mine if s["start_at"] < YT_INITIAL_DATE)
            if yt.get("channels", {}).get(cid, {}).get("api_backfill_from") or earliest is None:
                starts.append(WB_RELEASE)
            elif initial < YT_TRUNCATED and earliest >= YT_LIST_CUTOFF:
                # 初回のさかのぼりが上限に届かず、1年前の区切りより前の配信も出てこなかった＝
                # ライブタブにそれより前のアーカイブが無い（YouTube では配信していない、または消している）
                starts.append(WB_RELEASE)
            else:
                starts.append(earliest)
            ends.append(yt_end)
            items += mine
            platforms.append("youtube")
        m = re.search(r"twitch\.tv/([A-Za-z0-9_]+)", p.get("twitch_url") or "")
        if m and m.group(1).lower() in tw_doc:
            login = m.group(1).lower()
            starts.append(WB_RELEASE)
            ends.append(_day_add(tw_doc[login]["imported"], -1))
            items += [s for s in tw if s["channel_id"] == f"twitch_{login}"]
            platforms.append("twitch")
        m = re.search(r"space\.bilibili\.com/(\d+)", p.get("bilibili_url") or "")
        if m and bb_since:
            starts.append(bb_since)
            ends.append(bb_until)
            items += [s for s in bb if s["channel_id"] == f"bilibili_{m.group(1)}"]
            platforms.append("bilibili")
        cov_from = max(max(starts), WB_RELEASE) if starts else None
        cov_to = min(ends) if ends else None
        e = entry["players"].get(name, {})
        route = e.get("route")
        joined = entry["routes"].get(route, {}).get("date")
        periods = {}

        def clip(a, b):
            b = b or cov_to
            if not cov_from or not cov_to:
                return None, None
            return max(a, cov_from), min(b, cov_to)

        for pid, _, a, b in FIXED_PERIODS:
            ca, cb = clip(a, b)
            periods[pid] = metrics(items, ca, cb)
        periods["normal"] = periods["p1"]
        if joined:
            periods["sel"] = metrics(items, *clip(PS_ANNOUNCE, joined))
            periods["pro"] = metrics(items, *clip(_day_add(joined, 1), None))
        rows.append({"name": name, "team_tag": p["team_tag"], "team_name": p["team_name"],
                     "route": route, "detail": e.get("detail", ""), "joined": joined,
                     "platforms": platforms, "twitch_missing": bool(p.get("twitch_url")) and "twitch" not in platforms,
                     "coverage_from": cov_from, "coverage_to": cov_to, "periods": periods})
    write_json(os.path.join(out_dir, "period_compare.json"), {
        "fixed": [{"id": pid, "label": label, "from": a, "to": b} for pid, label, a, b in FIXED_PERIODS],
        "wb_release": WB_RELEASE, "announce": PS_ANNOUNCE, "data_to": yt_end,
        "routes": entry["routes"], "sources": entry["sources"], "players": rows,
    })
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


# 比較ページのグラフの出来事に入れる配信の本数（選手ごと。ページ側で、選んだ選手・表示中の期間の中から上位3本に絞る）
EVENT_STREAMS_PER_PLAYER = 10
EVENT_FROM = "2026-06-01"
# data/vision_events.json のうち、グラフに出す種類（毎週の番組や練習配信は数が多いので入れない）
EVENT_VISION_KINDS = ("大会", "イベント", "ゲスト出演")


def _read_csv(name):
    path = os.path.join(DATA_DIR, name)
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def build_contribution_history(out_dir):
    """data/contribution_history.csv（record_contribution.py が毎日記録）を、選手ごとの [日付, 合計, 順位] の並びにする。"""
    rows = _read_csv("contribution_history.csv")
    out = defaultdict(list)
    for r in rows:
        try:
            out[r["player_name"]].append([r["date"], float(r["total"]), int(r["rank"])])
        except (KeyError, ValueError):
            continue
    for v in out.values():
        v.sort()
    write_json(os.path.join(out_dir, "contribution_history.json"), {"players": out})
    return len(out)


def build_chart_events(out_dir):
    events = []
    # プレミアシリーズ: 試合のあった日ごとに1つ。チームの勝敗と、選手ごとのバトルの勝敗
    battles = defaultdict(lambda: defaultdict(lambda: [0, 0]))  # 日付 -> 選手 -> [勝, 敗]
    team_of = {}
    for r in _read_csv("match_results.csv"):
        d = r.get("round") or ""
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
            continue
        battles[d][r["player_name"]][0 if r["result"] == "WIN" else 1] += 1
        team_of[r["player_name"]] = r["team_tag"]
    by_day = defaultdict(list)
    for r in _read_csv("schedule.csv"):
        if r.get("score1", "") == "" or r.get("score2", "") == "":
            continue
        by_day[r["date"]].append(r)
    for d, rows in sorted(by_day.items()):
        r0 = rows[0]
        half = f" {r0['half']}" if r0.get("half") else ""
        events.append({
            "date": d, "type": "ps",
            "title": f"プレミアシリーズ 第{r0['section']}節{half}",
            "matches": [{"t1": r["team1"], "t2": r["team2"], "s1": int(r["score1"]), "s2": int(r["score2"])} for r in rows],
            "battles": {name: wl for name, wl in sorted(battles.get(d, {}).items())},
        })
    # 配信: 選手ごとに再生数の多い配信（Bilibili は過去の配信の再生数が無いので入らない）
    path = os.path.join(DATA_DIR, "streams.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        from other_streams import all_other_streams  # 同じ scripts/ にある（Twitch・Bilibili の配信）
        per = defaultdict(list)
        for st in data.get("streams", []) + all_other_streams():
            if st.get("status") != "ok" or not st.get("start_at") or not st.get("view_count"):
                continue
            day = datetime.fromisoformat(st["start_at"].replace("Z", "+00:00")).astimezone(JST).strftime("%Y-%m-%d")
            if day < EVENT_FROM:
                continue
            per[st["player_name"]].append((st["view_count"], day, st))
        for name, items in per.items():
            items.sort(key=lambda x: -x[0])
            for views, day, st in items[:EVENT_STREAMS_PER_PLAYER]:
                events.append({"date": day, "type": "stream", "player": name, "team": st.get("team_tag", ""),
                               "title": st.get("title", ""), "views": views, "est": bool(st.get("view_est")),
                               "platform": st.get("platform") or "youtube"})
    # 大会・イベント・ゲスト出演（出場した選手が分かるもの）
    path = os.path.join(DATA_DIR, "vision_events.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            vis = json.load(f)
        for e in vis.get("events", []):
            names = [p_["player_name"] for p_ in e.get("participants", []) if p_.get("player_name")]
            names += [n for n in e.get("listed_players") or [] if n not in names]  # 選手ページに出ている予定（2026-12-23〜）
            if e.get("kind") not in EVENT_VISION_KINDS or not names or (e.get("date") or "") < EVENT_FROM:
                continue
            events.append({"date": e["date"], "type": "event", "kind": e["kind"], "title": e.get("name", ""),
                           "players": names, "roles": {p_["player_name"]: p_.get("role", "") for p_ in e.get("participants", []) if p_.get("player_name")}})
    events.sort(key=lambda e: (e["date"], e["type"]))
    write_json(os.path.join(out_dir, "chart_events.json"), {"events": events})
    return len(events)


def build_initiatives(out_dir):
    """選手が自分で起こした企画（data/player_initiatives.json、手で調べて書く）を選手詳細ページ用に出す（2026-12-25〜）"""
    path = os.path.join(DATA_DIR, "player_initiatives.json")
    if not os.path.exists(path):
        return 0
    with open(path, encoding="utf-8") as f:
        src = json.load(f)
    write_json(os.path.join(out_dir, "initiatives.json"), src)
    return len(src.get("items", []))


def build_candidates(out_dir):
    """PS候補生のページ（site/candidates.html）の元データ candidates.json を作る（2026-12-27〜）。
    名簿は data/candidates.csv、毎日の数字は data/candidates_history.csv（scripts/scrape_candidates.py）、
    ランクマッチは data/svlabo_leaderboards.csv（svlabo_name か名前で突き合わせる）。"""
    path = os.path.join(DATA_DIR, "candidates.csv")
    if not os.path.exists(path):
        return 0
    with open(path, encoding="utf-8-sig", newline="") as f:
        cands = [r for r in csv.DictReader(f) if (r.get("player_name") or "").strip()]
    hist = defaultdict(lambda: defaultdict(dict))  # name -> metric -> date -> value
    hpath = os.path.join(DATA_DIR, "candidates_history.csv")
    if os.path.exists(hpath):
        with open(hpath, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                try:
                    hist[r["player_name"]][r["metric"]][r["date"]] = float(r["value"])
                except ValueError:
                    pass
    ladder = defaultdict(list)
    periods = []
    lpath = os.path.join(DATA_DIR, "svlabo_leaderboards.csv")
    if os.path.exists(lpath):
        with open(lpath, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                ladder[r["player_name"]].append(r)
                if r["period"] not in periods:
                    periods.append(r["period"])  # 新しい期間が先
    recent = periods[:4]
    updated = ""
    players = []
    for c in cands:
        name = c["player_name"].strip()
        h = hist.get(name, {})
        latest, delta = {}, {}
        for metric, by_date in h.items():
            ds = sorted(by_date)
            latest[metric] = by_date[ds[-1]]
            updated = max(updated, ds[-1])
            if metric in ("x_followers", "youtube_subscribers") and len(ds) > 1:
                last = datetime.strptime(ds[-1], "%Y-%m-%d")
                base = [d for d in ds if d <= (last - timedelta(days=30)).strftime("%Y-%m-%d")]
                d0 = base[-1] if base else ds[0]
                delta[metric] = {"value": by_date[ds[-1]] - by_date[d0], "from": d0}
        rows = ladder.get((c.get("svlabo_name") or "").strip() or name, [])
        best = max(rows, key=lambda r: int(r["rating"]), default=None)
        players.append({
            "id": hashlib.sha1(name.encode("utf-8")).hexdigest()[:12],
            "name": name, "group": c.get("group", ""), "gender": (c.get("gender") or "").strip(), "stage": c.get("stage", ""),
            "x_handle": (c.get("x_handle") or "").strip().lstrip("@"),
            "youtube_url": c.get("youtube_url", ""), "twitch_url": c.get("twitch_url", ""),
            "source_url": c.get("source_url", ""),
            "latest": latest, "delta30": delta,
            "ladder": {"recent": sum(1 for r in rows if r["period"] in recent), "all": len(rows),
                       "best": int(best["rating"]) if best else None,
                       "best_at": f"{best['period']} {best['class']} {best['rank']}位" if best else ""},
        })
    # 個人ページ（site/candidate.html）用: 数字の推移、YouTube の投稿すべて、ランクマッチの記録（2026-12-27〜）。
    # 投稿が多いので候補生ごとに data/candidates/<id>.json に分ける（id は名前の sha1 の先頭12文字。candidates.json にも入れる）
    videos = {}
    vpath = os.path.join(DATA_DIR, "candidates_videos.json")
    if os.path.exists(vpath):
        with open(vpath, encoding="utf-8") as f:
            videos = json.load(f).get("players", {})
    order = {p_: i for i, p_ in enumerate(periods)}
    # 手で入れる出来事（大会・番組・課題・選考）。PS候補生のチャットが作る data/candidate_events.csv。note はサイトに出さない
    events = defaultdict(list)
    epath = os.path.join(DATA_DIR, "candidate_events.csv")
    if os.path.exists(epath):
        with open(epath, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                if (r.get("player_name") or "").strip() and (r.get("date") or "").strip():
                    events[r["player_name"].strip()].append({k: (r.get(k) or "").strip() for k in ("date", "kind", "title", "result", "url")})
    # 大会の成績（2026-12-27 作り直し）。シャドラボ（svlabo.jp）の大会結果と本人の投稿から選手データのチャットが集めた
    # data/candidate_tournaments.csv（level が「公式」か「ゲーム内」）と、candidate_events.csv の kind が「大会」の行を合わせる。
    # 一覧の「公式大会の最高成績」は、誰でも出られる公式大会（OCS・RAGE・ECS・JWQ・BO3 Showdown など）の結果を、
    # 女性限定の Girls Battle Fes より上に並べる（同じ「優勝」でも大会の重さが違うため）。
    # 「ゲーム内大会の優勝」は Masters Cup・グランプリ・ロビー大会の優勝の回数（本人の投稿をシャドラボが集めたもの）。
    OPEN_RE = re.compile(r"OCS|RAGE|ECS|JWQ|BO3 Showdown|レート杯|Online Championship|Extra Championship|World Grand Prix|WGP", re.I)
    GBF_RE = re.compile(r"Girls Battle Fes|GBF")

    def short_title(t):
        m = re.search(r"Girls Battle Fes (\d{4}) Season (\d+)", t)
        return f"GBF {m.group(1)} S{m.group(2)}" if m else t

    def result_rank(r):
        r = r.strip()
        if r.startswith("優勝"):
            return 1
        if r.startswith("準優勝"):
            return 2
        m = re.match(r"(\d+)位", r)
        if m:
            return int(m.group(1))
        if r.startswith(("グランドファイナル進出", "ファイナリスト")):
            return 8
        if r.startswith("決勝進出"):
            return 4
        return 999  # 勝ち負けの数だけの出場
    tours = defaultdict(list)
    tpath = os.path.join(DATA_DIR, "candidate_tournaments.csv")
    if os.path.exists(tpath):
        with open(tpath, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                if (r.get("player_name") or "").strip():
                    tours[r["player_name"].strip()].append({"date": r["date"].strip(), "level": r["level"].strip(),
                                                           "title": r["tournament"].strip(), "result": r["result"].strip(),
                                                           "url": (r.get("url") or "").strip()})
    for name, es in events.items():
        for e in es:
            if e["kind"] == "大会" and (OPEN_RE.search(e["title"]) or GBF_RE.search(e["title"])):
                tours[name].append({"date": e["date"], "level": "公式", "title": short_title(e["title"]), "result": e["result"], "url": e["url"]})
    for c, pl in zip(cands, players):
        ts = tours.get(pl["name"], [])
        off = [t for t in ts if t["level"] == "公式"]
        # 並べ替えの値: 誰でも出られる大会の順位を先に、女性限定の大会はその後ろ
        key = lambda t: (1000 if GBF_RE.search(t["title"]) else 0) + result_rank(t["result"])
        best = min(off, key=lambda t: (key(t), t["date"]), default=None)
        wins = [t for t in ts if t["level"] == "ゲーム内" and t["result"].startswith("優勝")]
        best_text = (best["title"] + " " + re.sub(r"^(\d+)-(\d+)$", r"\1勝\2敗", best["result"])) if best else ""
        pl["tournament"] = {"best": best_text,
                            "best_key": key(best) if best else None, "official_count": len(off), "ingame_wins": len(wins)}
    write_json(os.path.join(out_dir, "candidates.json"), {"updated": updated, "recent_periods": recent, "players": players})
    for c, pl in zip(cands, players):
        name = pl["name"]
        h = hist.get(name, {})
        rows = ladder.get((c.get("svlabo_name") or "").strip() or name, [])
        v = videos.get(name) or {}
        items = v.get("items", []) if isinstance(v, dict) else v
        lives = [x for x in items if x.get("live")]
        write_json(os.path.join(out_dir, "candidates", pl["id"] + ".json"), {
            "updated": updated,
            "series": {m: [[d, h[m][d]] for d in sorted(h[m])] for m in ("x_followers", "youtube_subscribers") if m in h},
            "videos": items,
            "videos_full": bool(isinstance(v, dict) and v.get("full")),
            "totals": {"live_count": len(lives), "live_hours": round(sum(x.get("sec", 0) for x in lives) / 3600, 1),
                       "video_count": len(items) - len(lives),
                       "first": min((x["at"] for x in items if x.get("at")), default="")},
            "ladder": [{"period": r["period"], "class": r["class"], "rank": int(r["rank"]), "rating": int(r["rating"])}
                       for r in sorted(rows, key=lambda r: (order.get(r["period"], 99), int(r["rank"])))],
            "events": sorted([e for e in events.get(name, []) if not (e["kind"] == "大会" and (OPEN_RE.search(e["title"]) or GBF_RE.search(e["title"])))]
                             + [{"date": t["date"], "kind": "公式大会" if t["level"] == "公式" else "ゲーム内大会", "title": t["title"],
                                 "result": re.sub(r"^(\d+)-(\d+)$", r"\1勝\2敗", t["result"]), "url": t["url"]} for t in tours.get(name, [])],
                             key=lambda e: e["date"], reverse=True),
        })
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
    build_period_compare(out_dir)
    from build_contribution import write as write_contribution  # 同じ scripts/ にある
    contrib_players = write_contribution(out_dir)
    n_events = build_chart_events(out_dir)
    build_initiatives(out_dir)
    build_candidates(out_dir)
    build_contribution_history(out_dir)
    from build_review import build as build_review  # 同じ scripts/ にある（個人比較 review.html の元データ）
    build_review(out_dir)
    from build_monthly import build as build_monthly  # 同じ scripts/ にある（月間指標ランキング monthly.html の元データ）
    build_monthly(out_dir)
    from build_broadcast import build as build_broadcast  # 同じ scripts/ にある（配信で使うデータ broadcast.json。chart_events.json と monthly.json の後に作る）
    build_broadcast(out_dir)
    from build_stream_timing import build as build_stream_timing  # 同じ scripts/ にある（配信のタイミングの調査 stream_timing.json。2026-12-28〜）
    build_stream_timing(out_dir)
    from build_timeline import build as build_timeline  # 同じ scripts/ にある（チームの年表 timeline.html の元データ timeline.json）
    build_timeline(out_dir)
    print(f"[build_site_data] timeseries.json: {points} points / streams: {channels} channels, {streams} streams / contribution.json: {contrib_players} players / chart_events.json: {n_events} events -> {out_dir}")


if __name__ == "__main__":
    main()
