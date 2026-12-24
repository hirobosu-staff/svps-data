"""チーム活動とチームをまたいだ活動を、配信・チームアカウントの動画・手入力から集める（2026-12-08〜）。

貢献度の「チーム活動」（配点 T）と「チーム横断」（配点 X）の元データ。build_contribution.py が呼び、
公開時に contribution.json の中に入れる。標準ライブラリだけで動く。

数えるもの（対象は data/team_activity.json の from 以降。最終ドラフトの翌日 2026-06-22 から）:
    チーム活動 … 次のどれか。同じチーム・同じ日（日本時間）の配信は、何人が別々に配信しても1件にまとめる。
        チーム配信     選手の配信で、同じチームの選手が2人以上出ているもの。出ている選手は、配信者本人と、
                       タイトル・概要欄に名前か @ハンドル が出てくる同じチームの選手。タイトルの名前は「w/」「with」「ゲスト」
                       「さんと」「〇〇さんに教わる」などの形で書かれているか、「スクリム」「ルムマ」「座談会」など
                       一緒に出ることが分かる言葉があるときだけ数える（Matcher.players_with。対戦相手の話や、
                       一人で行う応援配信の題名を数えないため）。タイトルに
                       「チーム配信」「公開チーム練習」「メンバー全員」などがあるものも入れる
        チームアカウント チームの公式 YouTube（data/team_videos.json）のシャドバの動画・配信。1本1件
        手入力         ブース・ファン交流会など（team_activity.json の team_events）
        アマチュアとの対抗戦 選手の配信で、タイトルに「対抗戦」「交流戦」があり、他のPSチームの名前が無いもの
                       （PSルールでのアマチュアチーム・PS志望選手との対抗戦など。kind は amateur_match、2026-12-23〜）。
                       同じチーム・同じ日は1件。チーム配信と同じ日に重なる配信は対抗戦の方だけに数える
    チーム横断 … 次のどれか。
        他チームとの配信 選手の配信で、他のチームのPS選手が出ているもの（タイトル・概要欄に名前か @ハンドル）。
                       タイトルに「スクリム」「合同」とチーム名があるものも入れる。同じ日・同じチームの組み合わせは1件
        手入力         外部大会のコーチ・解説、公式の場への出演（team_activity.json の cross_events）
    Shadowverse Vision の出演カレンダー（data/vision_events.json。scrape_vision.py、2026-12-17〜）の予定も足す。
        予定のチーム（Vision の teams、または予定名に出てくるチーム名）と同じチームの選手はチーム活動、
        それ以外の選手はチーム横断。選手が出ていないチーム同士の予定（公開スクリム）はチーム横断としてチームだけに数える。
        数えないもの: ミラー配信（公式戦を観る配信）、役割の無い出場（大会に選手として出たもの。大会の成績は別の項目で採点する）、
        team_activity.json の vision_skip_events に書いた予定（手入力の cross_events に同じものがある予定）、
        同じ選手が同じ日にほかの活動（配信・手入力）で数えられている分（同じ出来事を二重に数えないため）
    公式戦を観る配信（ミラー・同時視聴・観戦・ウォッチパーティ）は、概要欄に試合の出場選手が並ぶことが多いため、
    タイトルだけで判定し、チーム横断には数えない。
    概要欄に毎回同じ選手の名前（チームメンバーの紹介など）が入っているチャンネルは、その名前を概要欄では数えない
    （そのチャンネルの配信の4割以上に出てくる名前。配信が5本以上あるチャンネルだけ）。

使うデータ: data/streams.json（YouTube の配信）、data/stream_descriptions.json（配信の概要欄。scrape_streams.py）、
            data/twitch_streams.json（タイトルのみ）、data/team_videos.json（scrape_team_channels.py）、
            data/vision_events.json（scrape_vision.py）、data/players.csv、data/team_activity.json
"""
import csv
import json
import os
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(REPO_ROOT, "data")
JST = timezone(timedelta(hours=9))

TEAM_MARK_RE = re.compile(r"チーム(?:配信|練習|公開練習|ミラー)|公開チーム練習|メンバー(?:で|全員|事前評価)|全員揃|シャドバ部門|【[A-Z]{2,5}チーム")
# チームの全員が出ていることが題名から分かる配信（「CR全員で」「メンバー全員」「シャドバ部門による」など）は、
# 名前が書かれていなくてもそのチームの選手全員を数える（2026-12-23〜）
ALL_MEMBERS_RE = re.compile(r"全員(?:で|揃|集合|集結)|メンバー全員|チーム全員|シャドバ部門(?:による|で|の)")
WATCH_RE = re.compile(r"ミラー|同時視聴|観戦|ウォッチパーティ|副音声")
SCRIM_RE = re.compile(r"スクリム|合同練習|合同配信")
AMATEUR_RE = re.compile(r"対抗戦|交流戦")
NOT_SCRIM_RE = re.compile(r"直前|に向けて|前に")
# タイトルの名前を「一緒に出ている」とみなす条件（名前だけだと、対戦相手の話や一人で行う応援の題名も拾うため）。
#   1. タイトルに一緒に対戦・出演することを表す言葉（JOINT_RE）がある
#   2. 「w/」「with」「ゲスト」より後ろに名前がある
#   3. 名前（＋さん・くん・様・選手など）の直後が「と」「から」「×」「&」
#   4. 名前＋敬称があり、タイトルに「教わる」「コーチング」「育成」がある（「〇〇さんに教わる」など）
JOINT_RE = re.compile(r"ルムマ|ルームマッチ|壁打ち|本勝負|スクリム|BO\d|座談会|ラジオ|コラボ|対戦者同士|交流会")
WITH_RE = re.compile(r"w/|ｗ/|with|ゲスト|feat", re.I)
AFTER_NAME_RE = re.compile(r"^(?:さん|くん|ちゃん|様|選手|先生|氏)?(?:と|から|×|&|＆)")
HONOR_RE = re.compile(r"^(?:さん|くん|ちゃん|様|選手|先生|氏)")
TEACH_RE = re.compile(r"教わ|コーチング|育成|指導")
# シャドバ以外のゲームの配信（チームメンバーで別のゲームをしている配信など）は数えない
OTHER_GAME_RE = re.compile(r"APEX|Among ?Us|アモアス|PEAK|VALORANT|ヴァロ|スト6|Minecraft|マイクラ|ポケモン|モンハン|Fortnite|LoL", re.I)
SV_CONTEXT_RE = re.compile(r"シャドバ|シャドウバース|Shadowverse|プレミア|PS|ランクマ|2Pick|ルムマ|ビヨンド|BEYOND|応援", re.I)
SV_RE = re.compile(r"シャドバ|シャドウバース|Shadowverse|プレミアシリーズ|Premier Series|#シャドバPS", re.I)
HANDLE_RE = re.compile(r"@([^\s@/、,，。)）】\]「」『』<>|｜:：]+)")
# タイトルに出てくるチーム名。「vsZETA」のように前に vs が付く書き方も拾う
TEAM_TOKENS = {
    "CR": r"CR|Crazy ?Raccoon|クレイジーラクーン",
    "ZETA": r"ZETA",
    "DFM": r"DFM|DetonatioN",
    "VRL": r"VARREL|VRL|VL",
    "MRG": r"MRG|MURASH|ムラゲ|ムラッシュ",
    "RC": r"REJECT|RC",
    "RDL": r"RIDDLE|RID|RDL",
    "LVH": r"LVH|レバンガ",
}
TEAM_TOKEN_RE = {t: re.compile(rf"(?:(?<=vs)|(?<![A-Za-z]))(?:{p})(?![A-Za-z])", re.I if t != "VRL" else 0)
                 for t, p in TEAM_TOKENS.items()}
# Shadowverse Vision のチームID → players.csv の team_tag（出演カレンダーの teams に使う）
VISION_TEAM = {"crazy-raccoon": "CR", "zeta-division": "ZETA", "detonation-focusme": "DFM", "varrel": "VRL",
               "murash-gaming": "MRG", "reject": "RC", "riddle-order": "RDL", "levanga-hokkaido": "LVH"}
VISION_SKIP_KINDS = {"ミラー配信"}  # 公式戦を観る配信は、タイトルからの判定と同じく数えない


def _read_json(name, default=None):
    path = os.path.join(DATA_DIR, name)
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _jst_date(iso):
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(JST).strftime("%Y-%m-%d")


class Matcher:
    """タイトル・概要欄から、出てくるPS選手を拾う。"""

    def __init__(self, players, cfg):
        self.team_of = {p["player_name"]: p["team_tag"] for p in players}
        self.handles = {}
        for p in players:
            hs = list(cfg.get("player_handles", {}).get(p["player_name"], []))
            if p.get("x_handle"):
                hs.append(p["x_handle"])
            for h in hs:
                self.handles[h.lower()] = p["player_name"]
        self.name_res = []
        for p in players:
            names = [p["player_name"]] + cfg.get("name_aliases", {}).get(p["player_name"], [])
            for n in names:
                # 前後が英数字・カタカナのときは別の言葉の一部とみなす（「ミルティオ」の「ミル」など）
                pat = rf"(?<![A-Za-z0-9ァ-ヴー]){re.escape(n)}(?![A-Za-z0-9ァ-ヴー])"
                self.name_res.append((re.compile(pat, re.I), p["player_name"]))

    def players_with(self, title):
        """タイトルから、一緒に出ているとみなせる選手（上の条件1〜4）。"""
        found = set()
        if not title:
            return found
        joint = bool(JOINT_RE.search(title))
        w = WITH_RE.search(title)
        teach = bool(TEACH_RE.search(title))
        for h in HANDLE_RE.findall(title):
            name = self.handles.get(h.lower())
            if name:
                found.add(name)
        for rx, name in self.name_res:
            for mt in rx.finditer(title):
                after = title[mt.end():mt.end() + 4]
                if (joint or (w and mt.start() > w.start()) or AFTER_NAME_RE.search(after)
                        or (teach and HONOR_RE.search(after))):
                    found.add(name)
                    break
        return found

    def players_in(self, text):
        found = set()
        if not text:
            return found
        for h in HANDLE_RE.findall(text):
            name = self.handles.get(h.lower())
            if name:
                found.add(name)
        for rx, name in self.name_res:
            if rx.search(text):
                found.add(name)
        return found


def teams_in_title(title):
    return {t for t, rx in TEAM_TOKEN_RE.items() if rx.search(title or "")}


def vision_activities(cfg, team_of, acts, since):
    """Shadowverse Vision の出演カレンダー（data/vision_events.json）の予定を、チーム活動・チーム横断の形にする。
    数え方はこのファイルの先頭の説明を参照。acts はそれまでに集めた活動（同じ選手・同じ日の重複を除くのに使う）。"""
    doc = _read_json("vision_events.json", {}) or {}
    skip = set(cfg.get("vision_skip_events", []))
    done = {(p, a["date"]) for a in acts for p in a["players"]}
    done_teams = {(frozenset(a["teams"]), a["date"]) for a in acts if a["kind"] in ("cross_stream", "cross_event")}
    out = []
    for e in doc.get("events", []):
        if e["date"] < since or e.get("event_id") in skip or e.get("kind") in VISION_SKIP_KINDS:
            continue
        hosts = {VISION_TEAM[t] for t in e.get("teams", []) if t in VISION_TEAM}
        hosts |= {t for t, r in TEAM_TOKEN_RE.items() if r.search(e.get("name", ""))}
        title = e.get("name", "")
        if not e.get("participants"):
            # 選手の名前が載っていないチーム同士の予定（公開スクリムなど）は、チームだけに数える
            if len(hosts) >= 2 and (frozenset(hosts), e["date"]) not in done_teams:
                out.append({"kind": "cross_event", "date": e["date"], "teams": sorted(hosts), "players": set(),
                            "items": [{"title": title, "url": e.get("url", ""), "player": ""}]})
                done_teams.add((frozenset(hosts), e["date"]))
            continue
        ps = [p for p in e["participants"]
              if p.get("role") and p["player_name"] in team_of and (p["player_name"], e["date"]) not in done]
        if not ps:
            continue
        roles = "・".join(dict.fromkeys(p["role"] for p in ps))
        item = {"title": f"{title}（{roles}）", "url": e.get("url", ""), "player": ""}
        own, cross = {}, set()
        for p in ps:
            t = team_of[p["player_name"]]
            if t in hosts:
                own.setdefault(t, set()).add(p["player_name"])
            else:
                cross.add(p["player_name"])
            done.add((p["player_name"], e["date"]))
        for t, names in sorted(own.items()):
            out.append({"kind": "team_event", "date": e["date"], "teams": [t], "players": names, "items": [dict(item)]})
        if cross:
            out.append({"kind": "cross_event", "date": e["date"], "teams": sorted({team_of[p] for p in cross}),
                        "players": cross, "role": roles, "items": [dict(item)]})
    return out


def collect():
    cfg = _read_json("team_activity.json", {})
    since = cfg.get("from", "2026-06-22")
    with open(os.path.join(DATA_DIR, "players.csv"), encoding="utf-8-sig", newline="") as f:
        players = list(csv.DictReader(f))
    team_of = {p["player_name"]: p["team_tag"] for p in players}
    team_name = {p["team_tag"]: p["team_name"] for p in players}
    m = Matcher(players, cfg)
    exclude = set(cfg.get("exclude_video_ids", []))

    # --- 選手の配信（YouTube は概要欄も、Twitch はタイトルのみ） ---
    descs = _read_json("stream_descriptions.json", {}) or {}
    descs = descs.get("descriptions", descs)
    rows = []
    for s in (_read_json("streams.json", {}) or {}).get("streams", []):
        if s.get("status") != "ok" or not s.get("start_at") or s["video_id"] in exclude:
            continue
        if _jst_date(s["start_at"]) < since or s.get("player_name") not in team_of:
            continue
        rows.append({"player": s["player_name"], "date": _jst_date(s["start_at"]), "title": s.get("title", ""),
                     "desc": descs.get(s["video_id"], ""), "url": f"https://www.youtube.com/watch?v={s['video_id']}",
                     "id": s["video_id"], "channel": s.get("channel_id")})
    for s in (_read_json("twitch_streams.json", {}) or {}).get("streams", []):
        if _jst_date(s["start_at"]) < since or s.get("player_name") not in team_of:
            continue
        rows.append({"player": s["player_name"], "date": _jst_date(s["start_at"]), "title": s.get("title", ""),
                     "desc": "", "url": f"https://www.twitch.tv/{s['login']}", "id": f"tw:{s['login']}:{s['start_at']}",
                     "channel": f"twitch_{s['login']}"})

    # 概要欄に毎回出てくる名前（チームメンバーの紹介など）は、そのチャンネルでは数えない
    per_channel = defaultdict(list)
    for r in rows:
        r["desc_players"] = m.players_in(r["desc"]) - {r["player"]}
        if r["desc"]:
            per_channel[r["channel"]].append(r["desc_players"])
    boiler = {}
    for ch, lists in per_channel.items():
        if len(lists) >= 5:
            c = Counter(p for ps in lists for p in ps)
            boiler[ch] = {p for p, n in c.items() if n / len(lists) >= 0.4}

    team_acts, cross_acts, amateur_acts = {}, {}, {}
    members = defaultdict(set)
    for p in players:
        members[p["team_tag"]].add(p["player_name"])
    for r in rows:
        own = team_of[r["player"]]
        if OTHER_GAME_RE.search(r["title"]):
            continue
        if not r["id"].startswith("tw:") and not (SV_CONTEXT_RE.search(r["title"]) or teams_in_title(r["title"])
                                                   or SV_RE.search(r["desc"])):
            continue  # シャドバの配信と分からないもの（Twitch はシャドバのカテゴリの配信だけなので除かない）
        watch = bool(WATCH_RE.search(r["title"]))
        mentioned = m.players_with(r["title"]) - {r["player"]}
        if not watch:
            mentioned |= r["desc_players"] - boiler.get(r["channel"], set())
        same = {p for p in mentioned if team_of.get(p) == own}
        other = {p for p in mentioned if team_of.get(p) != own}
        item = {"title": r["title"], "url": r["url"], "player": r["player"]}
        cross_teams = set()
        if not watch:
            cross_teams = {team_of[p] for p in other}
            if SCRIM_RE.search(r["title"]) and not NOT_SCRIM_RE.search(r["title"]):
                cross_teams |= teams_in_title(r["title"]) - {own}
        # アマチュアチーム・PS志望選手との対抗戦（他のPSチームの名前が無いもの）。チーム活動として数える
        if not watch and AMATEUR_RE.search(r["title"]) and not (teams_in_title(r["title"]) - {own}) and not cross_teams:
            a = amateur_acts.setdefault((own, r["date"]), {"kind": "amateur_match", "date": r["date"], "teams": [own],
                                                           "players": set(), "hosts": set(), "items": []})
            a["hosts"].add(r["player"])
            a["players"] |= {r["player"]} | same
            a["items"].append(item)
            continue
        # 他チームとの配信は、同じチームの選手が一緒に出ていてもチーム横断だけに数える（同じ配信を二重に数えないため）。
        # ただし「チーム配信」などの言葉があるときはチーム活動にも数える
        if (same and not cross_teams) or TEAM_MARK_RE.search(r["title"]):
            a = team_acts.setdefault((own, r["date"]), {"kind": "team_stream", "date": r["date"], "teams": [own],
                                                        "players": set(), "hosts": set(), "items": []})
            a["hosts"].add(r["player"])
            a["players"] |= {r["player"]} | same
            if ALL_MEMBERS_RE.search(r["title"]):
                a["players"] |= members[own]
            a["items"].append(item)
        if cross_teams:
            teams = cross_teams
            if teams:
                key = (frozenset(teams | {own}), r["date"])
                a = cross_acts.setdefault(key, {"kind": "cross_stream", "date": r["date"],
                                                "teams": sorted(teams | {own}), "players": set(), "hosts": set(), "items": []})
                a["hosts"].add(r["player"])
                a["players"] |= {r["player"]} | other | same
                a["items"].append(item)

    # --- チームアカウントの動画・配信 ---
    # 同じ日に対抗戦とチーム配信の両方があれば、対抗戦だけにする（同じ出来事を二重に数えないため）
    for k in amateur_acts:
        team_acts.pop(k, None)
    acts = list(team_acts.values()) + list(cross_acts.values()) + list(amateur_acts.values())
    force = set(cfg.get("force_team_video_ids", []))
    for v in (_read_json("team_videos.json", {}) or {}).get("videos", []):
        if v["video_id"] in exclude or _jst_date(v["published_at"]) < since:
            continue
        # 題名にシャドバか、そのチームの選手の名前があるものだけ（概要欄にだけシャドバとある、他部門の動画を数えないため。2026-12-24〜）
        in_title = {p for p in m.players_in(v.get("title", "")) if team_of.get(p) == v["team_tag"]}
        if not (v["video_id"] in force or SV_RE.search(v.get("title", "")) or in_title):
            continue
        ps = {p for p in m.players_in(v.get("title", "") + "\n" + v.get("description", "")) if team_of.get(p) == v["team_tag"]}
        acts.append({"kind": "team_account", "date": _jst_date(v["published_at"]), "teams": [v["team_tag"]],
                     "players": ps, "items": [{"title": v.get("title", ""), "url": f"https://www.youtube.com/watch?v={v['video_id']}",
                                               "player": team_name.get(v["team_tag"], v["team_tag"])}]})

    # --- 手入力 ---
    for e in cfg.get("team_events", []):
        if e["date"] < since:
            continue
        acts.append({"kind": "team_event", "date": e["date"], "teams": [e["team"]],
                     "players": set(p for p in e.get("players", []) if p in team_of),
                     "items": [{"title": e["title"], "url": e.get("url", ""), "player": ""}]})
    for e in cfg.get("cross_events", []):
        if e["date"] < since:
            continue
        # 予定名にチーム名がある（そのチームが主催する）予定は、そのチームの選手にはチーム活動として数える
        # （CR Streamer League の CR の選手など。2026-12-23〜）
        hosts = teams_in_title(e["event"])
        own = [p for p in e.get("players", []) if p in team_of and team_of[p] in hosts]
        for t in sorted({team_of[p] for p in own}):
            acts.append({"kind": "team_event", "date": e["date"], "teams": [t],
                         "players": {p for p in own if team_of[p] == t},
                         "items": [{"title": f"{e['event']}（{e.get('role', '')}）", "url": e.get("url", ""), "player": ""}]})
        ps = [p for p in e.get("players", []) if p in team_of and p not in own]
        if not ps:
            continue
        acts.append({"kind": "cross_event", "date": e["date"], "teams": sorted({team_of[p] for p in ps}),
                     "players": set(ps), "role": e.get("role", ""),
                     "items": [{"title": f"{e['event']}（{e.get('role', '')}）", "url": e.get("url", ""), "player": ""}]})

    acts += vision_activities(cfg, team_of, acts, since)

    acts.sort(key=lambda a: (a["date"], a["kind"], a["teams"]))
    # チーム単位の指標（2026-12-24〜）: 活動した日数・活動した週の割合・1回あたりに出た選手の割合（公式チャンネルの動画は除く）
    size = Counter(team_of.values())
    start = datetime.strptime(since, "%Y-%m-%d").date()
    today = datetime.now(JST).date()
    all_weeks = {(start + timedelta(days=i)).isocalendar()[:2] for i in range((today - start).days + 1)}
    t_days, t_weeks, t_share, t_n = defaultdict(set), defaultdict(set), defaultdict(list), Counter()
    player_H, player_TP = Counter(), Counter()
    for a in acts:
        if a["kind"] in ("cross_stream", "cross_event"):
            continue
        t = a["teams"][0]
        t_days[t].add(a["date"])
        t_weeks[t].add(datetime.strptime(a["date"], "%Y-%m-%d").date().isocalendar()[:2])
        for p in a.get("hosts", ()):
            player_H[p] += 1
        # 出た選手が配信者1人しか分からない配信（公開チーム練習で相手の名前が無いものなど）は、
        # 参加の割合と1回あたりの参加率の計算から外す（相手をした選手を「出ていない」と数えないため）
        if len(a["players"]) < 2 and a["kind"] not in ("team_event", "team_account"):
            continue
        t_n[t] += 1
        if a["kind"] != "team_account":
            t_share[t].append(len(a["players"]) / max(1, size[t]))
        for p in a["players"]:
            player_TP[p] += 1
    player_T, player_X = Counter(), Counter()
    team_T, team_X = Counter(), Counter()
    for a in acts:
        cross = a["kind"] in ("cross_stream", "cross_event")
        for p in a["players"]:
            (player_X if cross else player_T)[p] += 1
        for t in a["teams"]:
            (team_X if cross else team_T)[t] += 1
        a["players"] = sorted(a["players"], key=lambda p: (team_of.get(p, ""), p))
        a["hosts"] = sorted(a.get("hosts", ()))
    return {
        "from": since,
        "activities": acts,
        # T: チーム活動に出た件数、X: チーム横断の件数、H: チーム活動・対抗戦を配信者として開いた件数、
        # rate: そのチームのチーム活動（出た選手が2人以上分かっているもの）のうち、本人が出た割合
        "players": {p["player_name"]: {"T": player_T[p["player_name"]], "X": player_X[p["player_name"]], "H": player_H[p["player_name"]],
                                       "rate": round(player_TP[p["player_name"]] / t_n[p["team_tag"]], 3) if t_n[p["team_tag"]] else 0}
                    for p in players},
        # days: 活動した日数、weeks: 活動した週の割合、share: 1回あたりに出た選手の割合、
        # n: 出た選手が2人以上分かっているチーム活動の件数（参加の割合の分母）
        "teams": {t: {"T": team_T[t], "X": team_X[t], "name": team_name[t], "n": t_n[t], "days": len(t_days[t]),
                      "weeks": round(len(t_weeks[t] & all_weeks) / len(all_weeks), 3) if all_weeks else 0,
                      "share": round(sum(t_share[t]) / len(t_share[t]), 3) if t_share[t] else 0}
                  for t in team_name},
        "has_descriptions": bool(descs),
    }


if __name__ == "__main__":
    d = collect()
    print(json.dumps({"teams": d["teams"], "players": d["players"]}, ensure_ascii=False))
    for a in d["activities"]:
        print(a["date"], a["kind"], ",".join(a["teams"]), ",".join(a["players"]), "|", " / ".join(i["title"][:50] for i in a["items"]))
