"""data/streams.json の配信を、Shadowverse: Worlds Beyond のリリース日（BACKFILL_FROM）までさかのぼって補う
（2026-11-30〜。配信ランキングの「期間比較」ページで、リリースから PS の発表までの配信量を比べるため）。

scrape_streams.py の初回のさかのぼりは「ライブ」タブを最大8ページ（240本）・1年前までしか読まなかったため、
配信の多い選手は 2025年12月〜2026年1月ごろより前が欠けていた。ここでは YouTube Data API の
アップロード再生リスト（channels.list → playlistItems.list）を新しい順に読み、videos.list で
liveStreamingDetails（actualStartTime / actualEndTime）がある動画を配信として足す。

    - 足すのは、そのチャンネルで既に入っている最古の配信より前に始まった配信だけ。それより後の期間は
      「ライブ」タブで取れているため（プレミア公開もライブと同じ形で返るので、重なる期間に足すと混ざる）
    - 足した行は source="api_backfill"。形式は scrape_streams.py の行と同じ
    - 終わったチャンネルは channels[channel_id]["api_backfill_from"] に BACKFILL_FROM を書き、次から飛ばす
    - API の消費は、さかのぼる本数50本ごとに playlistItems 1ユニット＋videos.list 1ユニット（全体で数百ユニット）

使い方: python backfill_streams_api.py   （環境変数 YOUTUBE_API_KEY が必要。daily-update.yml から毎日呼ぶが、
        全チャンネルが終わった後は API を使わずにすぐ終わる）
"""
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

import requests

from common import load_players, today_str
from scrape_streams import (STREAMS_JSON, channel_id_of, fetch_details_api, load_store, write_store)

BACKFILL_FROM = "2025-06-17"   # Shadowverse: Worlds Beyond のリリース日（日本時間）
API = "https://www.googleapis.com/youtube/v3/"
MAX_PAGES = 60                 # 1チャンネルで読む再生リストのページ数の上限（50本 × 60）


def api_get(endpoint, params, key):
    r = requests.get(API + endpoint, params={**params, "key": key}, timeout=30)
    if r.status_code != 200:
        raise RuntimeError(f"{endpoint} HTTP {r.status_code}: {r.text[:200]}")
    time.sleep(0.2)
    return r.json()


def main():
    key = os.environ.get("YOUTUBE_API_KEY")
    if not key:
        print("[backfill] YOUTUBE_API_KEY が無いため何もしない", file=sys.stderr)
        return 1
    store = load_store()
    from_utc = datetime.fromisoformat(BACKFILL_FROM + "T00:00:00+09:00").astimezone(timezone.utc)
    from_iso = from_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    list_from = (from_utc - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")  # 予約枠は公開日が開始より前になる
    targets = []
    for p in load_players():
        cid = channel_id_of(p)
        if cid and store["channels"].setdefault(cid, {}).get("api_backfill_from") != BACKFILL_FROM:
            targets.append((p, cid))
    if not targets:
        print("[backfill] 全チャンネル済み")
        return 0
    uploads = {}
    ids = [cid for _, cid in targets]
    for i in range(0, len(ids), 50):
        data = api_get("channels", {"part": "contentDetails", "id": ",".join(ids[i:i + 50]), "maxResults": 50}, key)
        for it in data.get("items", []):
            uploads[it["id"]] = it["contentDetails"]["relatedPlaylists"]["uploads"]
    known = {s["video_id"] for s in store["streams"]}
    date_str = today_str()
    added_total = 0
    for p, cid in targets:
        mine = [s["start_at"] for s in store["streams"] if s["channel_id"] == cid and s.get("start_at")]
        earliest = min(mine) if mine else "9999"
        if cid not in uploads:
            print(f"[backfill] {p['player_name']}: アップロード再生リストが取れない", file=sys.stderr)
            continue
        try:
            vids, token = [], None
            for _ in range(MAX_PAGES):
                params = {"part": "contentDetails", "playlistId": uploads[cid], "maxResults": 50}
                if token:
                    params["pageToken"] = token
                data = api_get("playlistItems", params, key)
                older = False
                for it in data.get("items", []):
                    pub = (it.get("contentDetails") or {}).get("videoPublishedAt")
                    if not pub:
                        continue
                    if pub < list_from:
                        older = True
                        continue
                    if pub <= earliest and it["contentDetails"]["videoId"] not in known:
                        vids.append(it["contentDetails"]["videoId"])
                token = data.get("nextPageToken")
                if older or not token:
                    break
            details, err = fetch_details_api(key, vids)
            if err:
                raise RuntimeError(err)
        except Exception as e:
            print(f"[backfill] {p['player_name']}: 失敗（翌日に取り直す）: {e}", file=sys.stderr)
            continue
        added = 0
        for vid, (d, why) in details.items():
            if not d or not d.get("start_at") or not (from_iso <= d["start_at"] < earliest):
                continue
            store["streams"].append({
                "video_id": vid, "channel_id": cid, "team_tag": p["team_tag"], "player_name": p["player_name"],
                "title": d.get("title", ""), "start_at": d["start_at"], "end_at": d.get("end_at"),
                "duration_sec": d.get("duration_sec"), "view_count": d.get("view_count"),
                "views_at": date_str if d.get("view_count") is not None else None,
                "status": "ok", "first_seen": date_str, "source": "api_backfill",
            })
            known.add(vid)
            added += 1
        store["channels"][cid]["api_backfill_from"] = BACKFILL_FROM
        added_total += added
        print(f"[backfill] {p['player_name']}: 再生リスト {len(vids)}本を確認、配信 {added}本を追加（既存の最古 {earliest[:10]} より前）")
    write_store(store)
    print(f"[backfill] 合計 {added_total}本を追加 -> {STREAMS_JSON}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
