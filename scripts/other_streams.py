"""YouTube 以外（Twitch・Bilibili）の配信を、data/streams.json と同じ形の配信データに直す（2026-11-30〜）。

build_site_data.py（配信ランキング・選手詳細の配信分析・比較の表）と build_contribution.py（貢献度）が使う。
標準ライブラリだけで動く。

Twitch … data/twitch_streams.json（import_twitchtracker.py で TwitchTracker のページから取り込んだ配信ごとの
          平均同接・最大同接・配信時間）。Twitch には再生数が無いので、data/twitch_conversion.json
          （fit_twitch_conversion.py が YouTube の配信から求めた式）で再生数に換算し、view_est=True を付ける。
          取り込んだ最後の配信より後は、配信中に記録した同接（data/live_sessions、poll_live.py）の Twitch の配信で
          続きを足す（2026-12-17〜。平均同接と配信時間が同じ形で取れるので、同じ式で換算する）。記録率（coverage）が
          0.5未満の配信は、平均同接が配信全体を表していないおそれがあるので使わない。
Bilibili … data/bilibili_videos.json のライブ配信の録画（kind="live_replay"）を、配信1回ごとにまとめる。
          録画のタイトルに入っている「2026年11月01日12点场」（北京時間）を開始時刻とし、録画の長さの合計を
          配信時間とする（配信中にタイトルを変えると録画が分かれるため）。Bilibili は過去の配信の視聴者数を
          公開していないので、録画の再生数の合計（replay_views）を再生数（view_count）として使う
          （2026-12-28 利用者「再生数のデータとか集めておいて、総配信時間のチームランキングとかに入れておきたい」
          「再生数はたしていい」。それまでは再生数を空にしていた）。

配信時間の合計は、同じ選手の配信が時間で重なる分（同時配信）を1回分として数える（union_seconds。
2026-12-28 利用者「配信時間に関しては同時配信を足したりはしないでほしい」）。再生数はそのまま足す。
"""
import json
import math
import os
import re
from collections import OrderedDict
from datetime import datetime, timedelta, timezone

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(REPO_ROOT, "data")
BEIJING = timezone(timedelta(hours=8))
SESSION_RE = re.compile(r"(\d{4})年(\d{1,2})月(\d{1,2})日\s*(\d{1,2})[点時时]")


def _read(name):
    path = os.path.join(DATA_DIR, name)
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _iso(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def conversion():
    return _read("twitch_conversion.json")


def twitch_views(avg_viewers, duration_sec, conv):
    """平均同接と配信時間から、YouTube の配信と同じ尺度の再生数に換算する。"""
    if not conv or not avg_viewers or not duration_sec:
        return 0
    hours = duration_sec / 3600
    return round(10 ** (conv["a"] + conv["b"] * math.log10(avg_viewers) + conv["c"] * math.log10(hours)))


MIN_LIVE_COVERAGE = 0.5


def live_twitch_sessions(channels, last_end):
    """data/live_sessions/*.json の Twitch の配信のうち、channels（twitch_streams.json の channels）のチャンネルで、
    取り込んだ最後の配信（last_end[ログイン名]）より後に始まったものを、twitch_streams.json の配信と同じ形で返す。"""
    # live_sessions_manual は live-poll の記録が無い日を手で記録した分（2026-12-09 の BO3リーグ。2026-12-24〜）
    paths = [os.path.join(DATA_DIR, d, n) for d in ("live_sessions", "live_sessions_manual")
             if os.path.isdir(os.path.join(DATA_DIR, d)) for n in sorted(os.listdir(os.path.join(DATA_DIR, d))) if n.endswith(".json")]
    out = []
    for path in paths:
        with open(path, encoding="utf-8") as f:
            sessions = json.load(f).get("sessions", [])
        for s in sessions:
            if s.get("platform") != "twitch" or not s.get("key", "").startswith("tw:"):
                continue
            login = s["key"].split(":")[1].lower()
            ch = channels.get(login)
            if not ch or not s.get("avg_viewers") or not s.get("duration_sec") or (s.get("coverage") or 0) < MIN_LIVE_COVERAGE:
                continue
            start = datetime.fromisoformat(s["started_at"].replace("Z", "+00:00"))
            if login in last_end and start <= last_end[login]:
                continue
            out.append({"login": login, "player_name": ch["player_name"], "team_tag": ch["team_tag"],
                        "title": s.get("title", ""), "start_at": _iso(start), "duration_sec": s["duration_sec"],
                        "avg_viewers": round(s["avg_viewers"]), "max_viewers": s.get("peak_viewers"),
                        "views_at": (s.get("ended_at") or s["started_at"])[:10]})
    return out


def twitch_streams():
    doc, conv = _read("twitch_streams.json"), conversion()
    if not doc:
        return []
    imported = {k: v.get("imported") for k, v in doc.get("channels", {}).items()}
    last_end = {}
    for s in doc.get("streams", []):
        end = datetime.fromisoformat(s["start_at"].replace("Z", "+00:00")) + timedelta(seconds=s["duration_sec"])
        last_end[s["login"]] = max(last_end.get(s["login"], end), end)
    live = live_twitch_sessions({k.lower(): v for k, v in doc.get("channels", {}).items()}, last_end)
    out = []
    for s in doc.get("streams", []) + live:
        start = datetime.fromisoformat(s["start_at"].replace("Z", "+00:00"))
        out.append({
            "platform": "twitch", "channel_id": f"twitch_{s['login']}", "video_id": None,
            "url": f"https://www.twitch.tv/{s['login']}",
            "player_name": s["player_name"], "team_tag": s["team_tag"], "title": s["title"],
            "start_at": s["start_at"], "end_at": _iso(start + timedelta(seconds=s["duration_sec"])),
            "duration_sec": s["duration_sec"],
            "view_count": twitch_views(s["avg_viewers"], s["duration_sec"], conv) if conv else None,
            "view_est": True, "views_at": s.get("views_at") or imported.get(s["login"]),
            "avg_viewers": s["avg_viewers"], "max_viewers": s["max_viewers"], "status": "ok",
        })
    return out


def bilibili_streams():
    doc = _read("bilibili_videos.json")
    if not doc:
        return []
    sessions = OrderedDict()
    for v in sorted(doc.get("videos", []), key=lambda v: v["published_at"]):
        if v.get("kind") != "live_replay":
            continue
        m = SESSION_RE.search(v.get("title", ""))
        if m:
            y, mo, d, h = (int(x) for x in m.groups())
            start = datetime(y, mo, d, h, tzinfo=BEIJING)
        else:  # タイトルに日時が無い録画は、公開日時から長さを引いた時刻を開始とみなす
            start = datetime.fromisoformat(v["published_at"].replace("Z", "+00:00")) - timedelta(seconds=v.get("duration_sec") or 0)
        key = (v["mid"], _iso(start))
        title = re.sub(r"^\s*【[^】]*】\s*", "", v.get("title", ""))
        title = SESSION_RE.sub("", title).replace("场", "").strip() or v.get("title", "")
        s = sessions.get(key)
        if s is None:
            s = sessions[key] = {
                "platform": "bilibili", "channel_id": f"bilibili_{v['mid']}", "video_id": None,
                "url": f"https://www.bilibili.com/video/{v['bvid']}/",
                "player_name": v["player_name"], "team_tag": v["team_tag"], "title": title,
                "start_at": _iso(start), "duration_sec": 0, "view_count": 0,
                "replay_views": 0, "replays": [], "views_at": v.get("views_at"), "status": "ok",
            }
        else:
            s["title"] = f"{s['title']} / {title}" if title not in s["title"] else s["title"]
        s["duration_sec"] += v.get("duration_sec") or 0
        s["replay_views"] += v.get("view_count") or 0
        s["view_count"] = s["replay_views"]
        s["replays"].append(v["bvid"])
    out = sorted(sessions.values(), key=lambda s: s["start_at"])
    for s in out:
        start = datetime.fromisoformat(s["start_at"].replace("Z", "+00:00"))
        s["end_at"] = _iso(start + timedelta(seconds=s["duration_sec"]))
    return out


def union_seconds(streams):
    """配信時間の合計。選手ごとに、配信の時間帯が重なる分（YouTube と Twitch の同時配信など）を1回分として数える。
    開始時刻か長さが無い配信は、重なりを確かめられないのでそのまま足す。"""
    by_player = {}
    total = 0
    for s in streams:
        sec = s.get("duration_sec") or 0
        if not sec:
            continue
        if not s.get("start_at"):
            total += sec
            continue
        a = datetime.fromisoformat(s["start_at"].replace("Z", "+00:00")).timestamp()
        by_player.setdefault(s.get("player_name"), []).append((a, a + sec))
    for spans in by_player.values():
        spans.sort()
        cur_a, cur_b = spans[0]
        for a, b in spans[1:]:
            if a <= cur_b:
                cur_b = max(cur_b, b)
            else:
                total += cur_b - cur_a
                cur_a, cur_b = a, b
        total += cur_b - cur_a
    return round(total)


def all_other_streams():
    return twitch_streams() + bilibili_streams()
