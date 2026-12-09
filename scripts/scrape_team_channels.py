"""各チームの公式 YouTube チャンネルの動画・配信を取得し、data/team_videos.json に保存する（2026-12-08〜）。

貢献度の「チーム活動」のうち、チームアカウントの発信（VARREL の振り返り配信、REJECT の VLOG など）を数えるため。
チャンネルは data/team_activity.json の team_channels（channel_id。空なら handle を channels.list の forHandle で引く）。
チームのチャンネルには他のゲームの動画も多いので、ここでは全部保存し、シャドバの動画かどうかは
scripts/team_activity.py がタイトル・概要欄で判定する。

取得方法（YouTube Data API v3。環境変数 YOUTUBE_API_KEY が必要）:
    channels.list でアップロード再生リストを引き、playlistItems.list を新しい順に team_activity.json の from より
    7日前まで読み、videos.list（snippet,statistics,liveStreamingDetails）で詳細を取る。1日数十ユニット。
    取れなかったチャンネルは前回の行を残す。

出力: data/team_videos.json
    {"updated": "YYYY-MM-DD", "channels": {team_tag: {"channel_id", "fetched"}},
     "videos": [{video_id, team_tag, channel_id, title, description, published_at, is_live, view_count, views_at}, ...]}
    published_at はライブ配信なら開始時刻、それ以外は公開時刻（UTC）。description は先頭2000文字。
"""
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

import requests

from common import DATA_DIR, today_str

OUT = os.path.join(DATA_DIR, "team_videos.json")
CONFIG = os.path.join(DATA_DIR, "team_activity.json")
API = "https://www.googleapis.com/youtube/v3/"
MAX_PAGES = 20
DESC_MAX_CHARS = 2000


def api_get(endpoint, params, key):
    r = requests.get(API + endpoint, params={**params, "key": key}, timeout=30)
    if r.status_code != 200:
        raise RuntimeError(f"{endpoint} HTTP {r.status_code}: {r.text[:200]}")
    time.sleep(0.2)
    return r.json()


def main():
    key = os.environ.get("YOUTUBE_API_KEY")
    if not key:
        print("[team-channels] YOUTUBE_API_KEY が無いため何もしない", file=sys.stderr)
        return 1
    with open(CONFIG, encoding="utf-8") as f:
        cfg = json.load(f)
    since = datetime.fromisoformat(cfg.get("from", "2026-06-22") + "T00:00:00+09:00").astimezone(timezone.utc)
    list_from = (since - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
    old = {"channels": {}, "videos": []}
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8") as f:
            old = json.load(f)
    by_id = {v["video_id"]: v for v in old.get("videos", [])}
    channels = old.get("channels", {})
    date_str = today_str()
    ok = 0
    for tag, ch in cfg.get("team_channels", {}).items():
        try:
            cid = ch.get("channel_id") or ""
            params = {"part": "contentDetails", "maxResults": 1}
            if cid:
                params["id"] = cid
            elif ch.get("handle"):
                params["forHandle"] = ch["handle"]
            else:
                continue
            items = api_get("channels", params, key).get("items", [])
            if not items:
                print(f"[team-channels] {tag}: チャンネルが見つからない（{cid or ch.get('handle')}）", file=sys.stderr)
                continue
            cid = items[0]["id"]
            uploads = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
            ids, token = [], None
            for _ in range(MAX_PAGES):
                p = {"part": "contentDetails", "playlistId": uploads, "maxResults": 50}
                if token:
                    p["pageToken"] = token
                data = api_get("playlistItems", p, key)
                older = False
                for it in data.get("items", []):
                    pub = (it.get("contentDetails") or {}).get("videoPublishedAt")
                    if not pub:
                        continue
                    if pub < list_from:
                        older = True
                        continue
                    ids.append(it["contentDetails"]["videoId"])
                token = data.get("nextPageToken")
                if older or not token:
                    break
            n = 0
            for i in range(0, len(ids), 50):
                data = api_get("videos", {"part": "snippet,statistics,liveStreamingDetails",
                                          "id": ",".join(ids[i:i + 50]), "maxResults": 50}, key)
                for it in data.get("items", []):
                    sn, live = it.get("snippet") or {}, it.get("liveStreamingDetails") or {}
                    views = (it.get("statistics") or {}).get("viewCount")
                    by_id[it["id"]] = {
                        "video_id": it["id"], "team_tag": tag, "channel_id": cid,
                        "title": sn.get("title", ""), "description": (sn.get("description") or "")[:DESC_MAX_CHARS],
                        "published_at": live.get("actualStartTime") or sn.get("publishedAt"),
                        "is_live": bool(live.get("actualStartTime")),
                        "view_count": int(views) if views and str(views).isdigit() else None, "views_at": date_str,
                    }
                    n += 1
            channels[tag] = {"channel_id": cid, "fetched": date_str}
            ok += 1
            print(f"[team-channels] {tag}: {n}本")
        except Exception as e:
            print(f"[team-channels] {tag}: 失敗（前回の値を残す）: {e}", file=sys.stderr)
    if not ok:
        print("[team-channels] 1チャンネルも取れなかったため書き換えない", file=sys.stderr)
        return 1
    videos = sorted(by_id.values(), key=lambda v: v.get("published_at") or "", reverse=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"updated": date_str, "channels": channels, "videos": videos}, f, ensure_ascii=False, indent=0)
    print(f"[team-channels] 合計{len(videos)}本")
    return 0


if __name__ == "__main__":
    sys.exit(main())
