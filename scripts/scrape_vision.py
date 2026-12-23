"""Shadowverse Vision（https://shadowverse-vision.com/ 、非公式ファンサイト。robots.txt は全ページ許可）のページに
入っている集計を毎日読む（2026-12-17〜）。

公開されている API は配信状況の /api/live（poll_live.py が使う）だけなので、それ以外はページの HTML から読む。
ページは Next.js で作られていて、表示に使うデータが self.__next_f.push([1,"…"]) の文字列に JSON で入っている。
その文字列をつなげ、決まった形のオブジェクト（{"playerId":… や {"key":…,"eventId":…）を取り出す。

作るもの:
    data/vision_channels.json … /streams（配信ステータス）の各チャンネル（YouTube・Twitch・Bilibili）の集計
        {"updated": "YYYY-MM-DD",
         "channels": [{"player_id", "player_name", "team_id", "platform", "channel_name", "channel_url", "followers",
                       "stream_hours", "stream_counts", "stream_days", "stream_views", "video_counts", "video_views"}],
         "followers": {channel_url: {"YYYY-MM-DD": フォロワー数}}}
        stream_* と video_* は {"d7", "d30", "all"}。all は Shadowverse Vision の記録開始（2026-06-21）以降。
        video_views は、その期間に投稿された動画（ライブ配信以外。ショートを含む）の今の再生数の合計。
        followers は日ごとの記録を残していく（Twitch・Bilibili のフォロワー数の推移に使う）。
    data/vision_events.json … /schedule（日程・出演カレンダー）の、試合以外の予定（大会・番組・ゲスト出演・イベント・
        公開スクリムなど）と、それに出た選手
        {"updated": "YYYY-MM-DD",
         "events": [{"key", "event_id", "name", "kind", "date", "url", "note", "teams": [チームID],
                     "participants": [{"player_id", "player_name", "role"}]}]}
        一度取れた予定は、ページから消えても残す（key で上書きする）。
        2026-12-23 から、選手ごとのページ（/players/{id}）の出演カレンダー（7月から翌月まで全部の月がページに入っている）も読み、
        その選手のページに出ている予定には "listed_players": [選手名] を付ける。チーム単位の予定（公開スクリムなど、
        participants が空でチームだけ入っているもの）は、そのチームの選手全員のページに出るので、選手ごとの出演として数えられる。
        選手ページのカレンダーの tournaments（大会の開催日）は全選手で同じ一覧で、出場の記録ではないため使わない。
    data/vision_players.json … 選手ページの「主な実績」（2026-12-23〜）
        {"updated": "YYYY-MM-DD", "players": {選手名: {"player_id", "achievements": [文字列]}}}
        「主な実績」の欄が無い選手は入れない。ページは表示用の部品の形なので、見出し「主な実績」の後ろの li の key を読む

使うところ:
    build_contribution.py … 主な配信先が Bilibili の選手（Mishadow51）の投稿動画の再生数（scrape_bilibili.py が
                            取れていない日の代わり）
    build_site_data.py    … 選手詳細のグラフの「Twitchフォロワー数」「Bilibiliフォロワー数」
    team_activity.py      … 貢献度の「チーム活動」「チーム横断」（出演カレンダーの予定）

検算: チャンネルが30未満しか取れない、予定が1件も取れないなど、ページの作りが変わったと思われるときは、
そのファイルを書き換えずに終了コード1で終わる（既存のファイルを守る）。
"""
import json
import os
import re
import sys
import time
from collections import defaultdict

import requests

from common import DATA_DIR, load_players, today_str

BASE = "https://shadowverse-vision.com"
UA = "svps-data (https://hirobosu-staff.github.io/svps-data/)"
CHANNELS_OUT = os.path.join(DATA_DIR, "vision_channels.json")
EVENTS_OUT = os.path.join(DATA_DIR, "vision_events.json")
PLAYERS_OUT = os.path.join(DATA_DIR, "vision_players.json")
ACHIEVE_LI_RE = re.compile(r'\["\$","li","((?:[^"\\]|\\.)*)"')
PUSH_RE = re.compile(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)')
CHANNEL_RE = re.compile(r'\{"playerId":"')
EVENT_RE = re.compile(r'\{"key":"[^"]+","eventId":"')
MIN_CHANNELS = 30
STAT_KEYS = (("streamHours", "stream_hours"), ("streamCounts", "stream_counts"), ("streamDays", "stream_days"),
             ("streamViews", "stream_views"), ("videoCounts", "video_counts"), ("videoViews", "video_views"))


def page_data(path):
    """ページの HTML から、self.__next_f.push に入っている文字列をつなげて返す。"""
    r = requests.get(BASE + path, timeout=60, headers={"User-Agent": UA})
    r.raise_for_status()
    return "".join(json.loads('"' + s + '"') for s in PUSH_RE.findall(r.text))


def objects(text, start_re):
    """text の中の、start_re で始まる JSON オブジェクトを順に返す（壊れているものは飛ばす）。"""
    dec = json.JSONDecoder()
    for m in start_re.finditer(text):
        try:
            obj, _ = dec.raw_decode(text, m.start())
        except ValueError:
            continue
        if isinstance(obj, dict):
            yield obj


def undef(v):
    """React のデータで「値なし」を表す "$undefined" を None にする。"""
    return None if v == "$undefined" else v


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save_json(path, data):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")


def stats(v):
    v = v if isinstance(v, dict) else {}
    return {k: v.get(k) for k in ("d7", "d30", "all")}


def scrape_channels(names, date):
    text = page_data("/streams")
    seen = {}
    for o in objects(text, CHANNEL_RE):
        if "videoViews" not in o or not o.get("channelUrl"):
            continue  # 過去配信の一覧（archives）など、チャンネルの集計ではないもの
        key = (o["playerId"], o.get("platform"), o["channelUrl"])
        row = {"player_id": o["playerId"], "player_name": names.get(o["playerId"], o.get("playerName")),
               "team_id": o.get("teamId"), "platform": o.get("platform"), "channel_name": o.get("channelName"),
               "channel_url": o["channelUrl"], "followers": undef(o.get("followerCount"))}
        for src, dst in STAT_KEYS:
            row[dst] = stats(o.get(src))
        seen[key] = row
    channels = sorted(seen.values(), key=lambda r: (r["player_id"], r["platform"] or "", r["channel_url"]))
    if len(channels) < MIN_CHANNELS:
        raise RuntimeError(f"チャンネルが{len(channels)}件しか取れない（ページの作りが変わった可能性）")
    old = load_json(CHANNELS_OUT, {})
    followers = old.get("followers", {})
    for c in channels:
        if isinstance(c["followers"], int):
            followers.setdefault(c["channel_url"], {})[date] = c["followers"]
    save_json(CHANNELS_OUT, {"updated": date, "channels": channels, "followers": followers})
    print(f"[vision] チャンネル {len(channels)}件（Twitch {sum(c['platform'] == 'twitch' for c in channels)}・"
          f"Bilibili {sum(c['platform'] == 'bilibili' for c in channels)}）")


def event_row(o, names):
    """出演カレンダーの予定1件（/schedule と選手ページで同じ形）を保存する形にする。"""
    parts = []
    for p in o.get("participants") or []:
        pl = p.get("player") if isinstance(p, dict) else None
        if not isinstance(pl, dict) or not pl.get("id"):
            continue
        parts.append({"player_id": pl["id"], "player_name": names.get(pl["id"], pl.get("name")),
                      "role": undef(p.get("role")) or ""})
    teams = undef(o.get("teams"))
    return {
        "key": o["key"], "event_id": undef(o.get("eventId")), "name": undef(o.get("eventName")) or "",
        "kind": undef(o.get("kind")) or "", "date": undef(o.get("dateKey")) or (undef(o.get("date")) or "")[:10],
        "url": undef(o.get("url")) or "", "note": undef(o.get("note")) or "",
        "teams": [t["id"] for t in teams if isinstance(t, dict) and t.get("id")] if isinstance(teams, list) else [],
        "participants": parts,
    }


def scrape_events(names, date):
    text = page_data("/schedule")
    found = {}
    for o in objects(text, EVENT_RE):
        found[o["key"]] = event_row(o, names)
    if not found:
        raise RuntimeError("予定が1件も取れない（ページの作りが変わった可能性）")
    events = {e["key"]: e for e in load_json(EVENTS_OUT, {}).get("events", [])}
    added = sum(1 for k in found if k not in events)
    for k, e in found.items():
        if events.get(k, {}).get("listed_players"):
            e["listed_players"] = events[k]["listed_players"]  # 選手ページから付けた分は残す
    events.update(found)
    save_json(EVENTS_OUT, {"updated": date, "events": sorted(events.values(), key=lambda e: (e["date"], e["key"]))})
    print(f"[vision] 予定 {len(found)}件（新しく{added}件、合計{len(events)}件）")


MONTHS_RE = re.compile(r'\{"months":\[')


def achievements(text):
    """選手ページの「主な実績」の項目（見出しの後ろ、次の section までの li）を返す。"""
    i = text.find('"children":"主な実績"')
    if i < 0:
        return []
    end = text.find('["$","section"', i)
    seg = text[i:end if end > 0 else i + 5000]
    return [json.loads('"' + m + '"') for m in ACHIEVE_LI_RE.findall(seg)]


def scrape_player_pages(names, date):
    """選手ページの出演カレンダー（appearances）を読み、vision_events.json に listed_players を足す。"""
    ids = set(names)
    for c in load_json(CHANNELS_OUT, {}).get("channels", []):
        if c.get("player_id"):
            ids.add(c["player_id"])
    events = {e["key"]: e for e in load_json(EVENTS_OUT, {}).get("events", [])}
    listed = defaultdict(set)
    achieve = {}
    ok = 0
    for pid in sorted(ids):
        try:
            text = page_data(f"/players/{pid}")
        except requests.RequestException as e:
            print(f"[vision] 選手ページ {pid} を読めない: {e}", file=sys.stderr)
            continue
        ach = achievements(text)
        if ach:
            achieve[names.get(pid, pid)] = {"player_id": pid, "achievements": ach}
        cal = next(objects(text, MONTHS_RE), None)
        if not cal or not isinstance(cal.get("months"), list):
            continue
        ok += 1
        name = names.get(pid, pid)
        for m in cal["months"]:
            for week in m.get("weeks") or []:
                for day in week or []:
                    if not isinstance(day, dict):
                        continue
                    for o in day.get("appearances") or []:
                        if not isinstance(o, dict) or not o.get("key"):
                            continue
                        listed[o["key"]].add(name)
                        if o["key"] not in events:
                            events[o["key"]] = event_row(o, names)
        time.sleep(0.5)
    if ok < len(ids) // 2:
        raise RuntimeError(f"選手ページのカレンダーが{ok}/{len(ids)}人分しか読めない（ページの作りが変わった可能性）")
    for key, ps in listed.items():
        old = set(events[key].get("listed_players") or [])
        events[key]["listed_players"] = sorted(old | ps)
    save_json(EVENTS_OUT, {"updated": date, "events": sorted(events.values(), key=lambda e: (e["date"], e["key"]))})
    if achieve:  # 1人も取れないときはページの作りが変わった可能性があるので、前のファイルを残す
        save_json(PLAYERS_OUT, {"updated": date, "players": dict(sorted(achieve.items()))})
    print(f"[vision] 主な実績 {len(achieve)}人")
    print(f"[vision] 選手ページ {ok}/{len(ids)}人分、選手の出演 {sum(len(v) for v in listed.values())}件")


def main():
    names = {p["ps_slug"]: p["player_name"] for p in load_players() if p.get("ps_slug")}
    date = today_str()
    failed = 0
    for fn in (scrape_channels, scrape_events, scrape_player_pages):
        try:
            fn(names, date)
        except (requests.RequestException, RuntimeError, ValueError) as e:
            print(f"[vision] {fn.__name__} に失敗（既存のファイルはそのまま）: {e}", file=sys.stderr)
            failed += 1
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
