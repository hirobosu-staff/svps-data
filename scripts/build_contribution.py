"""貢献度（site/contribution.html と player.html の「貢献度」欄）の元データを毎日作り直す。

公開時（GitHub Pages のビルド）に scripts/build_site_data.py から呼ばれ、
<出力先>/contribution.json を書く。標準ライブラリだけで動く。

以前は別の場所で計算した結果を site/contribution.js に貼り付けていたため、第10節終了時点で
止まっていた。2026-11-17 から、毎日取得しているデータで自動的に計算し直す。

自動で取る項目（毎日更新）:
    競技          … data/match_results.csv の個人戦（バトル1〜3）の勝敗
    配信（ライブ） … data/streams.json のライブ配信。live_from（8月3日）から最新までの合計再生数と1本あたり中央値
    配信（投稿動画）… data/uploads.json（scrape_uploads.py）のレギュラーシーズン中の投稿動画の合計再生数。
                     ショート動画は別の項目（合計再生数、配点 VS）として分けて採点する（2026-11-18〜）。
                     uploads.json の古い行に is_short が無いときは、長さ180秒以下をショートとみなす。
                     uploads.json が無い場合は history.csv に残っている shadowverse-reference.com の値（11月4日）を使う
    ランクマッチ   … data/svlabo_leaderboards.csv で、ladder_from_period 以降の各期間・各クラスの100位以内に入った回数
                     contribution_manual.json の players[].ladder_weight がある選手は、回数をその倍率で数える（2026-12-17〜）
    主催           … PS選手を集めた大会・企画の主催（players[].organized。1件 OR 点。2026-12-25〜）
    チーム活動（個人） … 2026-12-25 から、参加件数を最多の選手を満点にして対数で比べる式（配点 TI）に戻した
    国内活動       … 海外の選手（Mishadow51・MingiGod）の母国での配信・フォロワー・番組や大会への出演（players[].domestic。2026-12-24〜）。
                     配信は1時間 DS 点（上限 DSM）、フォロワーは1,000人で DF 点（上限 DFM）、出演は1件 DA 点
    全ビヨンド     … 1つの期間で7クラスすべて100位以内に入った回数（記録のある全期間）。ladder_from_period 以降（プロ入り後）は FBP 点、
                     それより前は FBA 点。期間の途中で確かめた分は players[].full_beyond に期間名で書く（2026-12-24〜）
    配信（Bilibili）… data/bilibili_videos.json（scrape_bilibili.py）の投稿動画の再生数を「投稿動画」に足す。
                     data/vision_channels.json（scrape_vision.py、Shadowverse Vision の集計）の方が新しければそちらを使う（2026-12-17〜）。
                     send="bilibili" の選手（Mishadow51）は、ライブ配信の再生数に当たる数字が無いため、
                     ライブの2項目（ライブ合計・1本あたり）だけを他の項目から換算する
    配信（Twitch）  … send="twitch" の選手（Chappy）は、data/twitch_streams.json（TwitchTracker から取り込み）の
                     配信ごとの平均同接と配信時間を data/twitch_conversion.json の式で再生数に換算し、YouTube の
                     選手と同じ「ライブ合計」「1本あたり（中央値）」で採点する（2026-11-30〜。それまでは視聴時間からの推計）
    チーム活動・チーム横断 … scripts/team_activity.py が、選手の配信（タイトル・概要欄）、チームの公式 YouTube、
                     data/team_activity.json の手入力分から集める。選手ごとの参加件数を、最多の選手を満点にして対数で比べる
                     （配点 T・X、2026-12-08〜）。チームごとの件数と点数も contribution.json の team_activity に入れる
                     2026-12-24 から、個人はチーム活動に出た割合（配点 TP）・配信者として開いた件数（配点 TH）・チーム横断（配点 X）、
                     チームは活動した日数・活動した週の割合・1回あたりに出た選手の割合（配点 T。チームの貢献度にだけ足す）で採点する
手入力の項目（data/contribution_manual.json）:
    表彰・大会結果・note・WGP予選、配点、Twitchのみの選手の配信の推計値、Vision の選手ページのスラッグ

計算式は旧版（配点シミュレーターの案A）と同じ。満点の基準（全選手の最高値）も毎回計算し直す。
"""
import csv
import json
import os
import re
import statistics
from collections import defaultdict
from datetime import datetime, timedelta, timezone

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(REPO_ROOT, "data")
JST = timezone(timedelta(hours=9))


def _read_csv(name):
    path = os.path.join(DATA_DIR, name)
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _read_json(name):
    path = os.path.join(DATA_DIR, name)
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _norm(name):
    return re.sub(r"[\s　]", "", str(name or "")).lower()


def _jst_date(iso):
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(JST).strftime("%Y-%m-%d")


def _raw_comp(w, l):
    """競技の素点（旧版と同じ式）。勝ち数と、試合数で補正した勝率の組み合わせ。"""
    return 0 if w + l == 0 else 3 * w + 10 * (w + 2.5) / (w + l + 5)


def _progress_label(schedule, matches):
    """どの節まで終わっているか（「第11節前半」「第10節」など）。"""
    done = {(m["section"], m["half"]) for m in matches}
    if not done:
        return ""
    last = max(int(s) for s, _ in done)
    rows = [r for r in schedule if r["section"] == str(last)]
    if rows and all(r["score1"] != "" for r in rows):
        return f"第{last}節"
    halves = {h for s, h in done if s == str(last)}
    return f"第{last}節{'前半' if halves == {'前半'} else ''}"


def domestic(manual, vis_doc):
    """海外の選手の母国での活動（2026-12-24〜）。contribution_manual.json の players[].domestic と
    Shadowverse Vision の集計（vision_channels.json）からまとめる。

    domestic = {"country": "中国", "platform": "bilibili", "activities": [{"date", "kind", "title", "url"}]}
    platform を書いた選手は、そのプラットフォームの配信本数・配信時間・フォロワー数を Vision の集計
    （記録開始 2026-06-21 以降の配信）から読む。activities は母国の番組・大会・解説・イベントへの出演（手入力）。
    kind は program（番組）・cast（大会の解説・実況）・tournament（大会に出場）・event（イベント）。
    今季（7月以降）の活動だけを入れる。
    build_review.py も個人比較に並べるために使う"""
    ch = {(c.get("player_name"), c.get("platform")): c for c in (vis_doc or {}).get("channels", [])}
    out = {}
    for e in manual["players"]:
        d = e.get("domestic")
        if not d:
            continue
        c = ch.get((e["player"], d.get("platform"))) or {}
        out[e["player"]] = {
            "country": d.get("country", ""), "pf": d.get("platform_label") or d.get("platform") or "",
            "sn": (c.get("stream_counts") or {}).get("all") or 0,
            "sh": round((c.get("stream_hours") or {}).get("all") or 0, 1),
            "fo": c.get("followers") or 0,
            "acts": [[a["date"], a["kind"], a["title"], a.get("url", "")] for a in d.get("activities", [])],
        }
    return out


def build(live_to=None, max_section=None, ladder_to_period=None, uploads_from_reference=False):
    """引数は検算用（旧版と同じ締め日で計算し直して突き合わせるため）。通常はすべて None。"""
    manual = _read_json("contribution_manual.json")
    players_csv = _read_csv("players.csv")
    team_of = {p["player_name"]: p for p in players_csv}
    W = manual["weights"]

    # --- 競技 ---
    matches = _read_csv("match_results.csv")
    if max_section is not None:
        matches = [m for m in matches if int(m["section"]) <= max_section]
    wl = defaultdict(lambda: [0, 0])
    for m in matches:
        wl[m["player_name"]][0 if m["result"] == "WIN" else 1] += 1

    # --- 配信（ライブ） ---
    streams_doc = _read_json("streams.json") or {"streams": []}
    live_from = manual["live_from"]
    if live_to is None:
        live_to = streams_doc.get("updated") or datetime.now(JST).strftime("%Y-%m-%d")
    live = defaultdict(list)
    for s in streams_doc["streams"]:
        if s.get("status") != "ok" or not s.get("start_at") or s.get("view_count") is None:
            continue
        if live_from <= _jst_date(s["start_at"]) <= live_to:
            live[s["channel_id"]].append(s["view_count"])

    # Twitch の配信（other_streams.py。TwitchTracker から取り込んだ配信の再生数を換算したもの）。
    # send="twitch" の選手は、YouTube の配信と同じ「ライブ合計」「1本あたり（中央値）」で採点する（2026-11-30〜）
    from other_streams import twitch_streams, conversion
    tw_live = defaultdict(list)
    for s in twitch_streams():
        if s.get("view_count") is not None and live_from <= _jst_date(s["start_at"]) <= live_to:
            tw_live[s["player_name"]].append(s)
    tw_conv = conversion()

    # --- 配信（投稿動画） ---
    uploads_doc = None if uploads_from_reference else _read_json("uploads.json")
    up_by_channel = None
    if uploads_doc:
        up_by_channel = defaultdict(lambda: {"up": 0, "un": 0, "sh": 0, "sn": 0})
        for v in uploads_doc.get("videos", []):
            short = v.get("is_short")
            if short is None:
                short = (v.get("duration_sec") or 10 ** 9) <= 180
            agg = up_by_channel[v["channel_id"]]
            if short:
                agg["sh"] += v.get("view_count") or 0
                agg["sn"] += 1
            else:
                agg["up"] += v.get("view_count") or 0
                agg["un"] += 1
        fetched = set(uploads_doc.get("channels", {}))
    # Bilibili の投稿動画（scrape_bilibili.py）。本人の投稿一覧に出る動画（共同クレジットを含む）の再生数を
    # YouTube の投稿動画に足す。ライブ配信の録画（kind="live_replay"）は数えない（2026-11-29〜）
    bili_doc = _read_json("bilibili_videos.json") or {"videos": []}
    bili_since = (uploads_doc or {}).get("since") or bili_doc.get("since") or "2026-07-11"
    bili = defaultdict(lambda: {"up": 0, "un": 0})
    for v in bili_doc.get("videos", []):
        if v.get("kind") == "video" and v.get("view_count") is not None and _jst_date(v["published_at"]) >= bili_since:
            bili[v["player_name"]]["up"] += v["view_count"]
            bili[v["player_name"]]["un"] += 1
    # scrape_bilibili.py は Actions から取れない日が続いている（2026-12-07〜）。Shadowverse Vision の集計
    # （scrape_vision.py の vision_channels.json）の方が新しければ、Bilibili の投稿動画の再生数はそちらを使う（2026-12-17〜）。
    # Vision の数字は、記録開始（2026-06-21）以降に投稿された動画（ライブ配信以外。ショートを含む）の今の再生数の合計
    vis_doc = _read_json("vision_channels.json") or {}
    bili_src, bili_updated = "bilibili", bili_doc.get("updated")
    if (vis_doc.get("updated") or "") > (bili_doc.get("updated") or ""):
        for c in vis_doc.get("channels", []):
            vv = (c.get("video_views") or {}).get("all")
            if c.get("platform") == "bilibili" and vv is not None and c.get("player_name") in team_of:
                bili[c["player_name"]] = {"up": vv, "un": (c.get("video_counts") or {}).get("all") or 0}
                bili_src, bili_updated = "vision", vis_doc["updated"]
    # 本国基準（2026-12-24〜）: Bilibili は投稿動画が主な形なので、send="bilibili" の選手は投稿動画の1本あたり（中央値）も出す
    bili_med = defaultdict(list)
    for v in bili_doc.get("videos", []):
        if v.get("kind") == "video" and v.get("view_count") is not None and _jst_date(v["published_at"]) >= bili_since:
            bili_med[v["player_name"]].append(v["view_count"])
    ref_up = {}
    for r in _read_csv("history.csv"):
        if r["metric"] == "video_view_count" and r["period"] == "regular_season" and r["value"] != "":
            if r["player_name"] not in ref_up or ref_up[r["player_name"]][0] < r["date"]:
                ref_up[r["player_name"]] = (r["date"], float(r["value"]))

    # --- ランクマッチ ---
    board = _read_csv("svlabo_leaderboards.csv")
    periods = list(dict.fromkeys(r["period"] for r in board))  # ファイルは新しい期間が先頭
    target = periods[:periods.index(manual["ladder_from_period"]) + 1] if manual["ladder_from_period"] in periods else []
    if ladder_to_period in target:
        target = target[target.index(ladder_to_period):]
    target_set = set(target)
    labels = manual.get("expansion_labels", {})

    def period_label(p):
        m = re.match(r"^(.*?)\s*(前半戦|後半戦)$", p)
        if m and m.group(1) in labels:
            return f"{labels[m.group(1)]} {m.group(2)}"
        return p

    aliases = manual.get("svlabo_name_aliases", {})
    ladder = defaultdict(list)
    for r in board:
        if r["period"] not in target_set:
            continue
        try:
            rank = int(r["rank"])
        except ValueError:
            continue
        if rank <= 100:
            ladder[_norm(r["player_name"])].append((target.index(r["period"]), r["period"], r["class"], rank, int(r["rating"])))

    # --- 全ビヨンド（1つの期間で7クラスすべてトップ100に入ったこと。2026-12-24〜） ---
    # 記録のある全期間で数える。ladder_from_period 以降（7月以降。ランクマッチ補正と同じ範囲）をプロ入り後とし、配点を重くする。
    # 期間の途中で取り込んだデータには、期間の最後までの記録が入っていないので、利用者が確かめた分は
    # contribution_manual.json の players[].full_beyond（期間名のリスト）で足す。データで7クラスそろえば二重には数えない
    full_classes = defaultdict(lambda: defaultdict(set))
    for r in board:
        try:
            if int(r["rank"]) <= 100:
                full_classes[_norm(r["player_name"])][r["period"]].add(r["class"])
        except ValueError:
            continue
    n_classes = max((len(c) for v in full_classes.values() for c in v.values()), default=7)

    # --- チーム活動・チーム横断 ---
    from team_activity import collect as collect_team_activity
    tact = collect_team_activity()
    acts_of = defaultdict(lambda: {"T": [], "X": []})
    for i, a in enumerate(tact["activities"]):
        for p in a["players"]:
            acts_of[p]["X" if a["kind"] in ("cross_stream", "cross_event") else "T"].append(i)

    # --- 国内での活動（海外の選手の母国での配信・フォロワー・出演。2026-12-24〜） ---
    dom_of = domestic(manual, vis_doc)

    # --- 選手ごと ---
    order = [e["player"] for e in manual["players"]]
    order += [p["player_name"] for p in players_csv if p["player_name"] not in order]
    manual_by = {e["player"]: e for e in manual["players"]}
    rows = []
    for name in order:
        if name not in team_of:
            continue  # players.csv にいない（引退など）選手は出さない
        pc, e = team_of[name], manual_by.get(name, {})
        cid_m = re.search(r"/channel/([A-Za-z0-9_-]+)", pc.get("youtube_url") or "")
        cid = cid_m.group(1) if cid_m else None
        send = e.get("send") or ("youtube" if cid else "none")
        w, l = wl[name]
        views = live.get(cid, []) if send == "youtube" else []
        tws = tw_live.get(name, []) if send == "twitch" else []
        if send == "twitch":
            views = [x["view_count"] for x in tws]
        if send in ("youtube", "bilibili") and up_by_channel is not None and cid in fetched:
            agg, up_src = dict(up_by_channel[cid]), "youtube"
        elif send == "bilibili":
            agg, up_src = {"up": 0, "un": 0, "sh": 0, "sn": 0}, "youtube"
        else:
            agg, up_src = {"up": ref_up.get(name, (None, 0))[1], "un": 0, "sh": 0, "sn": 0}, "reference"
        bb = bili[name] if send == "bilibili" else {"up": 0, "un": 0}
        if send == "bilibili":
            # YouTube の投稿動画（ショートを除く）に Bilibili の投稿動画を足す
            agg["up"] += bb["up"]
            agg["un"] += bb["un"]
        entries = []
        for key in {_norm(name), *[_norm(a) for a in aliases.get(name, [])]}:
            entries += ladder.get(key, [])
        # 古い期間から、同じ期間の中は順位の良い順
        entries.sort(key=lambda x: (-x[0], x[3]))
        fb_periods = {}
        for key in {_norm(name), *[_norm(a) for a in aliases.get(name, [])]}:
            for per, cls in full_classes.get(key, {}).items():
                if len(cls) >= n_classes:
                    fb_periods[per] = "data"
        for per in e.get("full_beyond", []):
            fb_periods.setdefault(per, "manual")
        # fb: [[期間の表示名, プロ入り後なら1, "data"（ランクマッチのデータ）か "manual"（手入力）], ...] 古い期間から
        fb = [[period_label(p), 1 if p in target_set else 0, src]
              for p, src in sorted(fb_periods.items(), key=lambda kv: -periods.index(kv[0]) if kv[0] in periods else 0)]
        awards = e.get("awards", [])
        tours = e.get("tournaments", [])
        note = e.get("note", {})
        wq = e.get("wgp_qualifier", {})
        rows.append({
            "p": name, "t": pc["team_name"], "slug": e.get("vision_slug", ""),
            "w": w, "l": l, "raw": _raw_comp(w, l),
            "s": None if send == "none" else (e.get("est35") if send == "twitch_est" else 0),
            "est": send == "twitch_est", "wt": e.get("watch_hours", 0),
            # tw: Twitch の配信を換算した再生数で採点（tn 本、配信時間 th 時間、平均同接の平均 ta、最大同接の最高 tp）
            "tw": send == "twitch", "tn": len(tws), "th": round(sum(x["duration_sec"] for x in tws) / 3600, 1),
            "ta": round(statistics.mean(x["avg_viewers"] for x in tws), 1) if tws else 0,
            "tp": max((x["max_viewers"] for x in tws), default=0),
            # lconv: ライブ配信の再生数に当たる数字が無い（Bilibili が主な配信先）ため、ライブの2項目だけ換算する
            "lconv": send == "bilibili", "bbu": bb["up"], "bbn": bb["un"],
            # home: 本国基準の配信（2026-12-24〜）。本国で主な形の活動（Bilibili の投稿動画）を、日本の選手のライブ配信と同じ2項目
            # （合計・1本あたり）で採点するための値。tot 合計再生数、n 本数、med 1本あたり（中央値）
            "home": {"pf": "Bilibili", "kind": "投稿動画", "tot": bb["up"], "n": bb["un"],
                     "med": statistics.median(bili_med[name]) if bili_med[name] else 0} if send == "bilibili" else None,
            "ls": sum(views), "ln": len(views), "lm": statistics.median(views) if views else 0,
            "up": int(agg["up"]), "un": agg["un"], "sh": int(agg["sh"]), "sn": agg["sn"], "up_src": up_src,
            "pr": sum(1 for a in awards if a["kind"] == "P"), "bb": sum(1 for a in awards if a["kind"] == "B"),
            "aw": [[a["name"], a["event"], a["kind"]] for a in awards],
            "tour": [t["kind"] for t in tours], "tr": [[t["event"], t["result"], t["kind"], t["url"]] for t in tours],
            "nt": note.get("score", 0), "nacc": note.get("account", ""),
            "narts": [[a["title"], a["date"], a["url"]] for a in note.get("articles", [])],
            "wq": wq.get("result", ""), "wqs": wq.get("swiss", ""), "wqt": wq.get("detail", ""),
            # wg: 世界大会（Shadowverse World Grand Prix 2026）の結果（win / second / top4 / top8 / day1）と、その内容（2026-12-17〜）
            "wg": (e.get("wgp") or {}).get("result", ""), "wgt": (e.get("wgp") or {}).get("detail", ""),
            # adj: 手入力の個人の補正 [[名前, 点数, 説明, 出典URL], ...]（contribution_manual.json の players[].adjustments）
            "adj": [[a["label"], a["points"], a.get("note", ""), a.get("url", "")] for a in e.get("adjustments", [])],
            # lad: 採点に使う回数（ladder_weight 倍）。ladn: 実際の回数、ladw: 倍率
            "lad": len(entries) * e.get("ladder_weight", 1), "ladn": len(entries), "ladw": e.get("ladder_weight", 1),
            "ld": [[period_label(x[1]), x[2], x[3], x[4]] for x in entries],
            "fb": fb,
            # dom: 国内での活動（海外の選手だけ。country 国、pf 配信先、sn 配信本数、sh 配信時間、fo フォロワー数、acts 出演 [[日付, 種類, 内容, 出典URL], ...]）
            "dom": dom_of.get(name),
            # org: PS選手を集めた大会・企画の主催 [[日付, 内容, 出典URL], ...]（players[].organized。1件 OR 点。2026-12-25〜）
            "org": [[a["date"], a["title"], a.get("url", "")] for a in e.get("organized", [])],
            # ta / xa: チーム活動・チーム横断の参加件数。tai / xai は team_activity.activities の番号
            "ta": len(acts_of[name]["T"]), "xa": len(acts_of[name]["X"]),
            # tah: 配信者として開いた件数、tar: チームのチーム活動のうち本人が出た割合（2026-12-24〜）
            "tah": tact["players"].get(name, {}).get("H", 0), "tar": tact["players"].get(name, {}).get("rate", 0),
            "tai": acts_of[name]["T"], "xai": acts_of[name]["X"],
        })

    yt = [r for r in rows if r["s"] is not None and not r["est"]]
    est = manual["twitch_estimate"]
    K = {
        "cmax": max((r["raw"] for r in rows), default=0) or 1,
        "tmax": max((r["ls"] for r in yt), default=0) or 1,
        "mmax": max((r["lm"] for r in yt), default=0) or 1,
        "umax": max((r["up"] for r in yt), default=0) or 1,
        "smax": max((r["sh"] for r in yt), default=0) or 1,
        "a": est["a"], "b": est["b"], "n": est["n"],
        "ladmax": max((r["lad"] for r in rows), default=0) or 1,
        "tamax": max((r["ta"] for r in rows), default=0) or 1,
        "xamax": max((r["xa"] for r in rows), default=0) or 1,
        "tahmax": max((r["tah"] for r in rows), default=0) or 1,
    }
    for r in rows:
        r["c"] = r["raw"] / K["cmax"] * 45  # 画面側は c × 配点 ÷ 45 で使う（旧版と同じ持ち方）
    progress = _progress_label(_read_csv("schedule.csv"), matches)
    return {
        "updated": datetime.now(JST).strftime("%Y-%m-%d"),
        "progress": progress,
        "live_from": live_from, "live_to": live_to,
        "uploads_updated": uploads_doc.get("updated") if uploads_doc else None,
        "uploads_since": uploads_doc.get("since") if uploads_doc else None,
        "bilibili_updated": bili_updated, "bilibili_src": bili_src,
        "twitch_conversion": {k: tw_conv[k] for k in ("a", "b", "c", "n", "r2", "period")} if tw_conv else None,
        "ladder_periods": [period_label(p) for p in reversed(target)],
        "W": W, "K": K, "players": rows,
        # チームの手入力の補正 {チームタグ: [[名前, 点数, 説明, 出典URL], ...]}（contribution_manual.json の team_adjustments）。
        # チーム別の貢献度 = 所属選手の合計点の平均 ＋ チーム活動・チーム横断の点 ＋ この補正
        "team_adjustments": {t: [[a["label"], a["points"], a.get("note", ""), a.get("url", "")] for a in v]
                             for t, v in manual.get("team_adjustments", {}).items()},
        "team_activity": {
            "from": tact["from"], "has_descriptions": tact["has_descriptions"], "teams": tact["teams"],
            "team_tmax": max((t["T"] for t in tact["teams"].values()), default=0) or 1,
            "team_xmax": max((t["X"] for t in tact["teams"].values()), default=0) or 1,
            "team_daymax": max((t["days"] for t in tact["teams"].values()), default=0) or 1,
            "team_weekmax": max((t["weeks"] for t in tact["teams"].values()), default=0) or 1,
            "team_sharemax": max((t["share"] for t in tact["teams"].values()), default=0) or 1,
            "activities": [{"date": a["date"], "kind": a["kind"], "teams": a["teams"], "players": a["players"],
                            "items": [[it["title"], it["url"], it["player"]] for it in a["items"]]}
                           for a in tact["activities"]],
        },
    }


def write(out_dir):
    data = build()
    path = os.path.join(out_dir, "contribution.json")
    os.makedirs(out_dir, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    return len(data["players"])


if __name__ == "__main__":
    import sys
    print(write(sys.argv[1] if len(sys.argv) > 1 else "."))
