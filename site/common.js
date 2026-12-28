// 全ページ共通のデータ読み込み・表示ヘルパー。
// history.csv / players.csv / player_images.json を読み込んで各ページのJSに渡す。

const DATA_URL = "data/history.csv";
const PLAYERS_URL = "data/players.csv";
const IMAGES_MANIFEST_URL = "data/player_images.json";
const MATCHES_URL = "data/match_results.csv";
const BATTLE_DETAILS_URL = "data/battle_details.csv";
const RESULT_JSON_URL = "data/result.json";
const SVLABO_URL = "data/svlabo_leaderboards.csv";
const SCHEDULE_URL = "data/schedule.csv";
// 公開時（GitHub Pages のビルド時）に scripts/build_site_data.py が作る集計済みファイル。
// history.csv（約8MB）や streams.json（約1.8MB）を毎回読まずに済むようにするためのもの。
const TIMESERIES_URL = "data/timeseries.json";
const STREAM_STATS_URL = "data/stream_stats.json";
// CR(ランクマッチ)順位の「TOP N入り回数」ランキングで選べるしきい値の候補
const CR_TOPN_THRESHOLDS = [10, 30, 50, 100];

// players.csv側の選手名と、外部サイト（svlabo.jp等）側の表記が一致しない既知のケース。
// 例: Chappy → svlabo.jp側は"Chappy_ttv"（Twitchハンドル込みの表記）、
//     ぱんさく → svlabo.jp側は"さくさくぱんだ"（そもそも表記が別物）。
// どちらもteam_tag=RID（RIDDLE ORDER）で本人だと裏取り済み。今後similarな表記ゆれが
// 見つかったらここに追記していく（scripts/common.pyのTEAM_TAG_ALIASESと同じ考え方）。
// 期間によって表記が変わることがあるので配列で持ち、本人名（players.csv の名前）も常に対象にする。
// Chappy は「Chappy_ttv」の期間と「Chappy」の期間（2026年の第8弾以降）があり、ぱんさくも同様に
// 「さくさくぱんだ」と「ぱんさく」の両方がある。以前は別名1つだけを見ていたため、
// 第8弾以降の記録が BEYOND回数・最高順位に数えられていなかった（2026-11-17 修正）。
const NAME_ALIASES = {
  "Chappy": ["Chappy_ttv"],
  "ぱんさく": ["さくさくぱんだ"],
  "Mishadow51": ["Mishadow"],  // svlabo 上は「VL｜Mishadow」（2026-11-17 に気付いて追加）
};
// svlabo.jp 上でその選手として扱う名前（正規化済み）の一覧
function svlaboNameKeys(player) {
  return [...new Set([player.player_name, ...(NAME_ALIASES[player.player_name] || [])].map(normalizeName))];
}

// サイト間の表記ゆれ（全角/半角スペース・大文字小文字）を吸収する緩い正規化。
// scripts/common.pyのnormalize_name()とロジックを合わせている。
function normalizeName(name) {
  return String(name == null ? "" : name).trim().replace(/[\s　]/g, "").toLowerCase();
}

// data/result.json の id (1〜8) と team_tag の対応。teams.json由来の並び順に合わせている。
const RESULT_ID_TO_TAG = {
  1: "CR", 2: "ZETA", 3: "DFM", 4: "VRL", 5: "MRG", 6: "RC", 7: "RDL", 8: "LVH",
};

// history.csvのperiod列は"jul_early_2026"や"regular_season"のような内部キー（英語）を
// そのまま保存している。以前はこれをそのままセレクトボックスやグラフの軸ラベルに出して
// いたため、UI上に生の英語キーが出てしまっていた。表示用に日本語ラベルへ変換する。
const MONTH_NUM = { jan: 1, feb: 2, mar: 3, apr: 4, may: 5, jun: 6, jul: 7, aug: 8, sep: 9, oct: 10, nov: 11, dec: 12 };
const PERIOD_LABELS = { current: "現在", regular_season: "レギュラーシーズン", cumulative_to_date: "通算" };

function periodLabel(period) {
  if (PERIOD_LABELS[period]) return PERIOD_LABELS[period];
  const m = String(period).match(/^([a-z]{3})_(early|late)_\d{4}$/);
  if (m && MONTH_NUM[m[1]]) return `${MONTH_NUM[m[1]]}月${m[2] === "early" ? "前半" : "後半"}`;
  return period; // 未知の形式はそのまま（フォールバック）
}

// 隔週periodを時系列順に並べるための数値キー。表示ラベル（"4月後半"等）の文字列ソートだと
// 桁数の関係で10月以降に順序が崩れるため、生のperiod文字列から直接計算する。
function periodSortKey(period) {
  if (period === "regular_season") return -1;
  const m = String(period).match(/^([a-z]{3})_(early|late)_(\d{4})$/);
  if (m && MONTH_NUM[m[1]]) return parseInt(m[3], 10) * 100 + MONTH_NUM[m[1]] * 10 + (m[2] === "early" ? 0 : 1);
  return 0;
}

// クラス名 → アイコンファイル名（アップロードされた公式クラスアイコンを使用）
const CLASS_ICONS = {
  "エルフ": "class_elf.svg",
  "ロイヤル": "class_royal.svg",
  "ウィッチ": "class_witch.svg",
  "ドラゴン": "class_dragon.svg",
  "ナイトメア": "class_nightmare.svg",
  "ビショップ": "class_bishop.svg",
  "ネメシス": "class_nemesis.svg",
  "ニュートラル": "class_neutral.svg",
};

function classIconHTML(className, size) {
  size = size || 20;
  const file = CLASS_ICONS[className];
  if (!file) return `<span style="font-size:12px;color:var(--text-muted);">${className || "-"}</span>`;
  return `<img src="images/classes/${file}" width="${size}" height="${size}" alt="${className}" title="${className}" style="vertical-align:middle;">`;
}

const TEAM_COLORS = {
  CR: "#e11d48", ZETA: "#7c3aed", DFM: "#f97316", VRL: "#eab308",
  MRG: "#10b981", RC: "#be123c", RDL: "#6366f1", LVH: "#0891b2",
};

const METRIC_LABELS = {
  followers: "Xフォロワー数",
  youtube_subscribers: "YouTube登録者数",
  twitch_followers: "Twitchフォロワー数",
  bilibili_followers: "Bilibiliフォロワー数",
  stream_duration: "配信時間 (h)",
  stream_duration_cumulative: "累積配信時間 (h)",
  watch_time: "配信視聴時間 (h)",
  video_view_count: "動画再生回数",
  video_upload_count: "動画本数",
};

function metricLabel(m) {
  if (METRIC_LABELS[m]) return METRIC_LABELS[m];
  return m;
}

function isLowerBetter(m) { return /rank/.test(m); }

function fmtNum(v) {
  const n = Number(v);
  if (Number.isNaN(n)) return v;
  return n.toLocaleString("ja-JP");
}

function parseCSV(text) {
  // svlabo_leaderboards.csv などUTF-8 BOM付きで保存されているファイルがあるため、
  // 先頭のBOMを除去してからパースする（除去しないと1列目のヘッダ名が「﻿period」の
  // ようになり、その列だけ参照できなくなる）。
  if (text.charCodeAt(0) === 0xFEFF) text = text.slice(1);
  const lines = text.replace(/\r/g, "").split("\n").filter(l => l.length > 0);
  const headers = lines[0].split(",");
  return lines.slice(1).map(line => {
    const cols = line.split(",");
    const row = {};
    headers.forEach((h, i) => row[h] = cols[i]);
    return row;
  });
}

// history.csv / players.csv / player_images.json をまとめて読み込む。
// 画像マニフェストが無い（scrape_player_images.pyをまだ一度も実行していない）場合も
// 致命的エラーにはせず、空のマッピングとして扱う。
//
// history には、画面で使う Xフォロワー数・YouTube登録者数の日次の値だけが入る（data/timeseries.json）。
// 以前は history.csv をそのまま読んでいたが、大半が使っていない旧データ（shadowverse-reference.com の
// 期間集計を毎日記録し直した行）で、8MB近くあったため差し替えた。行の形は history.csv と同じ
// {date, player_name, metric, period, value} にしてあるので、latestValue() などはそのまま使える。
// timeseries.json が無い場合（手元で site/ を直接開いたときなど）は history.csv を読む。
async function loadData() {
  const [playersText, history] = await Promise.all([
    fetch(PLAYERS_URL).then(r => r.ok ? r.text() : Promise.reject(new Error(`players.csv fetch failed: ${r.status}`))),
    loadHistoryRows(),
  ]);
  let images = {};
  try {
    const imgResp = await fetch(IMAGES_MANIFEST_URL);
    if (imgResp.ok) images = await imgResp.json();
  } catch (e) { /* 画像マニフェストが無くても致命的ではない */ }

  return {
    history,
    players: parseCSV(playersText),
    images,
  };
}

async function loadHistoryRows() {
  try {
    const resp = await fetch(TIMESERIES_URL);
    if (resp.ok) {
      const ts = await resp.json();
      const rows = [];
      Object.entries(ts.players || {}).forEach(([name, metrics]) => {
        Object.entries(metrics).forEach(([metric, points]) => {
          points.forEach(([date, value]) => rows.push({ date, player_name: name, metric, period: "current", value: String(value) }));
        });
      });
      return rows;
    }
  } catch (e) { /* 下の history.csv にフォールバックする */ }
  const resp = await fetch(DATA_URL);
  if (!resp.ok) throw new Error(`history.csv fetch failed: ${resp.status}`);
  return parseCSV(await resp.text());
}

// data/stream_stats.json（選手ごとの配信集計。直近30日・直近90日・取得した全期間）を読む。
// 無ければ null を返す（比較ページの配信列が「-」になるだけ）。
async function loadStreamStats() {
  try {
    const resp = await fetch(STREAM_STATS_URL);
    return resp.ok ? await resp.json() : null;
  } catch (e) {
    return null;
  }
}

// --- 空・読み込み中・エラーの表示（全ページ共通） ---
// 以前はページごとに「empty-note」「error-banner」の文言と形がばらばらだったので、ここに揃えた。
//   stateHTML("empty", "該当する選手がいません", "検索語を変えてみてください")
//   stateHTML("error", "データを読み込めませんでした", err.message)
//   stateHTML("loading")
function stateHTML(kind, title, detail) {
  if (kind === "loading") {
    return `<div class="state state--loading" role="status"><span class="state__spinner" aria-hidden="true"></span><span>${escapeAttr(title || "読み込み中")}</span></div>`;
  }
  const role = kind === "error" ? ` role="alert"` : "";
  return `<div class="state state--${kind === "error" ? "error" : "empty"}"${role}>
    <div class="state__title">${escapeAttr(title || (kind === "error" ? "データを読み込めませんでした" : "データがありません"))}</div>
    ${detail ? `<div class="state__detail">${escapeAttr(detail)}</div>` : ""}
  </div>`;
}

// データ読み込みに失敗したときのページ全体の表示
function loadErrorHTML(err) {
  return stateHTML("error", "データを読み込めませんでした",
    `時間をおいて再読み込みしてください。（${err && err.message ? err.message : err}）`);
}

// "regular_season"（レギュラーシーズン通算）や"current"（現在値）は、月ごと/隔週ごとの
// periodとは別枠の「集計済みの合算値」であり、実際の月別periodと期間が重複している
// （例: regular_seasonの値は4月後半〜7月後半の合計を既に含んでいる）。これらを他の月別
// periodと同列に並べて積み上げてしまうと二重計上になり、グラフが意味不明な形になる。
// 累積グラフは実際の月別/隔週periodだけを対象にする。
const CUMULATIVE_EXCLUDED_PERIODS = new Set(["regular_season", "current", "cumulative_to_date"]);

// 隔週などの期間ごとの値（例: stream_duration）は、そのまま折れ線にしても
// 「期間ごとにバラバラな値を単に線でつないだだけ」になり推移として意味を持たない。
// 期間を時系列順に並べて積み上げた累積値にすることで、初めて「増え続ける推移」として意味を持つ。
// 同じ期間が複数日にわたって観測される場合は、その期間の最新（最終）観測値を採用する。
function buildCumulativeSeries(history, playerName, metric) {
  const rows = history.filter(r => r.player_name === playerName && r.metric === metric && !CUMULATIVE_EXCLUDED_PERIODS.has(r.period));
  const byPeriod = {};
  rows.forEach(r => {
    if (!byPeriod[r.period] || byPeriod[r.period].date < r.date) byPeriod[r.period] = r;
  });
  // 並び順は観測日(date)ではなく、period自体の時系列キー(periodSortKey)を正とする。
  // dateは「その期間の値をいつ取得したか」でしかなく、period自体の前後関係とは無関係
  // （取得が遅れた期間があると日付ベースの並びが崩れるため）。
  const periodRows = Object.values(byPeriod).sort((a, b) => periodSortKey(a.period) - periodSortKey(b.period));

  let cumulative = 0;
  const labels = [];
  const data = [];
  periodRows.forEach(r => {
    cumulative += parseFloat(r.value) || 0;
    labels.push(r.period);
    data.push(cumulative);
  });
  return { labels, data };
}

function latestValue(history, playerName, metric) {
  const rows = history.filter(r => r.player_name === playerName && r.metric === metric);
  if (!rows.length) return null;
  rows.sort((a, b) => a.date < b.date ? 1 : -1);
  return rows[0].value;
}

// --- 直近の動きを見るための指標 ---------------------------------------------
// 「今フォロワーが何人いるか」だけでは、もともと母数が大きい選手が常に上に来るだけで
// 「最近伸びているか」が分からない。同じ理由で通算配信時間も「昔たくさん配信した人」が
// 有利になる。そこで「直近の増減」と「直近の活動量」を別指標として用意する。

const DAY_MS = 24 * 60 * 60 * 1000;
// 30日前ちょうどの観測が無い日もある（取得が落ちた日など）ので、前後この日数まで許容して
// 一番近い観測日を使う。
const DELTA_TOLERANCE_DAYS = 3;

// followers / youtube_subscribers のように毎日「現在値」を記録している指標について、
// 最新値と days 日前の値を比べる。比較対象が見つからなければ null を返す。
// 戻り値: { current, past, diff, pct, pastDate } または null
function changeOverDays(history, playerName, metric, days) {
  const rows = history.filter(r => r.player_name === playerName && r.metric === metric && r.value !== "");
  if (rows.length < 2) return null;
  rows.sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0));

  const latest = rows[rows.length - 1];
  const current = parseFloat(latest.value);
  if (!isFinite(current)) return null;

  const targetTime = new Date(latest.date).getTime() - days * DAY_MS;
  let best = null, bestGap = Infinity;
  for (const r of rows) {
    if (r.date === latest.date) continue;
    const gap = Math.abs(new Date(r.date).getTime() - targetTime);
    if (gap < bestGap) { bestGap = gap; best = r; }
  }
  if (!best || bestGap > DELTA_TOLERANCE_DAYS * DAY_MS) return null;

  const past = parseFloat(best.value);
  if (!isFinite(past)) return null;
  return {
    current,
    past,
    diff: current - past,
    pct: past ? (current / past - 1) * 100 : null,
    pastDate: best.date,
  };
}

// 直近 n 期間分の合計（配信時間など、隔週期間ごとに値が出る指標向け）。
// 1期間だけだと「たまたまその2週間配信しなかった」だけで0になり指標として不安定なので、
// 既定では2期間（およそ1ヶ月）をまとめて見る。
function recentPeriodTotal(history, playerName, metric, nPeriods) {
  nPeriods = nPeriods || 2;
  const rows = history.filter(r =>
    r.player_name === playerName && r.metric === metric && !CUMULATIVE_EXCLUDED_PERIODS.has(r.period));
  if (!rows.length) return null;

  // 同じperiodが複数日観測されている場合は、一番新しい観測日の値を採用する
  const byPeriod = {};
  rows.forEach(r => {
    if (!byPeriod[r.period] || byPeriod[r.period].date < r.date) byPeriod[r.period] = r;
  });
  const ordered = Object.values(byPeriod).sort((a, b) => periodSortKey(b.period) - periodSortKey(a.period));
  const use = ordered.slice(0, nPeriods);
  if (!use.length) return null;
  return use.reduce((sum, r) => sum + (parseFloat(r.value) || 0), 0);
}

// 増減を「+606 (+5.9%)」の形にする。実数と率の両方を出すのは、実数だけだと母数の大きい
// 選手が常に上位になり、率だけだと母数の小さい選手が跳ねるため。
function formatChange(change, unit) {
  if (!change) return "-";
  const sign = change.diff > 0 ? "+" : "";
  const cls = change.diff > 0 ? "change-up" : change.diff < 0 ? "change-down" : "change-flat";
  const pct = change.pct == null ? "" :
    `<span class="change-pct">(${change.pct > 0 ? "+" : ""}${change.pct.toFixed(1)}%)</span>`;
  return `<span class="${cls}">${sign}${fmtNum(Math.round(change.diff))}${unit || ""}</span> ${pct}`;
}

// 配信のリンク先と再生数の表示（2026-11-30〜）。YouTube 以外に、Twitch（再生数は換算値）と
// Bilibili（ライブ配信の録画。過去の配信の視聴者数が公開されていないため、2026-12-28 から録画の再生数を再生数とする）の配信が入る。
const STREAM_PLATFORM_LABEL = { youtube: "YouTube", twitch: "Twitch", bilibili: "Bilibili" };
function streamUrl(s) {
  return s.url || `https://www.youtube.com/watch?v=${encodeURIComponent(s.video_id)}`;
}
function streamViewsText(s) {
  return s.view_count == null ? "-" : fmtNum(s.view_count) + (s.view_est ? "※" : "");
}
const STREAM_EST_NOTE = "※はTwitchの配信です。Twitchには配信ごとの再生数が無いため、TwitchTrackerの平均同接と配信時間を、YouTubeの配信から求めた式に当てはめて再生数に換算しています。";

// HTML属性値として安全に埋め込むためのエスケープ（ダブルクォート・タグ壊れ対策）。
function escapeAttr(s) {
  return String(s == null ? "" : s)
    .replace(/&/g, "&amp;")
    .replace(/"/g, "&quot;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

// 選手アバターのHTMLを返す。写真があれば<img>、無い/読み込み失敗時は
// チームカラーの四角にイニシャルを表示するフォールバックに切り替える。
// 以前はonerror属性の中にHTML文字列（ダブルクォート込み）をそのまま埋め込んでいたため、
// 属性がそこで途切れてページ上に壊れたマークアップの断片（["> のような文字列）が
// そのまま表示されてしまう不具合があった。data属性+共通関数呼び出しの形にして回避する。
function avatarFallbackHTML(player, size) {
  const color = TEAM_COLORS[player.team_tag] || "#888";
  const initial = (player.player_name || "?").trim().charAt(0);
  return `<div class="avatar-fallback" style="width:${size}px;height:${size}px;background:${color};font-size:${Math.round(size * 0.42)}px;">${escapeAttr(initial)}</div>`;
}

function avatarHTML(player, images, size) {
  const path = images[player.player_name];
  if (!path) return avatarFallbackHTML(player, size);
  return `<img class="avatar" src="${escapeAttr(path)}" width="${size}" height="${size}" alt="${escapeAttr(player.player_name)}"
    data-fallback-name="${escapeAttr(player.player_name)}" data-fallback-team="${escapeAttr(player.team_tag)}" data-fallback-size="${size}"
    onerror="handleAvatarError(this)">`;
}

// avatarHTML()のimgタグが読み込み失敗した時に呼ばれる（onerrorから参照するのでグローバルに置く）。
function handleAvatarError(imgEl) {
  const size = imgEl.getAttribute("data-fallback-size");
  const player = { player_name: imgEl.getAttribute("data-fallback-name"), team_tag: imgEl.getAttribute("data-fallback-team") };
  imgEl.outerHTML = avatarFallbackHTML(player, size);
}

// チームの略称テキストだけの色付きバッジ（チームロゴ画像が無い場合のフォールバック用）。
function teamBadgeHTML(teamTag) {
  const color = TEAM_COLORS[teamTag] || "#888";
  return `<span class="team-badge" style="background:${color}">${teamTag || "?"}</span>`;
}

// 提供された各チームの公式ロゴ画像ファイル名（site/images/teams/ 配下）。
const TEAM_LOGO_FILES = {
  CR: "cr.png", ZETA: "zeta.png", DFM: "dfm.png", VRL: "vrl.png",
  MRG: "mrg.png", RC: "rc.png", RDL: "rdl.png", LVH: "lvh.png",
};

// チームロゴ画像を表示する。対戦相手が不明("?"など)でロゴが無い場合は
// 従来の色付きテキストバッジにフォールバックする。
function teamLogoHTML(teamTag, size) {
  size = size || 28;
  const file = TEAM_LOGO_FILES[teamTag];
  if (!file) return teamBadgeHTML(teamTag);
  return `<img class="team-logo" src="images/teams/${file}" width="${size}" height="${size}" alt="${escapeAttr(teamTag)}" title="${escapeAttr(teamTag)}">`;
}

// svlabo.jp側の外部チーム表記 → 自チームの内部team_tagへの逆変換
// （scripts/common.pyのTEAM_TAG_ALIASES、自チーム→外部の逆）。
// beyond.html（ランクマッチの全ユーザーリーダーボード）で、自チーム所属選手の行を
// 自チームのロゴで表示するために使う。該当が無い（他チーム・無所属）タグはそのまま返す。
const REVERSE_TEAM_TAG_ALIASES = { RID: "RDL", VL: "VRL" };
function resolveTeamTag(tag) { return REVERSE_TEAM_TAG_ALIASES[tag] || tag; }

// svlabo.jpの「TAG｜名前」表記のTAG部分は、そのユーザーが自分で名乗っている
// 個人の識別用タグであって、PS公式チームとは無関係のケースがほとんど（あいむ、iDeal等）。
// players.csvで実際にチーム所属が確認できている選手（PS8チーム＋合宿組）以外は
// 「チームらしきバッジ」を表示しないようにするための許可リスト。
const KNOWN_TEAM_TAGS = new Set([...Object.keys(TEAM_LOGO_FILES), "合宿組"]);
function isKnownTeamTag(tag) { return !!tag && KNOWN_TEAM_TAGS.has(tag); }

// data/match_results.csv を読み込む（存在しない/まだ試合が無い場合は空配列を返す）。
async function loadMatches() {
  try {
    const resp = await fetch(MATCHES_URL);
    if (!resp.ok) return [];
    return parseCSV(await resp.text());
  } catch (e) {
    return [];
  }
}

// 選手の通算成績（勝数・敗数・勝率・獲得ポイント）を試合結果の配列から集計する。
function summarizeMatches(matches, playerName) {
  const rows = matches.filter(m => m.player_name === playerName);
  const wins = rows.filter(r => r.result === "WIN").length;
  const losses = rows.filter(r => r.result === "LOSE").length;
  const points = rows.reduce((sum, r) => sum + (parseFloat(r.point) || 0), 0);
  return { played: rows.length, wins, losses, points, winRate: rows.length ? wins / rows.length : null };
}

// data/svlabo_leaderboards.csv（svlabo.jpから一括取得したランクマッチ全ユーザー分の
// period × class 別リーダーボード）を読み込む。取得できない場合は空配列を返す。
async function loadSvlaboLeaderboard() {
  try {
    const resp = await fetch(SVLABO_URL);
    if (!resp.ok) return [];
    return parseCSV(await resp.text());
  } catch (e) {
    return [];
  }
}

// 選手ごとに「ランクマッチ順位がthreshold位以内だった回数」を数える。
// 1人の選手が複数の期間・複数のクラスでtop100入りしていれば、その分だけ加算される
// （＝「通算で何回入賞級の順位を取ったか」を表す回数ランキング）。
// キーは正規化した名前にしておき、crCountForPlayer()側でエイリアス+正規化を通して引く。
function crTopNCounts(leaderboard, threshold) {
  const counts = {};
  leaderboard.forEach(r => {
    const rank = parseInt(r.rank, 10);
    if (!Number.isNaN(rank) && rank <= threshold) {
      const key = normalizeName(r.player_name);
      counts[key] = (counts[key] || 0) + 1;
    }
  });
  return counts;
}

// crTopNCounts()は「クラスごとの生のrank列」を見ているが、こちらは各期間について
// 7クラス分のリーダーボードを1つにmergeしてから（beyond.htmlの「全クラス合算」と同じ、
// クラスごとのエントリをそのまま合わせるだけで選手単位に集約はしない）順位を振り直し、
// その順位がthreshold位以内だった回数を数える（＝「全クラス合算で見た時に何回入賞級
// だったか」を表す回数ランキング）。1人の選手が同じ期間内で複数クラス分TOP入りしていれば、
// その分だけ複数回カウントされる（選手単位に丸めてしまうと本来カウントされるべき
// 2つ目以降のクラスの実績が消えてしまうため）。
// 表示件数を絞るbeyond.html側とは違い、ここでは母集団を絞らずに全員分の順位を振ってから数える
// （TOP100の回数を数えたいのに母集団を100人に絞ると、同着の関係で取りこぼす恐れがあるため）。
function crAllClassTopNCounts(leaderboard, threshold) {
  const counts = {};
  const byPeriod = {};
  leaderboard.forEach(r => {
    if (!byPeriod[r.period]) byPeriod[r.period] = [];
    byPeriod[r.period].push({ player_name: r.player_name, rating: parseFloat(r.rating) || 0 });
  });
  Object.values(byPeriod).forEach(entries => {
    const list = entries.slice().sort((a, b) => b.rating - a.rating);
    assignCompetitionRanks(list, x => x.rating);
    list.forEach(x => {
      if (x.rank <= threshold) {
        const key = normalizeName(x.player_name);
        counts[key] = (counts[key] || 0) + 1;
      }
    });
  });
  return counts;
}

// players.csv側の選手オブジェクトから、crTopNCounts()の結果を引く。
// 本人の名前と NAME_ALIASES の別名の回数を合計する
// 正規化して引く（全角/半角スペース・大文字小文字のゆれは自動で吸収される）。
function crCountForPlayer(counts, player) {
  return svlaboNameKeys(player).reduce((sum, key) => sum + (counts[key] || 0), 0);
}

function crTopNLabel(threshold) {
  return `CR順位 TOP${threshold}入り回数`;
}

function crAllClassTopNLabel(threshold) {
  return `全クラス${threshold}位以内 回数`;
}

// players.csv側の選手を「正規化した名前 → 選手オブジェクト」の辞書にしておく。
// beyond.html（svlabo_leaderboards.csvの全ユーザーリーダーボード）で、そこに載っている
// 選手がPS出場選手かどうかを判定し、該当すればplayer.htmlへのリンクにするために使う。
// NAME_ALIASESを経由するので表記ゆれ（Chappy/Chappy_ttv等）も吸収される。
function buildPlayerLookup(players) {
  const map = {};
  players.forEach(p => {
    svlaboNameKeys(p).forEach(key => { map[key] = p; });
  });
  return map;
}
function lookupPlayer(playerLookup, rawName) {
  return playerLookup[normalizeName(rawName)] || null;
}

// 選手ごとの「ランクマッチ最高順位（全期間・全クラス通じての最良値）」を
// data/svlabo_leaderboards.csv（全ユーザー分を一括取得したもの）から求める。
// 以前はhistory.csvのcr_best_rank_overallを見ていたが、これは手動scrape_svlabo.pyを
// 実行した選手にしか値が入らず、Atom以外ほぼ空という状態になっていた。
// svlabo_leaderboards.csvは全選手分が揃っているので、こちらを正とする。
function crBestRankForPlayer(leaderboard, player) {
  const keys = new Set(svlaboNameKeys(player));
  let best = null;
  leaderboard.forEach(r => {
    if (!keys.has(normalizeName(r.player_name))) return;
    const rank = parseInt(r.rank, 10);
    if (!Number.isNaN(rank) && (best === null || rank < best)) best = rank;
  });
  return best;
}

// data/battle_details.csv（svlabo.jpの「N節 試合詳細結果＆配信時間指定URL」記事から手動で
// 取り込んだ、節ごとの試合詳細。使用/未使用クラスの内訳と配信URL(タイムスタンプ付き)を持つ）
// を読み込む。無ければ空配列を返す。
async function loadBattleDetails() {
  try {
    const resp = await fetch(BATTLE_DETAILS_URL);
    if (!resp.ok) return [];
    return parseCSV(await resp.text());
  } catch (e) {
    return [];
  }
}

// そのバトルでチームが登録していたクラスの一覧（class1_pool等、"|"区切り）を、
// 実際に使ったクラス(usedName)だけ通常表示・それ以外は減光したアイコン列として描画する。
// 「対戦に使用していないクラスも載せてほしいが、わかりやすい形に」という要望に対応するため、
// 使ったクラスと使わなかったクラスを同じ並びの中で視覚的に区別する形にしている。
function classPoolHTML(poolStr, usedName, size) {
  size = size || 18;
  const classes = (poolStr || "").split("|").filter(Boolean);
  if (!classes.length) return "";
  return `<span class="class-pool">${classes.map(c => {
    const isUsed = c === usedName;
    return `<span class="${isUsed ? "used" : "unused"}" title="${escapeAttr(c)}${isUsed ? "（使用）" : "（未使用）"}">${classIconHTML(c, size)}</span>`;
  }).join("")}</span>`;
}

// match_results.csv（ps.shadowverse-wb.com由来、roundは日時文字列）と
// battle_details.csv（svlabo.jp由来、section/half/round_no/battle_no単位）は採番方式が
// 別々で共通のキーが無いため、「対戦したチームの組み合わせ + 選手名」で突き合わせる。
// 現状の投入データでは各(team1,team2)の組み合わせは節をまたいで重複しないため、この
// キーだけでも一意に特定できている（将来、同じ2チームが複数節で再度当たった場合は
// 突き合わせがあいまいになる可能性がある。その場合はround/日付も使った突き合わせに拡張が必要）。
// 見つかった場合、その選手側のクラスpool・使用クラス・配信URLを返す。見つからなければnull。
// 節（section）も一致させる。2回戦総当たりなので同じ対戦カード・同じ選手の組み合わせが
// 2回出てくる（第1節と第8節など）。以前は節を見ておらず、第8節以降の行に第1〜4節の
// 使用クラス・配信リンクを出していた（2026-11-17 修正）。
function findBattleDetail(battleDetails, teamTag, playerName, opponentTeamTag, section) {
  for (const b of battleDetails) {
    if (section && b.section !== String(section)) continue;
    if (b.team1 === teamTag && b.team2 === opponentTeamTag && b.player1 === playerName) {
      return { pool: b.class1_pool, used: b.class1_used, video_url: b.video_url, section: b.section };
    }
    if (b.team2 === teamTag && b.team1 === opponentTeamTag && b.player2 === playerName) {
      return { pool: b.class2_pool, used: b.class2_used, video_url: b.video_url, section: b.section };
    }
  }
  return null;
}

// data/result.json を読み込む（手動更新される公式チーム順位。無ければnullを返す）。
async function loadResultJson() {
  try {
    const resp = await fetch(RESULT_JSON_URL);
    if (!resp.ok) return null;
    return await resp.json();
  } catch (e) {
    return null;
  }
}

// data/schedule.csv（公式サイトから毎日取得しているシーズン全体の日程）を読み込む。
// 取得できない場合は空配列を返す（日程表示だけが出なくなり、他の機能には影響しない）。
async function loadSchedule() {
  try {
    const resp = await fetch(SCHEDULE_URL);
    if (!resp.ok) return [];
    return parseCSV(await resp.text());
  } catch (e) {
    return [];
  }
}

// 「次の節」＝まだ消化していない試合が残っている一番小さい節。
// 節の中で前半戦だけ終わって後半戦が未消化、という状態もあるので、
// 「節単位でまだ終わっていないもの」を次の節として扱う（その節の中で消化済みの試合も一緒に返す）。
// 全部消化済みなら null を返す。
function findNextSection(schedule) {
  const unplayed = schedule.filter(r => !r.score1);
  if (!unplayed.length) return null;
  const section = Math.min(...unplayed.map(r => Number(r.section)));
  const rows = schedule.filter(r => Number(r.section) === section)
    .slice()
    .sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0)
      || (Number(a.round_no) - Number(b.round_no)));

  // 同じ日に複数ROUNDあるので、開催日ごとにまとめる
  const days = [];
  rows.forEach(r => {
    let d = days.find(x => x.date === r.date && x.half === r.half);
    if (!d) {
      d = { date: r.date, weekday: r.weekday, time: r.time, half: r.half, rounds: [] };
      days.push(d);
    }
    d.rounds.push(r);
  });
  return { section, days };
}

// "2026-09-09" -> "9/9"
function shortDate(iso) {
  const m = String(iso || "").match(/^\d{4}-(\d{2})-(\d{2})$/);
  return m ? `${Number(m[1])}/${Number(m[2])}` : (iso || "");
}

const WEEKDAY_JA = { SUN: "日", MON: "月", TUE: "火", WED: "水", THU: "木", FRI: "金", SAT: "土" };
function weekdayJa(wd) { return WEEKDAY_JA[wd] || wd || ""; }

// 順位付けされた配列に対して「同着」を考慮した順位を各要素の.rank に付与する。
// 例: 2位が2チーム同着なら両方rank=2、その次のチームはrank=4になる（一般的な競技の順位付け方）。
// list はソート済み（比較に使うキーが同じ値の要素は必ず連続している）前提。
function assignCompetitionRanks(list, keyFn) {
  let rank = 0, prevKey = null;
  list.forEach((item, i) => {
    const key = keyFn(item);
    if (prevKey === null || key !== prevKey) {
      rank = i + 1; // これまでに数えた要素数+1 = 同着を挟んだ正しい順位
      prevKey = key;
    }
    item.rank = rank;
  });
}

// チーム順位の並び順。公式のチームランキングと同じ優先順位で比較する。
//   1. ROUND WIN   … 試合(ROUND)単位の勝ち数
//   2. BP DIFF     … バトル単位の得失差
//   3. BATTLE POINT… バトル単位の勝ち数の累計
//
// 節の前半だけ終わっている時期は消化試合数がチーム間で揃わない（5試合消化と4試合消化が混在する）。
// BATTLE POINTは試合を消化するほど増えるだけの累計値なので、これを最優先にすると
// 「単に多く試合をしただけのチーム」が上に来てしまう。最終的には全チーム14試合を戦うので、
// 途中経過は累計ポイントではなく勝ち数を主軸に見る、というのが公式の扱い。
// （以前はBATTLE POINTを最優先にしていたため、公式の順位と食い違っていた）
function compareTeamStandings(a, b) {
  return b.wins - a.wins || b.diff - a.diff || b.points - a.points;
}
function teamStandingRankKey(t) { return `${t.wins}|${t.diff}|${t.points}`; }

// 8チームを「現在の順位」で並べる。
// 優先順位:
//   1. data/result.json に実データがあればそれを使う（手動更新される公式の勝敗・得失差・獲得ポイント）
//   2. まだ入力されていない場合は match_results.csv から自動集計した値にフォールバックする
//      （各選手の獲得ポイント[point]をチーム単位で合算。公式の対戦カードの点数と一致する値なので
//      近似として妥当）
// まだ試合が無い場合はplayers.csv記載順のまま返す。
function computeTeamStandings(players, matches, resultJson) {
  const teams = {};
  players.forEach(p => {
    if (!teams[p.team_tag]) teams[p.team_tag] = { team_tag: p.team_tag, team_name: p.team_name, players: [], points: 0, wins: 0, losses: 0, diff: 0 };
    teams[p.team_tag].players.push(p);
  });

  const resultTeams = resultJson && Array.isArray(resultJson.teams) ? resultJson.teams : [];
  const resultHasData = resultTeams.some(t => (t.win || 0) + (t.lose || 0) > 0);

  if (resultHasData) {
    resultTeams.forEach(t => {
      const tag = RESULT_ID_TO_TAG[t.id];
      if (!tag || !teams[tag]) return;
      teams[tag].points = t.battlepoint || 0;
      teams[tag].wins = t.win || 0;
      teams[tag].losses = t.lose || 0;
      teams[tag].diff = t.diff || 0;
    });
    const list = Object.values(teams);
    list.sort(compareTeamStandings);
    // 勝ち数・得失差・獲得ポイントが全て同じチームは同着として同じ順位にする（公式の見せ方に合わせる。
    // 例: 2位が2チームなら両方2位、次のチームは3位ではなく4位になる）。
    assignCompetitionRanks(list, teamStandingRankKey);
    return { list, source: "result.json" };
  }

  // match_results.csvは「選手1人・個人戦1バトル」単位の行なので、そのままteam_tagごとに
  // win/loseを数えると「チームの試合単位の勝敗（2-0, 1-1など）」ではなく「個人戦バトルの
  // 勝敗数の合計」になってしまう（1つのチーム戦は複数バトルのベストオブなので数が水増しされる）。
  // round + 対戦カード（自チームと相手チームの組）でグルーピングして、チーム試合1つごとに
  // どちらが勝ったか（個人戦バトルを多く取った方）を判定し、そのチーム試合単位でwin/loseを数える。
  // battlepoint（points）はこれまで通り個人戦バトルの獲得数の合計（＝公式スコア表記と一致）。
  const cardMap = {}; // key: round + "|" + [tagA,tagB].sort().join("-")  -> { round, tagPoints: {tag: sum} }
  matches.forEach(m => {
    const t = teams[m.team_tag];
    if (!t) return;
    t.points += parseFloat(m.point) || 0;

    const oppTag = m.opponent_team_tag;
    if (!oppTag || oppTag === "?" || !teams[oppTag]) return; // 対戦相手が特定できない行は試合単位の勝敗集計からは除外
    // 1ROUNDを一意に指すキー。section/half/round_no が入るようになったのでそれを使う
    // （以前はround＝試合日だけだったので、同じ日に同じカードが複数ある構成に弱かった）。
    const roundKey = [m.section, m.half, m.round_no].join("/");
    const pairKey = roundKey + "|" + [m.team_tag, oppTag].sort().join("-");
    if (!cardMap[pairKey]) cardMap[pairKey] = {};
    cardMap[pairKey][m.team_tag] = (cardMap[pairKey][m.team_tag] || 0) + (parseFloat(m.point) || 0);
  });

  Object.values(cardMap).forEach(tagPoints => {
    const tags = Object.keys(tagPoints);
    if (tags.length !== 2) return; // 想定外（相手不明の行が混ざっている等）はスキップ
    const [tagA, tagB] = tags;
    if (tagPoints[tagA] === tagPoints[tagB]) return; // 引き分けは想定していないのでスキップ
    const winner = tagPoints[tagA] > tagPoints[tagB] ? tagA : tagB;
    const loser = winner === tagA ? tagB : tagA;
    if (teams[winner]) teams[winner].wins++;
    if (teams[loser]) teams[loser].losses++;
    // result.json側のdiff（得失差の累計。例: 3-1で勝ったら+2）と同じ考え方で、
    // フォールバック側でも試合単位の得失差を積み上げる（以前はここが未実装で、
    // result.jsonが未入力の間はW/L DIFF列が常に0のままになっていた）。
    const diff = Math.abs(tagPoints[tagA] - tagPoints[tagB]);
    if (teams[winner]) teams[winner].diff += diff;
    if (teams[loser]) teams[loser].diff -= diff;
  });

  const list = Object.values(teams);
  const hasMatches = matches.length > 0;
  if (hasMatches) {
    list.sort(compareTeamStandings);
    assignCompetitionRanks(list, teamStandingRankKey);
  }
  return { list, source: hasMatches ? "match_results.csv" : "none" };
}

// --- グラフの出来事（2026-12-23〜。比較ページと選手詳細のグラフで使う） ---
// data/chart_events.json（scripts/build_site_data.py が作る）から、選んだ選手に関係する出来事だけを
// グラフの下端に小さな印で出し、印にカーソルを合わせる（スマホは触る）と中身を出す。
//   プレミアシリーズの試合: 選んだ選手のチームの試合と、選んだ選手のバトルの勝敗
//   配信: 選んだ選手の、表示中の期間で再生数が多かった上位3本（選手全員を選んでいれば全体の上位3本）
//   大会・イベント・ゲスト出演: 選んだ選手が出たもの
let chartEvents = null;
const EVENT_COLORS = { ps: "#00463c", stream: "#d97706", event: "#2563eb" };
const EVENT_LABELS = { ps: "公式戦", stream: "配信", event: "大会・出演" };
async function loadChartEvents() {
  if (chartEvents) return chartEvents;
  try {
    const r = await fetch("data/chart_events.json");
    chartEvents = r.ok ? (await r.json()).events || [] : [];
  } catch (e) { chartEvents = []; }
  return chartEvents;
}
function escapeText(v) {
  return String(v ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
// 表示中の日付（labels）に、出来事を割り当てる。データの無い日の出来事は、次にデータのある日に付ける
function eventsForChart(labels, names, allPlayers) {
  if (!chartEvents || !labels.length) return [];
  const sel = new Set(names);
  const teams = new Set(allPlayers.filter(p => sel.has(p.player_name)).map(p => p.team_tag));
  const first = labels[0], last = labels[labels.length - 1];
  const inRange = e => e.date >= first && e.date <= last;
  const picked = [];
  chartEvents.filter(inRange).forEach(e => {
    if (e.type === "ps") {
      const matches = e.matches.filter(m => teams.has(m.t1) || teams.has(m.t2));
      const battles = Object.entries(e.battles || {}).filter(([n]) => sel.has(n));
      if (matches.length || battles.length) picked.push({ ...e, matches, battles });
    } else if (e.type === "event") {
      const who = e.players.filter(n => sel.has(n));
      if (who.length) picked.push({ ...e, who });
    }
  });
  chartEvents.filter(e => e.type === "stream" && inRange(e) && sel.has(e.player))
    .sort((a, b) => b.views - a.views).slice(0, 3)
    .forEach((e, i) => picked.push({ ...e, rank: i + 1 }));
  const byIdx = new Map();
  picked.forEach(e => {
    let idx = labels.findIndex(l => l >= e.date);
    if (idx < 0) return;
    if (!byIdx.has(idx)) byIdx.set(idx, []);
    byIdx.get(idx).push(e);
  });
  return [...byIdx.entries()].map(([idx, list]) => ({ idx, list: list.sort((a, b) => ["ps", "event", "stream"].indexOf(a.type) - ["ps", "event", "stream"].indexOf(b.type)) }));
}
function eventHTML(e) {
  const head = `<div style="font-weight:700;color:${EVENT_COLORS[e.type]};margin-top:6px">${escapeText(e.date.slice(5).replace("-", "/"))} ${escapeText(e.type === "stream" ? `再生数 ${e.rank}位の配信` : e.type === "event" ? e.kind : e.title)}</div>`;
  if (e.type === "ps") {
    const m = e.matches.map(x => `<div>${escapeText(x.t1)} ${x.s1}-${x.s2} ${escapeText(x.t2)}</div>`).join("");
    const b = e.battles.length ? `<div style="color:#6b7280">${e.battles.map(([n, wl]) => `${escapeText(n)} ${wl[0]}勝${wl[1]}敗`).join("、")}</div>` : "";
    return head + m + b;
  }
  if (e.type === "stream") {
    return head + `<div>${escapeText(e.player)}　${e.views.toLocaleString()}回${e.est ? "（換算）" : ""}</div><div style="color:#6b7280">${escapeText(e.title.length > 40 ? e.title.slice(0, 40) + "…" : e.title)}</div>`;
  }
  return head + `<div>${escapeText(e.title)}</div><div style="color:#6b7280">${e.who.map(n => escapeText(n) + (e.roles && e.roles[n] ? `（${escapeText(e.roles[n])}）` : "")).join("、")}</div>`;
}
const eventMarkerPlugin = {
  id: "eventMarkers",
  afterDraw(c) {
    const evs = c.$events || [];
    if (!evs.length) return;
    const { ctx, chartArea, scales } = c;
    ctx.save();
    evs.forEach(g => {
      const x = scales.x.getPixelForValue(g.idx);
      if (x < chartArea.left - 1 || x > chartArea.right + 1) return;
      if (c.$hoverEvent === g) {
        ctx.strokeStyle = "#9ca3af"; ctx.setLineDash([4, 4]); ctx.lineWidth = 1;
        ctx.beginPath(); ctx.moveTo(x, chartArea.top); ctx.lineTo(x, chartArea.bottom); ctx.stroke(); ctx.setLineDash([]);
      }
      const types = [...new Set(g.list.map(e => e.type))];
      types.forEach((t, i) => {
        const y = chartArea.bottom - 6 - i * 9;
        ctx.fillStyle = EVENT_COLORS[t];
        ctx.beginPath(); ctx.moveTo(x, y - 4); ctx.lineTo(x + 4, y); ctx.lineTo(x, y + 4); ctx.lineTo(x - 4, y); ctx.closePath(); ctx.fill();
      });
    });
    ctx.restore();
  },
};
// 印の近く（グラフの下端の帯）にカーソルがあるときだけ出す。折れ線の値のツールチップとは場所で分ける
function bindEventHover(c, wrap) {
  const tip = document.createElement("div");
  tip.className = "event-tip";
  tip.style.cssText = "position:absolute;display:none;z-index:5;max-width:300px;background:#fff;border:1px solid #d1d5db;border-radius:8px;padding:4px 10px 8px;font-size:12px;line-height:1.5;box-shadow:0 4px 12px rgba(0,0,0,.08);pointer-events:none;";
  wrap.style.position = "relative";
  wrap.appendChild(tip);
  const find = ev => {
    const rect = c.canvas.getBoundingClientRect();
    const mx = ev.clientX - rect.left, my = ev.clientY - rect.top, a = c.chartArea;
    if (my < a.bottom - 40 || my > a.bottom + 8) return null;
    let best = null, bd = 9;
    (c.$events || []).forEach(g => { const d = Math.abs(c.scales.x.getPixelForValue(g.idx) - mx); if (d < bd) { bd = d; best = g; } });
    return best;
  };
  const show = ev => {
    const g = find(ev);
    if (g !== c.$hoverEvent) { c.$hoverEvent = g; c.draw(); }
    if (!g) { tip.style.display = "none"; return; }
    tip.innerHTML = g.list.map(eventHTML).join("");
    tip.style.display = "block";
    const x = c.scales.x.getPixelForValue(g.idx) + c.canvas.offsetLeft;
    const w = tip.offsetWidth, W = wrap.clientWidth;
    tip.style.left = `${Math.max(4, Math.min(W - w - 4, x - w / 2))}px`;
    tip.style.top = `${c.canvas.offsetTop + c.chartArea.bottom - 44 - tip.offsetHeight}px`;
  };
  c.canvas.addEventListener("pointermove", show);
  c.canvas.addEventListener("pointerdown", show);
  c.canvas.addEventListener("pointerleave", () => { tip.style.display = "none"; if (c.$hoverEvent) { c.$hoverEvent = null; c.draw(); } });
}

// ===== チームを脱退した選手（2026-12-25〜） =====
// 選手は消さずに残し、名前の横に「脱退」を付けて行を薄くする（利用者の指示）。
// 選手名のリンク（player.html?name=...）を見つけて印を付けるので、各ページの描画のしかたは変えなくてよい。
// 選手が1人だけの行（ランキングの行など）は行ごと薄くし、対戦の行のように2人以上いる行は名前の横の印だけにする
const DEPARTED_PLAYERS = {
  Winter: { team: "CR", team_name: "Crazy Raccoon", date: "2026-12-25", url: "https://x.com/crazyraccoon406/status/2136295897013334300" },
};
function isDeparted(name) { return Object.prototype.hasOwnProperty.call(DEPARTED_PLAYERS, name); }
function departedNoticeHTML(name) {
  const d = DEPARTED_PLAYERS[name];
  if (!d) return "";
  const [y, m, day] = d.date.split("-").map(Number);
  return `<p class="departed-notice">${y}年${m}月${day}日に ${d.team_name} を脱退しました。記録はそのまま残しています。<a href="${d.url}" target="_blank" rel="noopener">チームの発表</a></p>`;
}
function markDeparted(root) {
  if (!Object.keys(DEPARTED_PLAYERS).length) return;
  const nameOf = a => {
    const h = a.getAttribute("href") || "";
    const i = h.indexOf("player.html?name=");
    if (i < 0) return null;
    try { return decodeURIComponent(h.slice(i + 17).split(/[#&]/)[0]); } catch (e) { return null; }
  };
  (root || document).querySelectorAll('a[href*="player.html?name="]').forEach(a => {
    if (a.dataset.departedChecked || a instanceof SVGElement) return;
    a.dataset.departedChecked = "1";
    const name = nameOf(a);
    if (!name || !isDeparted(name)) return;
    a.classList.add("departed-name");
    // 名前のリンクにだけ印を付ける（「〇〇の選手詳細」のような文のリンクには付けない）
    if (a.textContent.trim().endsWith(name)) a.insertAdjacentHTML("beforeend", '<span class="departed-tag">脱退</span>');
    if (a.classList.contains("player-card") || a.classList.contains("roster__item")) {
      a.classList.add("departed");
      const nm = a.querySelector(".name");  // 選手一覧のカードは、名前の欄の横に印を付ける
      if (nm && !nm.querySelector(".departed-tag")) nm.insertAdjacentHTML("beforeend", '<span class="departed-tag">脱退</span>');
      return;
    }
    const tr = a.closest("tr");
    if (tr && new Set([...tr.querySelectorAll('a[href*="player.html?name="]')].map(nameOf)).size === 1) tr.classList.add("departed-row");
  });
  (root || document).querySelectorAll("option").forEach(o => {
    if (o.dataset.departedChecked || !isDeparted(o.value)) return;
    o.dataset.departedChecked = "1";
    const tx = o.textContent.trim();
    // 「Winter（Crazy Raccoon）」のような選択肢は「Winter（Crazy Raccoon・脱退）」にする
    if (tx === o.value) o.textContent = `${tx}（脱退）`;
    else if (tx.startsWith(o.value) && tx.endsWith("）")) o.textContent = `${tx.slice(0, -1)}・脱退）`;
  });
}
if (typeof document !== "undefined" && typeof MutationObserver !== "undefined") {
  let queued = false;
  const run = () => { queued = false; markDeparted(document); };
  const start = () => {
    run();
    new MutationObserver(() => { if (!queued) { queued = true; requestAnimationFrame(run); } }).observe(document.body, { childList: true, subtree: true });
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
}
