// 選手詳細（player.html）の「配信分析」。data/streams.json（scrape_streams.py が YouTube の
// ライブアーカイブを1本ずつ取ったもの）から、配信頻度・配信時間・再生数・タイトルの傾向を出す。
// 2026-11-30 から Twitch（TwitchTracker から取り込んだ配信。再生数は換算値）と Bilibili（ライブ配信の録画。
// 再生数は無し）の配信も入る（scripts/other_streams.py）。メンバー限定・非公開の YouTube 配信は含まない。

const STREAMS_URL = "data/streams.json";
// 期間の選択肢。初期表示は「2026年6月〜」。「全期間」の表示名には、その選手の取得できている
// 最古の配信の年月を付ける（renderStreamAnalysis() で「全期間（2025年6月〜）」の形にする）。
const STREAM_SINCE_2026_06 = "2026-06-01T00:00:00+09:00";
const STREAM_PERIODS = [
  { id: "30", label: "直近30日", days: 30 },
  { id: "90", label: "直近90日", days: 90 },
  { id: "since202606", label: "2026年6月〜", since: STREAM_SINCE_2026_06 },
  { id: "all", label: "全期間", days: null },
];
const STREAM_DEFAULT_PERIOD = "since202606";
const WEEKDAYS_JA = ["日", "月", "火", "水", "木", "金", "土"];

// タイトルから拾うキーワード。表示名と、タイトルに含まれるかを判定する正規表現の組。
// クラス名と、配信の種類を表す言葉（シャドバ配信でよく使われるもの）を並べている。
const STREAM_KEYWORDS = [
  ["エルフ", /エルフ/], ["ロイヤル", /ロイヤル/], ["ウィッチ", /ウィッチ/], ["ドラゴン", /ドラゴン/],
  ["ナイトメア", /ナイトメア/], ["ビショップ", /ビショップ/], ["ネメシス", /ネメシス/],
  ["ランクマッチ", /ランクマ/], ["PS関連", /PS|プレミア/], ["大会", /大会|カップ|杯|CUP|Cup/],
  ["グランプリ", /グランプリ/], ["2Pick", /2\s*pick|２\s*pick|2ピック/i], ["BEYOND", /beyond|ビヨンド/i],
  ["ミラー・同時視聴", /ミラー|同時視聴|ウォッチパーティ/], ["観戦", /観戦/],
  ["練習・研究", /練習|研究|検証/], ["新カード", /新カード|カード評価|新弾/],
  ["ルームマッチ", /ルムマ|ルームマッチ/], ["視聴者参加", /参加型|視聴者参加/], ["コラボ", /コラボ|w\/|with/i],
  ["雑談", /雑談/], ["朝", /朝活|朝/], ["深夜", /深夜/],
];

// 選手1人分の配信を読む。公開時は scripts/build_site_data.py が作る data/streams/{チャンネルID}.json
// （1人分だけ、数十KB）を読み、無ければ全選手分の data/streams.json（約1.8MB）から絞り込む。
// 選手の配信チャンネル（streams/{id}.json の id）。YouTube はチャンネルID、Twitch は twitch_{ログイン名}、
// Bilibili は bilibili_{ユーザーID}（scripts/build_site_data.py と同じ名前の付け方）。
function streamChannelIds(player) {
  const ids = [];
  const yt = String(player && player.youtube_url || "").match(/\/channel\/([A-Za-z0-9_-]+)/);
  if (yt) ids.push({ id: yt[1], youtube: true });
  const tw = String(player && player.twitch_url || "").match(/twitch\.tv\/([A-Za-z0-9_]+)/);
  if (tw) ids.push({ id: `twitch_${tw[1].toLowerCase()}` });
  const bb = String(player && player.bilibili_url || "").match(/space\.bilibili\.com\/(\d+)/);
  if (bb) ids.push({ id: `bilibili_${bb[1]}` });
  return ids;
}

async function loadChannelStreams(id) {
  try {
    const resp = await fetch(`data/streams/${id}.json`);
    if (!resp.ok) return null;
    const data = await resp.json();
    return data.streams || [];
  } catch (e) {
    return null;
  }
}

async function loadStreams(player) {
  const ids = streamChannelIds(player);
  if (!ids.length) return [];
  // 配信データがあるチャンネルの一覧（streams/index.json）。読めなければ全部試す
  let available = null;
  try {
    const resp = await fetch("data/streams/index.json");
    if (resp.ok) available = new Set((await resp.json()).channels || []);
  } catch (e) { /* 全部試す */ }
  const lists = await Promise.all(ids.map(async c => {
    if (available && !available.has(c.id)) return [];
    let list = await loadChannelStreams(c.id);
    if (list === null && c.youtube) {
      // 公開用の集計ファイルが無いとき（手元で開いたときなど）は全選手分の streams.json から絞り込む
      try {
        const resp = await fetch(STREAMS_URL);
        if (resp.ok) list = ((await resp.json()).streams || []).filter(s => s.status === "ok" && s.channel_id === c.id);
      } catch (e) { /* 無し */ }
    }
    return list || [];
  }));
  return lists.flat().filter(s => s.start_at).map(s => ({ ...s, player_name: player.player_name }));
}

// sinceIso 以降の配信時間の合計（秒）。選手ページ上部の「2026年6月〜の配信時間」に使う
// （配信分析の期間の初期表示と同じ期間）。
function streamSecondsSince(streams, sinceIso) {
  const since = new Date(sinceIso).getTime();
  return streams.filter(s => new Date(s.start_at).getTime() >= since)
    .reduce((sum, s) => sum + (s.duration_sec || 0), 0);
}

// 日本時間に直した Date（getUTC* で日本時間の年月日・時刻・曜日が取れる）
function toJst(iso) { return new Date(new Date(iso).getTime() + 9 * 3600 * 1000); }
function jstDateKey(iso) { return toJst(iso).toISOString().slice(0, 10); }
function fmtHours(sec) { return sec == null ? "-" : `${(sec / 3600).toFixed(1)}h`; }
function fmtHM(sec) {
  if (sec == null) return "-";
  const total = Math.round(sec / 60); // 先に分へ丸める（「1時間60分」にならないように）
  const h = Math.floor(total / 60), m = total % 60;
  return h ? `${h}時間${String(m).padStart(2, "0")}分` : `${m}分`;
}
// キーワード判定用のタイトル。多くの配信タイトルに定型で入る「Shadowverse: Worlds Beyond」を除く
// （残しておくと全配信が「BEYOND」に数えられてしまう）。
function keywordTitle(title) { return String(title || "").replace(/Shadowverse\s*:?\s*Worlds\s*Beyond|Worlds\s*Beyond/gi, ""); }
function avg(list) { return list.length ? list.reduce((a, b) => a + b, 0) / list.length : null; }

function streamsInPeriod(all, periodId) {
  const p = STREAM_PERIODS.find(x => x.id === periodId);
  if (p.since) return all.filter(s => new Date(s.start_at).getTime() >= new Date(p.since).getTime());
  if (!p.days) return all;
  const since = Date.now() - p.days * 86400 * 1000;
  return all.filter(s => new Date(s.start_at).getTime() >= since);
}

function streamSummaryHTML(list, periodId, coverageStart) {
  const days = new Set(list.map(s => jstDateKey(s.start_at))).size;
  const durations = list.map(s => s.duration_sec).filter(v => v != null);
  const views = list.map(s => s.view_count).filter(v => v != null);
  const total = durations.reduce((a, b) => a + b, 0);
  const top = list.filter(s => s.view_count != null).sort((a, b) => b.view_count - a.view_count)[0];
  const est = list.some(s => s.view_est && s.view_count != null) ? "※" : "";
  const twitch = list.filter(s => s.platform === "twitch" && s.avg_viewers != null);
  const bili = list.filter(s => s.platform === "bilibili");
  const period = STREAM_PERIODS.find(x => x.id === periodId);
  // 「週あたり」は期間の日数で割る。ただし取得できている最古の配信より前は数えない
  // （データの無い期間まで割る日数に入れると、回数が実際より少なく見えるため）。
  const coveredDays = (Date.now() - new Date(coverageStart).getTime()) / 86400000;
  const spanDays = period.since ? Math.min((Date.now() - new Date(period.since).getTime()) / 86400000, coveredDays)
    : period.days ? Math.min(period.days, coveredDays) : coveredDays;
  const perWeek = spanDays > 0 ? (list.length / spanDays * 7) : null;
  const tile = (label, value, sub) => `
    <div class="quick-stat"><div class="label">${label}</div><div class="value">${value}</div>${sub ? `<div class="stream-tile-sub">${sub}</div>` : ""}</div>`;
  return `<div class="quick-stats stream-tiles">
    ${tile("配信回数", `${list.length}回`, perWeek != null ? `週あたり ${perWeek.toFixed(1)}回` : "")}
    ${tile("配信した日数", `${days}日`, "")}
    ${tile("合計配信時間", fmtHours(total), "")}
    ${tile("平均配信時間", fmtHM(avg(durations)), "")}
    ${tile("平均再生数", views.length ? fmtNum(Math.round(avg(views))) + est : "-", views.length ? "" : (bili.length ? "Bilibiliは視聴者数が非公開" : ""))}
    ${tile("最多再生", top ? streamViewsText(top) : "-", top ? `<a href="${escapeAttr(streamUrl(top))}" target="_blank" rel="noopener">${escapeAttr(top.title.slice(0, 24))}${top.title.length > 24 ? "…" : ""}</a>` : "")}
    ${twitch.length ? tile("平均同接（Twitch）", fmtNum(Math.round(avg(twitch.map(s => s.avg_viewers)))), "配信ごとの平均同接の平均") : ""}
    ${twitch.length ? tile("最大同接（Twitch）", fmtNum(Math.max(...twitch.map(s => s.max_viewers || 0))), "期間中の最高") : ""}
    ${bili.length ? tile("録画の再生数（Bilibili）", fmtNum(bili.reduce((a, s) => a + (s.replay_views || 0), 0)), `ライブ配信の録画${bili.reduce((a, s) => a + ((s.replays || []).length || 1), 0)}本の合計`) : ""}
  </div>`;
}

// 曜日×時間帯（日本時間）ごとに、その時間に配信していた回数。色の濃さで多さを表す。
// 1本の配信を開始から終了まで1時間刻みでたどり、少しでも重なった時間帯をそれぞれ1回と数える
// （例: 21:30〜翌1:10 の配信は、その曜日の21・22・23時台と、翌日の0・1時台に1回ずつ）。
const HOUR_MS = 3600 * 1000;
function streamHeatmapHTML(list) {
  const grid = Array.from({ length: 7 }, () => Array(24).fill(0));
  list.forEach(s => {
    const start = new Date(s.start_at).getTime();
    let end = s.end_at ? new Date(s.end_at).getTime() : start + (s.duration_sec || 0) * 1000;
    end = Math.min(Math.max(end, start + 1), start + 48 * HOUR_MS); // 異常に長い値でも48時間で打ち切る
    for (let t = Math.floor(start / HOUR_MS) * HOUR_MS; t < end; t += HOUR_MS) {
      const d = new Date(t + 9 * HOUR_MS); // 日本時間
      grid[d.getUTCDay()][d.getUTCHours()]++;
    }
  });
  const max = Math.max(1, ...grid.flat());
  const order = [1, 2, 3, 4, 5, 6, 0]; // 月曜始まり
  const head = `<div class="stream-heat__corner"></div>` +
    Array.from({ length: 24 }, (_, h) => `<div class="stream-heat__hour">${h % 3 === 0 ? h : ""}</div>`).join("");
  const rows = order.map(wd => `<div class="stream-heat__wd">${WEEKDAYS_JA[wd]}</div>` +
    grid[wd].map((n, h) => `<div class="stream-heat__cell" style="--a:${n ? (0.15 + 0.85 * n / max).toFixed(2) : 0}"
      title="${WEEKDAYS_JA[wd]}曜 ${h}時台に配信していた回数: ${n}回"></div>`).join("")).join("");
  return `<div class="stream-heat">${head}${rows}</div>
    <div class="stream-note">配信の開始から終了までにかかった時間帯（日本時間）を、1本ごとに1回と数えています。濃いほど多い。</div>`;
}

// タイトルのキーワードごとの回数と平均再生数（期間内の全体平均との差も出す）
function streamKeywordsHTML(list) {
  const allViews = avg(list.map(s => s.view_count).filter(v => v != null));
  const rows = STREAM_KEYWORDS.map(([label, re]) => {
    const hit = list.filter(s => re.test(keywordTitle(s.title)));
    const v = avg(hit.map(s => s.view_count).filter(x => x != null));
    return { label, count: hit.length, avgViews: v };
  }).filter(r => r.count >= 2).sort((a, b) => b.count - a.count);
  if (!rows.length) return stateHTML("empty", "2回以上出てくるキーワードがありません");
  return `<table class="rank-table stream-kw">
    <thead><tr><th>キーワード</th><th class="num">配信回数</th><th class="num">平均再生数</th><th class="num">全体平均との差</th></tr></thead>
    <tbody>${rows.map(r => {
      const diff = (r.avgViews != null && allViews) ? (r.avgViews / allViews - 1) * 100 : null;
      const cls = diff == null ? "" : diff > 0 ? "change-up" : diff < 0 ? "change-down" : "change-flat";
      return `<tr><td>${r.label}</td><td class="num">${r.count}</td>
        <td class="num">${r.avgViews != null ? fmtNum(Math.round(r.avgViews)) : "-"}</td>
        <td class="num"><span class="${cls}">${diff == null ? "-" : `${diff > 0 ? "+" : ""}${diff.toFixed(0)}%`}</span></td></tr>`;
    }).join("")}</tbody></table>
    <div class="stream-note">タイトルに含まれる言葉で分類しています。1本の配信が複数のキーワードに数えられることがあります。</div>`;
}

let streamListSort = { key: "start_at", desc: true };
let streamListAll = false;

function streamListHTML(list) {
  const k = streamListSort.key;
  const sorted = list.slice().sort((a, b) => {
    const va = a[k] ?? -1, vb = b[k] ?? -1;
    return (va < vb ? -1 : va > vb ? 1 : 0) * (streamListSort.desc ? -1 : 1);
  });
  const shown = streamListAll ? sorted : sorted.slice(0, 20);
  const hasTwitch = list.some(s => s.platform === "twitch");
  const th = (key, label, cls) => `<th class="sortable ${cls || ""} ${k === key ? "active" : ""}" data-sort="${key}">${label}<span class="sort-arrow">${k === key ? (streamListSort.desc ? "▼" : "▲") : "▼"}</span></th>`;
  return `<div class="table-scroll"><table class="rank-table stream-list">
    <thead><tr>${th("start_at", "日時")}<th>タイトル</th>${th("duration_sec", "配信時間", "num")}${th("view_count", "再生数", "num")}${hasTwitch ? th("avg_viewers", "平均同接", "num") + th("max_viewers", "最大同接", "num") : ""}</tr></thead>
    <tbody>${shown.map(s => {
      const d = toJst(s.start_at);
      const date = `${d.getUTCFullYear()}/${d.getUTCMonth() + 1}/${d.getUTCDate()}(${WEEKDAYS_JA[d.getUTCDay()]}) ${String(d.getUTCHours()).padStart(2, "0")}:${String(d.getUTCMinutes()).padStart(2, "0")}`;
      return `<tr><td class="stream-list__date">${date}</td>
        <td><a href="${escapeAttr(streamUrl(s))}" target="_blank" rel="noopener">${escapeAttr(s.title)}</a>${s.platform && s.platform !== "youtube" ? `<span class="stream-platform">${STREAM_PLATFORM_LABEL[s.platform]}</span>` : ""}</td>
        <td class="num">${fmtHM(s.duration_sec)}</td><td class="num">${streamViewsText(s)}</td>${hasTwitch ? `<td class="num">${s.avg_viewers != null ? fmtNum(s.avg_viewers) : "-"}</td><td class="num">${s.max_viewers != null ? fmtNum(s.max_viewers) : "-"}</td>` : ""}</tr>`;
    }).join("")}</tbody></table></div>
    ${sorted.length > 20 ? `<button type="button" class="team-select-btn stream-more" id="streamMore">${streamListAll ? "20件だけ表示" : `すべて表示（${sorted.length}件）`}</button>` : ""}`;
}

// 配信のグラフの横軸（日本時間の日付キー YYYY-MM-DD）。from〜to を1日ずつ並べ、配信の無い日も空けて
// 暦どおりの間隔にする（2026-12-12〜。それまでは配信1本ごとに等間隔で並べていた）。
// 400日を超える期間は、月曜始まりの1週間ずつにまとめる。DAY_MS は common.js のもの。
function streamSlots(fromKey, toKey) {
  let from = Date.parse(fromKey + "T00:00:00Z");
  const to = Date.parse(toKey + "T00:00:00Z");
  const weekly = (to - from) / DAY_MS > 400;
  if (weekly) from -= ((new Date(from).getUTCDay() + 6) % 7) * DAY_MS;
  const keys = [];
  for (let t = from; t <= to; t += weekly ? 7 * DAY_MS : DAY_MS) keys.push(new Date(t).toISOString().slice(0, 10));
  return { keys, weekly };
}
function streamSlotKey(iso, weekly) {
  const k = jstDateKey(iso);
  if (!weekly) return k;
  const t = Date.parse(k + "T00:00:00Z");
  return new Date(t - ((new Date(t).getUTCDay() + 6) % 7) * DAY_MS).toISOString().slice(0, 10);
}
function streamSlotTitle(k, weekly) {
  const d = new Date(k + "T00:00:00Z");
  const head = `${d.getUTCFullYear()}/${d.getUTCMonth() + 1}/${d.getUTCDate()}(${WEEKDAYS_JA[d.getUTCDay()]})`;
  if (!weekly) return head;
  const e = new Date(d.getTime() + 6 * DAY_MS);
  return `${head}〜${e.getUTCMonth() + 1}/${e.getUTCDate()}`;
}
// 配信ごとの平均同接。YouTube は配信中に記録した同接（data/live_sessions、2026-11-29〜）、
// Twitch は TwitchTracker から取り込んだ平均同接。
function streamLiveAvg(s) {
  if (s.live_avg != null) return s.live_avg;
  return s.platform === "twitch" && s.avg_viewers != null ? s.avg_viewers : null;
}
function shortTitle(t) { t = String(t || ""); return t.length > 26 ? t.slice(0, 26) + "…" : t; }

let streamCharts = [];
// 2つのグラフの横軸の位置をそろえるため、左右の目盛りの幅を固定する
const STREAM_AXIS_WIDTH = 72;
function drawStreamCharts(list, color, fromKey) {
  streamCharts.forEach(c => c.destroy());
  streamCharts = [];
  if (typeof Chart === "undefined" || !list.length) return;
  const asc = list.slice().sort((a, b) => a.start_at < b.start_at ? -1 : 1);
  const { keys, weekly } = streamSlots(fromKey, jstDateKey(new Date().toISOString()));
  const bySlot = new Map(keys.map(k => [k, []]));
  asc.forEach(s => { const g = bySlot.get(streamSlotKey(s.start_at, weekly)); if (g) g.push(s); });
  const multiYear = keys[0].slice(0, 4) !== keys[keys.length - 1].slice(0, 4);
  const labels = keys.map(k => `${multiYear ? k.slice(0, 4) + "/" : ""}${Number(k.slice(5, 7))}/${Number(k.slice(8, 10))}`);
  const fixWidth = scale => { scale.width = STREAM_AXIS_WIDTH; };
  const xAxis = () => ({ stacked: true, ticks: { color: "#6b7280", maxRotation: 0, autoSkipPadding: 16 }, grid: { display: false } });
  const yAxis = extra => ({ ticks: { color: "#6b7280" }, grid: { color: "#f0f1f3" }, afterFit: fixWidth, ...extra });
  const title = items => streamSlotTitle(keys[items[0].dataIndex], weekly);
  // 点の大きさに合わせた自動の余白を切り、2つのグラフで同じ余白にする（横軸の位置をそろえるため。
  // 高さも枠で固定し、幅は枠いっぱいにする。aspectRatio だと丸めで幅が1〜2px ずれることがある）
  const layout = { autoPadding: false, padding: { top: 8, right: 6, left: 2 } };

  // 配信ごとの再生数（棒）と配信時間（折れ線、右軸）。同じ日（週）に複数の配信があれば棒を積み上げる
  const maxPer = Math.max(1, ...keys.map(k => bySlot.get(k).length));
  const viewsLabel = asc.some(s => s.view_est) ? "再生数（Twitchは換算値）" : "再生数";
  const bars = Array.from({ length: maxPer }, (_, i) => ({
    type: "bar", label: viewsLabel, stack: "views", yAxisID: "y", backgroundColor: color,
    borderColor: "#ffffff", borderWidth: i ? { bottom: 1 } : 0, borderSkipped: false,
    data: keys.map(k => { const s = bySlot.get(k)[i]; return s && s.view_count != null ? s.view_count : null; }),
  }));
  const hours = keys.map(k => {
    const g = bySlot.get(k).filter(s => s.duration_sec != null);
    return g.length ? +(g.reduce((a, s) => a + s.duration_sec, 0) / 3600).toFixed(2) : null;
  });
  streamCharts.push(new Chart(document.getElementById("streamViewsChart"), {
    data: { labels, datasets: [...bars,
      { type: "line", label: "配信時間 (h)", data: hours, yAxisID: "y1", borderColor: "#6b7280", backgroundColor: "#6b7280",
        borderWidth: 1.5, pointRadius: 2, tension: 0, spanGaps: false },
    ] },
    options: {
      responsive: true, maintainAspectRatio: false, layout, interaction: { mode: "index", intersect: false },
      plugins: {
        legend: { labels: { color: "#6b7280", boxWidth: 12, filter: item => item.datasetIndex === 0 || item.datasetIndex === maxPer } },
        tooltip: { filter: (item, i) => i === 0, callbacks: { title,
          label: item => bySlot.get(keys[item.dataIndex]).map(s => `${shortTitle(s.title)}　${fmtHM(s.duration_sec)}・${streamViewsText(s)}回`) } },
      },
      scales: { x: xAxis(), y: yAxis({ stacked: true, position: "left", title: { display: true, text: "再生数", color: "#6b7280" } }),
        y1: yAxis({ position: "right", beginAtZero: true, grid: { drawOnChartArea: false }, title: { display: true, text: "配信時間 (h)", color: "#6b7280" } }) },
    },
  }));

  // 配信ごとの平均同接（横軸は上のグラフと同じ）。同じ日（週）に複数あれば配信時間で重み付けした平均
  const liveBox = document.getElementById("streamLiveBox");
  const live = keys.map(k => {
    const g = bySlot.get(k).filter(s => streamLiveAvg(s) != null);
    if (!g.length) return null;
    const w = g.reduce((a, s) => a + (s.duration_sec || 1), 0);
    return +(g.reduce((a, s) => a + streamLiveAvg(s) * (s.duration_sec || 1), 0) / w).toFixed(1);
  });
  if (liveBox && !live.some(v => v != null)) {
    liveBox.innerHTML = stateHTML("empty", "この期間の同接の記録はありません", "同接は2026年11月29日から記録しています");
  } else if (liveBox) {
    streamCharts.push(new Chart(document.getElementById("streamLiveChart"), {
      data: { labels, datasets: [{ type: "line", label: "平均同接", data: live, yAxisID: "y", borderColor: color, backgroundColor: color,
        borderWidth: 2, pointRadius: 3, tension: 0, spanGaps: true }] },
      options: {
        responsive: true, maintainAspectRatio: false, layout, interaction: { mode: "index", intersect: false },
        plugins: { legend: { display: false },
          tooltip: { callbacks: { title,
            label: item => bySlot.get(keys[item.dataIndex]).filter(s => streamLiveAvg(s) != null).map(s => {
              const peak = s.live_peak != null ? s.live_peak : s.max_viewers;
              const cov = s.live_cov != null && s.live_cov < 0.9 ? `・記録${Math.round(s.live_cov * 100)}%` : "";
              return `${shortTitle(s.title)}　平均${fmtNum(Math.round(streamLiveAvg(s)))}${peak != null ? `・最大${fmtNum(peak)}` : ""}${cov}`;
            }) } } },
        scales: { x: xAxis(), y: yAxis({ beginAtZero: true, title: { display: true, text: "平均同接", color: "#6b7280" } }),
          // 右軸は上のグラフと同じ幅を取るためだけのもの（見えない）
          y1: yAxis({ position: "right", ticks: { color: "transparent" }, grid: { drawOnChartArea: false, color: "transparent" }, border: { color: "transparent" } }) },
      },
    }));
  }

  // 週ごとの配信時間と配信回数（月曜始まり、日本時間）
  const axis = { ticks: { color: "#6b7280" }, grid: { color: "#f0f1f3" } };
  const weeks = new Map();
  asc.forEach(s => {
    const d = toJst(s.start_at);
    const monday = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate() - ((d.getUTCDay() + 6) % 7)));
    const key = monday.toISOString().slice(0, 10);
    const w = weeks.get(key) || { hours: 0, count: 0 };
    w.hours += (s.duration_sec || 0) / 3600; w.count++;
    weeks.set(key, w);
  });
  // 配信の無かった週も0として並べる（間が空いたことが見えるように）
  const weekKeys = [...weeks.keys()].sort();
  const allWeeks = [];
  if (weekKeys.length) {
    for (let t = new Date(weekKeys[0] + "T00:00:00Z"); t <= new Date(weekKeys[weekKeys.length - 1] + "T00:00:00Z"); t = new Date(t.getTime() + 7 * 86400000)) {
      allWeeks.push(t.toISOString().slice(0, 10));
    }
  }
  streamCharts.push(new Chart(document.getElementById("streamWeeklyChart"), {
    type: "bar",
    data: { labels: allWeeks.map(k => `${Number(k.slice(5, 7))}/${Number(k.slice(8, 10))}週`),
      datasets: [{ label: "配信時間 (h)", data: allWeeks.map(k => +((weeks.get(k) || { hours: 0 }).hours).toFixed(1)), backgroundColor: color }] },
    options: {
      responsive: true,
      plugins: { legend: { display: false },
        tooltip: { callbacks: { afterLabel: item => `配信回数: ${(weeks.get(allWeeks[item.dataIndex]) || { count: 0 }).count}回` } } },
      scales: { x: axis, y: { ...axis, title: { display: true, text: "配信時間 (h)", color: "#6b7280" } } },
    },
  }));
}

// 配信分析の対象の説明（選手が使っている配信先だけ書く）
function streamSourceNote(list) {
  const has = p => list.some(s => (s.platform || "youtube") === p);
  const parts = [];
  if (has("youtube")) parts.push("YouTube のライブアーカイブ（メンバー限定は含みません）");
  if (has("twitch")) parts.push("Twitch の配信（TwitchTracker の配信一覧から取り込み。再生数は換算値で、数字に※を付けています）");
  if (has("bilibili")) parts.push("Bilibili のライブ配信（録画から。過去の配信の視聴者数は公開されていないため、再生数はありません）");
  return `${parts.join("と、")}が対象です。${has("twitch") ? STREAM_EST_NOTE : ""}`;
}

// TwitchTracker 公開APIの直近30日の集計（scripts/build_site_data.py が data/twitch_summary.json の最新の日の値を書く）。
// Twitch の配信を取り込んでいない同時配信の選手にも、Twitch 側の規模を1行で出す。
async function twitchSummaryNote(player, mine) {
  if (!player.twitch_url || mine.some(s => s.platform === "twitch")) return "";
  try {
    const resp = await fetch("data/twitch_summary.json");
    if (!resp.ok) return "";
    const t = ((await resp.json()).players || {})[player.player_name];
    if (!t) return "";
    const when = `${Number(t.date.slice(5, 7))}月${Number(t.date.slice(8, 10))}日時点`;
    if (!t.streamed) return `Twitch（${escapeAttr(t.login)}）は直近30日の配信がありません（TwitchTracker、${when}）。`;
    return `Twitch（${escapeAttr(t.login)}）の直近30日: 配信${fmtNum(Math.round(t.minutes_streamed / 6) / 10)}時間、平均同接${fmtNum(t.avg_viewers)}、最大同接${fmtNum(t.max_viewers)}、視聴時間${fmtNum(t.hours_watched)}時間（TwitchTracker、${when}）。この分は上の集計に入っていません。`;
  } catch (e) {
    return "";
  }
}

function renderStreamAnalysis(container, player, allStreams, color) {
  const mine = allStreams.filter(s => s.player_name === player.player_name);
  if (!streamChannelIds(player).length) {
    container.innerHTML = `<h2 class="stream-title">配信分析</h2>${stateHTML("empty", "配信チャンネルが登録されていないため、配信分析はありません")}`;
    return;
  }
  if (!mine.length) {
    container.innerHTML = `<h2 class="stream-title">配信分析</h2>${stateHTML("empty", "配信のデータはまだありません")}`;
    return;
  }
  const oldest = mine.reduce((a, s) => s.start_at < a ? s.start_at : a, mine[0].start_at);
  const oldestJst = toJst(oldest);
  const optionLabel = p => p.id === "all" ? `全期間（${oldestJst.getUTCFullYear()}年${oldestJst.getUTCMonth() + 1}月〜）` : p.label;
  container.innerHTML = `
    <h2 class="stream-title">配信分析</h2>
    <div class="control-row">
      <div class="control-group">
        <label for="streamPeriod">期間</label>
        <select id="streamPeriod">${STREAM_PERIODS.map(p => `<option value="${p.id}">${optionLabel(p)}</option>`).join("")}</select>
      </div>
      <div class="stream-note">${streamSourceNote(mine)}${jstDateKey(oldest).replace(/-/g, "/")} 以降の${mine.length}本を取得済み。</div>
    </div>
    <div class="stream-note" id="twitchSummary"></div>
    <div id="streamBody"></div>`;
  twitchSummaryNote(player, mine).then(t => { const el = container.querySelector("#twitchSummary"); if (el) el.textContent = t; });
  const sel = container.querySelector("#streamPeriod");
  sel.value = STREAM_DEFAULT_PERIOD; // 初期表示は2026年6月〜

  function draw() {
    const list = streamsInPeriod(mine, sel.value);
    const body = container.querySelector("#streamBody");
    // グラフの横軸の始まり: 期間の初日。ただし取得できている最古の配信より前は空けない
    const p = STREAM_PERIODS.find(x => x.id === sel.value);
    const periodStart = jstDateKey(p.since ? p.since : p.days ? new Date(Date.now() - p.days * DAY_MS).toISOString() : oldest);
    const fromKey = periodStart > jstDateKey(oldest) ? periodStart : jstDateKey(oldest);
    const { weekly } = streamSlots(fromKey, jstDateKey(new Date().toISOString()));
    if (!list.length) {
      streamCharts.forEach(c => c.destroy()); streamCharts = [];
      body.innerHTML = stateHTML("empty", "この期間の配信はありません", "期間を広げてみてください");
      return;
    }
    body.innerHTML = `
      ${streamSummaryHTML(list, sel.value, oldest)}
      <h3 class="stream-sub">配信ごとの再生数と配信時間</h3>
      <div class="chart-box"><div style="position:relative;height:360px;"><canvas id="streamViewsChart"></canvas></div></div>
      <div class="stream-note">横軸は${weekly ? "週" : "日付"}で、配信の無い${weekly ? "週" : "日"}も空けて並べています。同じ${weekly ? "週" : "日"}の配信は棒を積み上げています。</div>
      <h3 class="stream-sub">配信ごとの平均同接</h3>
      <div class="chart-box" id="streamLiveBox"><div style="position:relative;height:240px;"><canvas id="streamLiveChart"></canvas></div></div>
      <div class="stream-note">配信中に記録した同接の時間平均です（YouTube は2026年11月29日から。Twitch は TwitchTracker の値）。横軸は上のグラフと同じです。</div>
      <h3 class="stream-sub">週ごとの配信時間</h3>
      <div class="chart-box"><canvas id="streamWeeklyChart"></canvas></div>
      <h3 class="stream-sub">配信している曜日と時間帯</h3>
      <div class="chart-box">${streamHeatmapHTML(list)}</div>
      <h3 class="stream-sub">タイトルの傾向</h3>
      ${streamKeywordsHTML(list)}
      <h3 class="stream-sub">配信一覧</h3>
      <div id="streamList">${streamListHTML(list)}</div>`;
    drawStreamCharts(list, color, fromKey);
    bindList(list);
  }
  function bindList(list) {
    const wrap = container.querySelector("#streamList");
    wrap.querySelectorAll("th[data-sort]").forEach(th => th.addEventListener("click", () => {
      const key = th.dataset.sort;
      streamListSort = { key, desc: streamListSort.key === key ? !streamListSort.desc : true };
      wrap.innerHTML = streamListHTML(list); bindList(list);
    }));
    const more = wrap.querySelector("#streamMore");
    if (more) more.addEventListener("click", () => { streamListAll = !streamListAll; wrap.innerHTML = streamListHTML(list); bindList(list); });
  }
  sel.addEventListener("change", draw);
  draw();
}
