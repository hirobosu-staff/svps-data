"""個人比較（site/review.html）の元データ review.json を作る（2026-12-23〜）。

公開時（GitHub Pages のビルド）に scripts/build_site_data.py から呼ばれる。標準ライブラリだけで動く。
選手ごとに、競技・ランクマッチ・配信・動画・フォロワーとその伸び・配信のやり方・チーム活動・越境活動・企業活動の
各項目の値を出し、ページ側で全選手の中での順位と、秀でている項目・劣っている項目を出す。

使うデータ:
    contribution.json（build_contribution.py の結果） … 個人戦の勝敗、ランクマッチ100位以内の回数、ライブ配信の再生数、
                                                       投稿動画・ショートの再生数、チーム活動・チーム横断の件数、貢献度
    data/vision_channels.json（Shadowverse Vision の集計） … 直近30日と記録開始（2026-06-21）以降の配信時間・回数・日数・再生数、
                                                          投稿動画の本数と再生数。選手のチャンネルを合算する
    data/vision_events.json（Shadowverse Vision の出演カレンダー） … 大会・番組・ゲスト出演・イベントなどへの出演
    data/history.csv … Xフォロワー数・YouTube登録者数と、その伸び（直近30日・2026-07-26 から）
    data/svlabo_leaderboards.csv … ランクマッチのクラス別100位以内の、記録のある全期間（第3弾「絶傑の継承者」から）の回数と最高レート
                                   （2026-12-23〜。Shadowverse Vision の選手ページの「Beyond入り回数」「最高レート」と同じ元データ）
    data/vision_players.json（Shadowverse Vision の選手ページ） … 主な実績（評価には使わず、ページに並べるだけ）
    data/streams.json ほか（other_streams.py） … PS開幕（2026-07-11）以降の配信の長さ・開始時刻・頻度

越境活動 = 他チームの選手との配信（チーム横断）、アマチュアチーム・PS志望選手との対抗戦（team_activity.py の amateur_match）と、
          シャドバのチーム外の番組・大会への出演と公開スクリム（Vision の「番組」「大会」「ゲスト出演」「公開スクリム」）。
出演は、Vision の participants（出演者）に加え、選手ページに出ている予定（listed_players。公開スクリムなどチーム単位の予定は
チームの選手全員）も数える（2026-12-23〜）。
企業活動 = 企業・店舗・自治体と組んだイベントとパブリックビューイング（Vision の「イベント」「パブリックビューイング」）。
"""
import csv
import json
import os
import statistics
from collections import defaultdict
from datetime import datetime, timedelta, timezone

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(REPO_ROOT, "data")
JST = timezone(timedelta(hours=9))
SEASON_FROM = "2026-07-11"   # PS開幕
FOLLOW_FROM = "2026-07-26"   # history.csv のフォロワー数の記録開始
CROSS_KINDS = ("番組", "大会", "ゲスト出演", "公開スクリム")
CORP_KINDS = ("イベント", "パブリックビューイング")

# ページに出す項目。dir は大きい方が良いなら 1。group は表の見出し
ITEMS = [
    # 通算の項目と直近30日の項目は分ける（2026-12-25 利用者の指示）。直近30日は別の分類にして、通算の強み・課題とアベレージには混ぜない
    ("ps_wins", "競技", "PS個人戦の勝ち数", "勝", 1),
    ("ps_rate", "競技", "PS個人戦の勝率", "%", 1),
    ("ps_usage", "競技", "PSの起用率", "%", 1),
    ("tourney", "競技", "大会の点", "点", 1),
    ("ladder", "競技", "ランクマッチ100位以内の回数", "回", 1),
    ("best_rating", "競技", "ランクマッチの最高レート", "", 1),
    ("x_followers", "人気", "Xフォロワー数", "人", 1),
    ("yt_subs", "人気", "YouTube登録者数", "人", 1),
    ("twbl_followers", "人気", "Twitch・Bilibiliのフォロワー数", "人", 1),
    ("x_inc", "人気", "Xフォロワーの増加", "人", 1),
    ("yt_inc", "人気", "YouTube登録者の増加", "人", 1),
    # 増加の人数と増加率は別のものを測る（フォロワーの少ない選手の伸びは率で出る）ので両方出す（2026-12-25〜）
    ("x_growall_p", "人気", "Xフォロワーの増加率", "%", 1),
    ("yt_growall_p", "人気", "YouTube登録者の増加率", "%", 1),
    ("retention", "人気", "フォロワー100人あたりの配信1本の再生数", "回", 1),
    ("hours_season", "配信", "配信時間", "時間", 1),
    ("days_season", "配信", "配信した日数", "日", 1),
    ("live_total", "配信", "ライブ配信の合計再生数", "回", 1),
    ("live_median", "配信", "ライブ配信1本あたりの再生数", "回", 1),
    ("views_per_hour", "配信", "配信1時間あたりの再生数", "回", 1),
    ("videos_all", "配信", "投稿動画の本数", "本", 1),
    ("video_views", "配信", "投稿動画の再生数", "回", 1),
    ("shorts_views", "配信", "ショート動画の再生数", "回", 1),
    ("avg_len", "配信のやり方", "配信1回の平均の長さ", "時間", 1),
    ("per_week", "配信のやり方", "1週間あたりの配信回数", "回", 1),
    ("active_weeks", "配信のやり方", "配信した週の割合", "%", 1),
    ("prime_share", "配信のやり方", "夜に始めた配信の割合", "%", 0),
    ("team_act", "活動", "チーム活動の点", "点", 1),
    ("cross_team", "活動", "他チームの選手との配信の件数", "件", 1),
    ("amateur", "活動", "アマチュアとの対抗戦の回数", "回", 1),
    ("cross_events", "活動", "番組・大会への出演の回数", "回", 1),
    ("corp_events", "活動", "企業・店舗のイベントの回数", "回", 1),
    # 直近30日（2026-12-25 に戻した）。今の調子を見る項目。通算の強み・課題とは別に出し、全項目のアベレージには入れない
    ("x_grow30", "直近30日", "直近30日のXフォロワーの増加", "人", 1),
    ("x_grow30p", "直近30日", "直近30日のXフォロワーの増加率", "%", 1),
    ("yt_grow30", "直近30日", "直近30日のYouTube登録者の増加", "人", 1),
    ("yt_grow30p", "直近30日", "直近30日のYouTube登録者の増加率", "%", 1),
    ("hours30", "直近30日", "直近30日の配信時間", "時間", 1),
    ("days30", "直近30日", "直近30日に配信した日数", "日", 1),
    ("views30", "直近30日", "直近30日の配信の再生数", "回", 1),
    ("views_per_sub", "直近30日", "直近30日の登録者1人あたりの再生数", "倍", 1),
    # おまけ（2026-12-24〜）。役に立つかはぎりぎりだが、選手の個性が出る指標。上位を「個性」として出し、アベレージは別の分類にする（全項目には入れない）
    ("fun_longest", "おまけ", "一番長い配信", "時間", 1),
    ("fun_streak", "おまけ", "毎日配信した最長の連続日数", "日", 1),
    ("fun_late", "おまけ", "深夜（0時台〜4時台）に始めた配信の割合", "%", 1),
    ("fun_weekend", "おまけ", "土日に始めた配信の割合", "%", 1),
    ("fun_hit", "おまけ", "一番再生された配信がふだんの何倍か", "倍", 1),
    ("fun_bestday", "おまけ", "Xフォロワーが1日で一番増えた人数", "人", 1),
    ("fun_psday", "おまけ", "自分のチームのPSの試合の日にも配信した割合", "%", 1),
    ("fun_ladder_classes", "おまけ", "ランクマッチ100位以内に入ったクラスの数", "クラス", 1),
    ("fun_ps_classes", "おまけ", "PSの個人戦で使ったクラスの数", "クラス", 1),
    ("fun_title", "おまけ", "配信タイトルの平均の文字数", "文字", 1),
]


def _read_json(path):
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _follow_series():
    out = defaultdict(lambda: defaultdict(dict))
    path = os.path.join(DATA_DIR, "history.csv")
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["metric"] in ("followers", "youtube_subscribers") and r["period"] == "current":
                try:
                    out[r["player_name"]][r["metric"]][r["date"]] = float(r["value"])
                except ValueError:
                    pass
    return out


def _growth(series, days):
    """series は {日付: 値}。最新の値と、days 日前（その日が無ければ一番近い前の日）からの増加と増加率。days=None は記録開始から"""
    if not series:
        return None, None, None
    ds = sorted(series)
    last = ds[-1]
    if days is None:
        base = next((d for d in ds if d >= FOLLOW_FROM), ds[0])
    else:
        target = (datetime.strptime(last, "%Y-%m-%d") - timedelta(days=days)).strftime("%Y-%m-%d")
        older = [d for d in ds if d <= target]
        base = older[-1] if older else ds[0]
    v1, v0 = series[last], series[base]
    return v1, v1 - v0, (v1 - v0) / v0 * 100 if v0 else None


def _best_periods(fs, days=14):
    """選手ごとに、Xフォロワー・YouTube登録者が一番増えた days 日間と、その期間の全選手の中での順位。
    月ごとの増加と、その月の全選手の中での順位も出す（伸びた時期を褒めるため）"""
    out = defaultdict(dict)
    for metric, key in (("followers", "x"), ("youtube_subscribers", "yt")):
        by = {n: m.get(metric, {}) for n, m in fs.items() if m.get(metric)}
        # 月ごと（月の最初と最後の記録の差）
        monthly = defaultdict(dict)
        for n, ser in by.items():
            months = defaultdict(list)
            for d in sorted(ser):
                months[d[:7]].append(ser[d])
            for mo, vals in months.items():
                if len(vals) >= 7:
                    monthly[mo][n] = vals[-1] - vals[0]
        for n, ser in by.items():
            ds = sorted(ser)
            best = None
            for d in ds:
                end_target = (datetime.strptime(d, "%Y-%m-%d") + timedelta(days=days)).strftime("%Y-%m-%d")
                ends = [x for x in ds if d < x <= end_target]
                if not ends or (datetime.strptime(ends[-1], "%Y-%m-%d") - datetime.strptime(d, "%Y-%m-%d")).days < days - 2:
                    continue
                inc = ser[ends[-1]] - ser[d]
                if best is None or inc > best[2]:
                    best = (d, ends[-1], inc)
            res = {}
            if best and best[2] > 0:
                d0, d1, inc = best
                others = [m[d1] - m[d0] for m in by.values() if d0 in m and d1 in m]
                res["best"] = {"from": d0, "to": d1, "inc": inc, "pct": round(inc / ser[d0] * 100, 2) if ser[d0] else None,
                               "rank": 1 + sum(1 for x in others if x > inc), "n": len(others)}
            res["months"] = [{"month": mo, "inc": vals[n], "rank": 1 + sum(1 for x in vals.values() if x > vals[n]), "n": len(vals)}
                             for mo, vals in sorted(monthly.items()) if n in vals]
            out[n][key] = res
    return out


def _streams_by_player():
    path = os.path.join(DATA_DIR, "streams.json")
    data = _read_json(path) or {}
    items = list(data.get("streams", []))
    try:
        from other_streams import all_other_streams
        items += all_other_streams()
    except Exception:  # Twitch・Bilibili が読めなくても YouTube だけで出す
        pass
    out = defaultdict(list)
    for s in items:
        if s.get("status") != "ok" or not s.get("start_at"):
            continue
        dt = datetime.fromisoformat(s["start_at"].replace("Z", "+00:00")).astimezone(JST)
        if dt.strftime("%Y-%m-%d") < SEASON_FROM:
            continue
        out[s["player_name"]].append((dt, s.get("duration_sec") or 0))
        FUN_STREAMS[s["player_name"]].append({"dt": dt, "sec": s.get("duration_sec") or 0, "title": s.get("title") or "",
                                              "views": s.get("view_count")})
    return out


# おまけの指標のための配信の一覧（_streams_by_player が一緒に作る）
FUN_STREAMS = defaultdict(list)


# 0 が「その活動をしていない」を表す項目（site/review.html の NONE_KEYS と同じものにする。2026-12-25〜）
NONE_KEYS = {"tourney", "ladder", "hours_season", "days_season", "live_total", "live_median", "views_per_hour", "videos_all", "video_views", "shorts_views",
             "team_act", "cross_team", "amateur", "cross_events", "corp_events", "hours30", "days30", "views30"}

def build(out_dir, contribution=None):
    if contribution is None:
        contribution = _read_json(os.path.join(out_dir, "contribution.json")) or {}
    players = {}
    W = contribution.get("W", {})
    WQKEY = {"win": "Q1", "second": "Q2", "top4": "Q4", "top8": "Q8", "top16": "Q16", "w3": "Q3"}
    WQ_LABEL = {"win": "優勝", "second": "準優勝", "top4": "ベスト4", "top8": "ベスト8", "top16": "決勝トーナメント進出", "w3": "予選3勝"}
    WGKEY = {"win": "G1", "second": "G2", "top4": "G4", "top8": "G8", "day1": "GD"}
    WG_LABEL = {"win": "優勝", "second": "準優勝", "top4": "3位（ベスト4）", "top8": "ベスト8", "day1": "Day 1 出場"}
    for p in contribution.get("players", []):
        w, l = p.get("w", 0), p.get("l", 0)
        players[p["p"]] = {
            "team": p.get("t", ""),
            "comp_wins": w, "comp_rate": round(w / (w + l) * 100, 1) if w + l else None,
            "ladder": p.get("ladn", p.get("lad", 0)),
            "live_total": p.get("ls") or None, "live_median": p.get("lm") or None,
            "video_views": p.get("up", 0), "shorts_views": p.get("sh", 0),
            "team_act": p.get("ta", 0), "cross_team": p.get("xa", 0), "amateur": 0,
            "contribution": p.get("c", 0),
            "record": f"{w}勝{l}敗",
        }
        # 今シーズンの大会（貢献度の手入力分）。点は貢献度と同じ配点
        tp = sum(W.get(t, 0) for t in p.get("tour") or [])
        tp += W.get(WQKEY.get(p.get("wq") or "", ""), 0) + W.get(WGKEY.get(p.get("wg") or "", ""), 0)
        res = [f"{t[0]} {t[1]}" for t in p.get("tr") or []]
        if p.get("wq"):
            res.append(f"Premier Series WGP Qualifier 2026 {WQ_LABEL.get(p['wq'], p['wq'])}"
                       + (f"（{p['wqs']}{'、' + p['wqt'] if p.get('wqt') else ''}）" if p.get("wqs") else ""))
        if p.get("wg"):
            res.append(f"Shadowverse World Grand Prix 2026 {WG_LABEL.get(p['wg'], p['wg'])}" + (f"（{p['wgt']}）" if p.get("wgt") else ""))
        players[p["p"]]["tourney"] = round(tp, 2)
        players[p["p"]]["tourney_list"] = res
    # アマチュアとの対抗戦（貢献度のチーム活動の一覧から）
    for a in (contribution.get("team_activity") or {}).get("activities", []):
        if a.get("kind") == "amateur_match":
            for n in a.get("players", []):
                if n in players:
                    players[n]["amateur"] += 1
    # Shadowverse Vision の配信・動画の集計（選手のチャンネルを合算）
    vis = _read_json(os.path.join(DATA_DIR, "vision_channels.json")) or {}
    agg = defaultdict(lambda: defaultdict(float))
    subs = defaultdict(float)
    for ch in vis.get("channels", []):
        a = agg[ch["player_name"]]
        for k in ("stream_hours", "stream_days", "stream_views", "video_counts"):
            for w_ in ("d30", "all"):
                a[f"{k}_{w_}"] += (ch.get(k) or {}).get(w_) or 0
        if ch.get("platform") == "youtube":
            subs[ch["player_name"]] += ch.get("followers") or 0
    for name, a in agg.items():
        if name not in players:
            continue
        p = players[name]
        p["hours30"] = round(a["stream_hours_d30"], 1)
        p["days30"] = int(a["stream_days_d30"])
        p["hours_all"] = round(a["stream_hours_all"], 1)
        p["views30"] = int(a["stream_views_d30"])
        p["views_per_hour"] = round(a["stream_views_all"] / a["stream_hours_all"]) if a["stream_hours_all"] >= 5 else None
        p["views_per_sub"] = round(a["stream_views_d30"] / subs[name], 2) if subs[name] and a["stream_hours_d30"] else None
        p["videos_all"] = int(a["video_counts_all"])
    # 出演カレンダー
    ev = _read_json(os.path.join(DATA_DIR, "vision_events.json")) or {}
    for name in players:
        players[name].update({"cross_events": 0, "corp_events": 0, "events": []})
    for e in ev.get("events", []):
        who = {pa.get("player_name"): pa.get("role", "") for pa in e.get("participants", []) if pa.get("player_name")}
        for n in e.get("listed_players") or []:
            who.setdefault(n, "チーム" if not e.get("participants") else "")
        for name, role in who.items():
            p = players.get(name)
            if not p:
                continue
            pa = {"role": role}
            if e.get("kind") in CROSS_KINDS:
                p["cross_events"] += 1
            elif e.get("kind") in CORP_KINDS:
                p["corp_events"] += 1
            p["events"].append({"date": e.get("date", ""), "kind": e.get("kind", ""), "name": e.get("name", ""), "role": pa.get("role", "")})
    # ランクマッチの全期間（svlabo の記録。選手名が players.csv と同じ行だけ）
    lad_all, best = defaultdict(int), {}
    path = os.path.join(DATA_DIR, "svlabo_leaderboards.csv")
    if os.path.exists(path):
        with open(path, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                n = r.get("player_name")
                if n not in players:
                    continue
                lad_all[n] += 1
                try:
                    v = int(r.get("rating") or 0)
                except ValueError:
                    continue
                if v > best.get(n, (0,))[0]:
                    best[n] = (v, r.get("period", ""), r.get("class", ""), r.get("rank", ""))
    ach = (_read_json(os.path.join(DATA_DIR, "vision_players.json")) or {}).get("players", {})
    for name, p in players.items():
        p["ladder_all"] = lad_all.get(name, 0)
        p["best_rating"] = best[name][0] if name in best else None
        p["best_rating_at"] = f"{best[name][1]} {best[name][2]} {best[name][3]}位" if name in best else ""
        p["achievements"] = (ach.get(name) or {}).get("achievements", [])
    # 国内での活動（海外の選手の母国での配信・フォロワー・出演。評価の項目には入れず、ページに並べる。2026-12-24〜）
    from build_contribution import domestic
    dom = domestic(_read_json(os.path.join(DATA_DIR, "contribution_manual.json")) or {"players": []},
                   _read_json(os.path.join(DATA_DIR, "vision_channels.json")))
    for name, p in players.items():
        p["domestic"] = dom.get(name)
    # フォロワー
    fs = _follow_series()
    for name, p in players.items():
        x, ytb = fs.get(name, {}).get("followers", {}), fs.get(name, {}).get("youtube_subscribers", {})
        v, g, gp = _growth(x, 30)
        p["x_followers"], p["x_grow30"], p["x_grow30p"] = v, g, gp
        p["x_growall_p"] = _growth(x, None)[2]
        v, g, gp = _growth(ytb, 30)
        p["yt_subs"], p["yt_grow30"], p["yt_grow30p"] = v, g, gp
        # YouTube は登録者数を上から3桁で丸めて公開する（1万人以上は100人単位）ので、30日の伸びは丸めの幅に埋もれる。
        # 1万人以上のチャンネルは30日の伸びを出さず、7月26日からの伸びだけで見る（2026-12-24〜）
        if v is not None and v >= 10000:
            p["yt_grow30"] = p["yt_grow30p"] = None
        p["yt_growall_p"] = _growth(ytb, None)[2]
    bp = _best_periods(fs)
    for name, p in players.items():
        p["periods"] = bp.get(name, {})
    # 配信のやり方（PS開幕から）
    start, today = datetime.strptime(SEASON_FROM, "%Y-%m-%d").date(), datetime.now(JST).date()
    all_weeks = {(start + timedelta(days=i)).isocalendar()[:2] for i in range((today - start).days + 1)}
    weeks_total = len(all_weeks)
    sb = _streams_by_player()
    for name, p in players.items():
        st = [s for s in sb.get(name, []) if s[1] >= 600]  # 10分未満の枠（待機所・事故）は数えない
        if not st:
            p.update({"avg_len": None, "per_week": 0, "active_weeks": 0, "prime_share": None})
            continue
        p["avg_len"] = round(statistics.mean(d for _, d in st) / 3600, 2)
        p["per_week"] = round(len(st) / weeks_total, 2)
        p["active_weeks"] = round(len({dt.isocalendar()[:2] for dt, _ in st} & all_weeks) / weeks_total * 100, 1)
        p["prime_share"] = round(sum(1 for dt, _ in st if 19 <= dt.hour <= 23) / len(st) * 100, 1)
    # まとめた項目（2026-12-24〜）
    import math
    tw_f = defaultdict(float)
    for ch in vis.get("channels", []):
        if ch.get("platform") in ("twitch", "bilibili") and isinstance(ch.get("followers"), (int, float)):
            tw_f[ch["player_name"]] += ch["followers"]
    hours, sdays = defaultdict(float), defaultdict(set)
    for name, st in sb.items():
        hours[name] = sum(d for _, d in st if d >= 600) / 3600
        sdays[name] = {dt.date() for dt, d in st if d >= 600}
    tahmax = (contribution.get("K") or {}).get("tahmax") or 1
    # 他チームの選手との配信（貢献度のチーム横断のうち配信だけ。番組・大会などの出演は cross_events で別に数える）
    cross_streams = defaultdict(int)
    for a in (contribution.get("team_activity") or {}).get("activities", []):
        if a.get("kind") == "cross_stream":
            for n in a.get("players", []):
                cross_streams[n] += 1
    # PSの起用率: チームの試合（節・前後半・ROUND）のうち、個人戦（バトル1〜3）に出た試合の割合
    team_tag_of, team_matches, appear = {}, defaultdict(set), defaultdict(set)
    path = os.path.join(DATA_DIR, "players.csv")
    if os.path.exists(path):
        with open(path, encoding="utf-8-sig", newline="") as f:
            team_tag_of = {r["player_name"]: r["team_tag"] for r in csv.DictReader(f)}
    path = os.path.join(DATA_DIR, "match_results.csv")
    if os.path.exists(path):
        with open(path, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                k = (r["section"], r["half"], r["round_no"], r["round"])
                team_matches[r["team_tag"]].add(k)
                appear[r["player_name"]].add(k)
    team_matches = {t: len(v) for t, v in team_matches.items()}
    cps = {cp["p"]: cp for cp in contribution.get("players", [])}
    for name, p in players.items():
        cp = cps.get(name, {})
        games = cp.get("w", 0) + cp.get("l", 0)
        p["ps_wins"] = cp.get("w", 0)
        p["ps_wins_text"] = f"{cp.get('w', 0)}勝{cp.get('l', 0)}敗" if games else "出場なし"
        # 勝率は、1勝0敗で100%のように少ない試合数で極端にならないよう、3試合以上の選手だけ出す
        p["ps_rate"] = round(cp.get("w", 0) / games * 100, 1) if games >= 3 else None
        p["ps_rate_text"] = f"{cp.get('w', 0)}勝{cp.get('l', 0)}敗" if games >= 3 else ""
        tm = team_matches.get(team_tag_of.get(name, ""), 0)
        p["ps_usage"] = round(len(appear.get(name, ())) / tm * 100, 1) if tm else None
        p["ps_usage_text"] = f"{tm}試合中{len(appear.get(name, ()))}試合" if tm else ""
        x, y = p.get("x_followers") or 0, p.get("yt_subs") or 0
        p["followers_total"] = int(x + y + tw_f.get(name, 0)) or None
        xi = _growth(fs.get(name, {}).get("followers", {}), None)[1]
        yi = _growth(fs.get(name, {}).get("youtube_subscribers", {}), None)[1]
        p["x_inc"] = int(xi) if xi is not None else None
        p["yt_inc"] = int(yi) if yi is not None else None
        p["twbl_followers"] = int(tw_f[name]) if name in tw_f else None
        p["hours_season"] = round(hours.get(name, 0), 1)
        p["days_season"] = len(sdays.get(name, ()))
        p["video_total"] = (p.get("video_views") or 0) + (p.get("shorts_views") or 0)
        tar, tah = cp.get("tar", 0) or 0, cp.get("tah", 0) or 0
        ta, tamax = cp.get("ta", 0) or 0, (contribution.get("K") or {}).get("tamax") or 1
        if "TI" in W:  # 2026-12-25〜: 参加件数を対数で比べる元の式（貢献度と同じ）
            p["team_act"] = round(W["TI"] * math.log(1 + ta) / math.log(1 + tamax), 2) if ta else 0
            p["team_act_text"] = f"{ta}件（うち開いた{tah}件）"
        else:
            p["team_act"] = round(W.get("TP", 2) * tar + (W.get("TH", 1) * math.log(1 + tah) / math.log(1 + tahmax) if tah else 0), 2)
            p["team_act_text"] = f"出た割合 {round(tar * 100)}%、開いた{tah}件"
        p["cross_team"] = cross_streams.get(name, 0)
        lm = p.get("live_median")
        p["retention"] = round(lm / p["followers_total"] * 100, 2) if lm and p.get("followers_total") else None
        p["contribution_rank"] = None
    # おまけの指標
    ps_days = defaultdict(set)  # チームごとの試合の日
    ps_classes = defaultdict(set)
    path = os.path.join(DATA_DIR, "match_results.csv")
    if os.path.exists(path):
        with open(path, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                ps_days[r["team_tag"]].add(r["round"])
                if r.get("class"):
                    ps_classes[r["player_name"]].add(r["class"])
    for name, p in players.items():
        st = [x for x in FUN_STREAMS.get(name, []) if x["sec"] >= 600]
        cp = cps.get(name, {})
        p["fun_ladder_classes"] = len({x[1] for x in cp.get("ld", [])})
        p["fun_ps_classes"] = len(ps_classes.get(name, ())) if cp.get("w", 0) + cp.get("l", 0) else None
        series = fs.get(name, {}).get("followers", {})
        ds = sorted(series)
        gains = [series[b] - series[a] for a, b in zip(ds, ds[1:])
                 if (datetime.strptime(b, "%Y-%m-%d") - datetime.strptime(a, "%Y-%m-%d")).days == 1]
        p["fun_bestday"] = int(max(gains)) if gains else None
        if not st:
            for k in ("fun_longest", "fun_streak", "fun_late", "fun_weekend", "fun_hit", "fun_psday", "fun_title"):
                p[k] = None
            continue
        p["fun_longest"] = round(max(x["sec"] for x in st) / 3600, 1)
        days = sorted({x["dt"].date() for x in st})
        best = run = 1
        for a, b in zip(days, days[1:]):
            run = run + 1 if (b - a).days == 1 else 1
            best = max(best, run)
        p["fun_streak"] = best
        p["fun_late"] = round(sum(1 for x in st if x["dt"].hour < 5) / len(st) * 100, 1)
        p["fun_weekend"] = round(sum(1 for x in st if x["dt"].weekday() >= 5) / len(st) * 100, 1)
        views = [x["views"] for x in st if x["views"]]
        med = statistics.median(views) if len(views) >= 5 else 0
        p["fun_hit"] = round(max(views) / med, 1) if med else None
        sday = {x["dt"].strftime("%Y-%m-%d") for x in st}
        tdays = ps_days.get(team_tag_of.get(name, ""), set())
        p["fun_psday"] = round(len(sday & tdays) / len(tdays) * 100, 1) if tdays else None
        p["fun_title"] = round(statistics.mean(len(x["title"]) for x in st), 1)
    for p in players.values():
        for k in ("x_grow30p", "x_growall_p", "yt_grow30p", "yt_growall_p"):
            if p.get(k) is not None:
                p[k] = round(p[k], 2)
    out = {
        "updated": contribution.get("updated", ""),
        # none: 0 が「その活動をしていない」を表す項目（0 の選手は順位を付けず「記録なし」）。review.html の NONE_KEYS と同じ。
        # ランキングのページ（ranking.html）はこの印を見る（2026-12-25〜）
        "items": [{"key": k, "group": g, "label": lb, "unit": u, "dir": d, **({"none": True} if k in NONE_KEYS else {})} for k, g, lb, u, d in ITEMS],
        "players": players,
    }
    with open(os.path.join(out_dir, "review.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    return len(players)


if __name__ == "__main__":
    import sys
    print(build(sys.argv[1]))
