"""YouTube 以外（Twitch・Bilibili）の配信を、data/streams.json と同じ形の配信データに直す（2026-11-30〜）。

build_site_data.py（配信ランキング・選手詳細の配信分析・比較の表）と build_contribution.py（貢献度）が使う。
標準ライブラリだけで動く。

Twitch … data/twitch_streams.json（import_twitchtracker.py で TwitchTracker のページから取り込んだ配信ごとの
          平均同接・最大同接・配信時間）。Twitch には再生数が無いので、data/twitch_conversion.json
          （fit_twitch_conversion.py が YouTube の配信から求めた式）で再生数に換算し、view_est=True を付ける。
Bilibili … data/bilibili_videos.json のライブ配信の録画（kind="live_replay"）を、配信1回ごとにまとめる。
          録画のタイトルに入っている「2026年11月01日12点场」（北京時間）を開始時刻とし、録画の長さの合計を
          配信時間とする（配信中にタイトルを変えると録画が分かれるため）。Bilibili は過去の配信の視聴者数を
          公開していないので、再生数（view_count）は空にする。録画の再生数は replay_views に入れる。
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


def twitch_streams():
    doc, conv = _read("twitch_streams.json"), conversion()
    if not doc:
        return []
    imported = {k: v.get("imported") for k, v in doc.get("channels", {}).items()}
    out = []
    for s in doc.get("streams", []):
        start = datetime.fromisoformat(s["start_at"].replace("Z", "+00:00"))
        out.append({
            "platform": "twitch", "channel_id": f"twitch_{s['login']}", "video_id": None,
            "url": f"https://www.twitch.tv/{s['login']}",
            "player_name": s["player_name"], "team_tag": s["team_tag"], "title": s["title"],
            "start_at": s["start_at"], "end_at": _iso(start + timedelta(seconds=s["duration_sec"])),
            "duration_sec": s["duration_sec"],
            "view_count": twitch_views(s["avg_viewers"], s["duration_sec"], conv) if conv else None,
            "view_est": True, "views_at": imported.get(s["login"]),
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
                "start_at": _iso(start), "duration_sec": 0, "view_count": None,
                "replay_views": 0, "replays": [], "views_at": v.get("views_at"), "status": "ok",
            }
        else:
            s["title"] = f"{s['title']} / {title}" if title not in s["title"] else s["title"]
        s["duration_sec"] += v.get("duration_sec") or 0
        s["replay_views"] += v.get("view_count") or 0
        s["replays"].append(v["bvid"])
    out = sorted(sessions.values(), key=lambda s: s["start_at"])
    for s in out:
        start = datetime.fromisoformat(s["start_at"].replace("Z", "+00:00"))
        s["end_at"] = _iso(start + timedelta(seconds=s["duration_sec"]))
    return out


def all_other_streams():
    return twitch_streams() + bilibili_streams()
