// ランキングの画像（ranking-card.html。2026-12-28〜）。配信で映す 16:9（1920×1080）の画像を canvas に描く。
// 利用者「一部のランキングは配信でも映したいから対応しておいて」で、配信ランキング・貢献度・BEYOND・ランキングページの4つを、
// チームまとめの横長の画像（team-summary.html）と同じ作りで描く。アバター考慮版は右下（TC_AVATAR）に字も線も置かない。
// 描画の部品（TC・tcText・tcWide・tcFooter など）は team-card.js のものを使う。
// 数字の書き方はサイトの表と同じにする（右寄せ・桁をそろえる・並べている指標を太字）。

const RC = { H: 1080, top: 236, rowLineH: 1 };

// ---- 字のフォントの読み込み（yoso-draw.js と同じ考え方）----
// Noto Sans JP は字の範囲ごとにファイルが分かれていて、まだ読み込んでいない範囲の字は端末のフォントで描かれる。
// 描いた字のうち読み込んでいないものを覚えておき、読み込んでから描き直す
const rcNeed = new Map();
const rcBaseText = tcText;
// eslint-disable-next-line no-global-assign
tcText = function (g, text, x, y, font, color, align) {
  try { if (document.fonts && !document.fonts.check(font, String(text))) rcNeed.set(font, (rcNeed.get(font) || "") + text); } catch (e) { /* 調べられない端末はそのまま */ }
  return rcBaseText(g, String(text), x, y, font, color, align);
};
async function rcLoadNeeded() {
  if (!rcNeed.size) return false;
  const jobs = [...rcNeed].map(([f, t]) => document.fonts.load(f, [...new Set(t)].join("")));
  rcNeed.clear();
  try { await Promise.all(jobs); } catch (e) { /* 読めなければ端末のフォントのまま */ }
  return true;
}

// 数字の幅をそろえて描く（Inter Tight は数字ごとに幅が違うため、0〜9 を一番広い数字の幅の枠に置く）
function rcNum(g, text, x, y, font, color, align) {
  const t = String(text);
  try { if (document.fonts && !document.fonts.check(font, t)) rcNeed.set(font, (rcNeed.get(font) || "") + t); } catch (e) { /* そのまま */ }
  g.font = font; g.fillStyle = color;
  const cell = Math.max(...[..."0123456789"].map(d => g.measureText(d).width));
  const ws = [...t].map(ch => /[0-9]/.test(ch) ? cell : g.measureText(ch).width), w = ws.reduce((a, b) => a + b, 0);
  let cx = align === "right" ? x - w : align === "center" ? x - w / 2 : x;
  [...t].forEach((ch, i) => { const cw = g.measureText(ch).width; g.fillText(ch, /[0-9]/.test(ch) ? cx + (cell - cw) / 2 : cx, y); cx += ws[i]; });
  return w;
}

// 本文の右端。アバター考慮版は、アバターの左（TC_AVATAR.x - 20）までにする
function rcRight() { return TC.avatar ? TC_AVATAR.x - 20 : TC.W - TC.M; }

function rcHeader(g, kicker, title, sub) {
  g.fillStyle = TC.acc; g.fillRect(0, 0, TC.W, 10);
  tcText(g, kicker, TC.M, 58, tcF(700, 18), TC.sub);
  tcText(g, title, TC.M, 136, tcF(900, 50), TC.ink);
  if (sub) tcText(g, sub, TC.M, 180, tcF(500, 18), TC.sub);
}
// 表の見出し行（列: [見出し, x, 揃え, 並べている指標か]）
function rcHead(g, cols, y) {
  cols.forEach(([t, x, al, on]) => tcText(g, t, x, y, tcF(700, 14), on ? TC.ink : TC.sub, al));
  g.fillStyle = TC.ink; g.fillRect(TC.M, y + 12, rcRight() - TC.M, 2);
}
function rcBar(g, x, y, w, h, v, max, color) {
  g.fillStyle = TC.soft; g.fillRect(x, y, w, h);
  if (max > 0 && v > 0) { g.fillStyle = color; g.fillRect(x, y, w * Math.min(1, v / max), h); }
}
function rcRank(g, rank, x, y, size) {
  rcNum(g, String(rank), x, y, tcN(size), rank <= 3 ? TC.acc : TC.sub, "right");
}
const rcFmt = v => Number(v).toLocaleString("ja-JP");
const rcHours = sec => `${(sec / 3600).toLocaleString("ja-JP", { minimumFractionDigits: 1, maximumFractionDigits: 1 })}h`;

// ---- 配信ランキングの集計（streams.html と同じ式）----
function rcJst(iso) { return new Date(new Date(iso).getTime() + 9 * 3600 * 1000); }
function rcMonthKey(iso) { return rcJst(iso).toISOString().slice(0, 7); }
function rcMonthLabel(k) { return k === "all" ? "全期間" : `${Number(k.slice(0, 4))}年${Number(k.slice(5, 7))}月`; }
// 配信時間の合計。同じ選手の同時配信は1回分（streams.html の unionSec と同じ）
function rcUnionSec(list) {
  const by = {}; let total = 0;
  list.forEach(s => {
    const sec = s.duration_sec || 0; if (!sec) return;
    const a = Date.parse(s.start_at); if (Number.isNaN(a)) { total += sec; return; }
    (by[s.player_name] = by[s.player_name] || []).push([a / 1000, a / 1000 + sec]);
  });
  Object.values(by).forEach(sp => {
    sp.sort((p, q) => p[0] - q[0]); let [ca, cb] = sp[0];
    sp.slice(1).forEach(([x, y]) => { if (x <= cb) cb = Math.max(cb, y); else { total += cb - ca; ca = x; cb = y; } });
    total += cb - ca;
  });
  return Math.round(total);
}
function rcMedian(a) { if (!a.length) return null; const s = a.slice().sort((x, y) => x - y), m = Math.floor(s.length / 2); return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; }
function rcSummarize(list) {
  const wv = list.filter(s => s.view_count != null);
  return { count: list.length, views: wv.reduce((a, s) => a + s.view_count, 0), sec: rcUnionSec(list), median: rcMedian(wv.map(s => s.view_count)), est: wv.some(s => s.view_est) };
}
function rcStreams(D, month) { return D.streams.filter(s => month === "all" || rcMonthKey(s.start_at) === month); }

// 1. 配信ランキング（チーム）
function drawStreamTeams(D, month) {
  const list = rcStreams(D, month);
  const rows = D.teams.map(t => {
    const mine = list.filter(s => s.team_tag === t.tag), sum = rcSummarize(mine);
    const by = {}; mine.forEach(s => { if (s.view_count != null) by[s.player_name] = (by[s.player_name] || 0) + s.view_count; });
    const best = Object.entries(by).sort((a, b) => b[1] - a[1])[0];
    return { ...t, ...sum, best };
  }).sort((a, b) => b.views - a.views);
  rows.forEach((r, i) => { r.rank = 1 + rows.filter(x => x.views > r.views).length; });
  const max = Math.max(1, ...rows.map(r => r.views));
  return tcWide(() => tcCanvas(RC.H, g => {
    const R = rcRight(), M = TC.M;
    rcHeader(g, "SVPS 26-27 配信ランキング", "チームの合計再生数", `${rcMonthLabel(month)}のライブ配信`);
    // 数字の列は右から並べる（アバター考慮版は右端が左に寄るので、列の位置を右端から決める）
    const base = TC.avatar ? R : R - 220;
    const cName = M + 150, cBar = M + 560, cMed = base, cSec = base - 170, cCount = base - 320, cViews = base - 470;
    const cols = [["チーム", cName, "left"], ["合計再生数", cViews, "right", true], ["配信本数", cCount, "right"], ["配信時間", cSec, "right"], ["再生数の中央値", cMed, "right"]];
    if (!TC.avatar) cols.push(["合計再生数が最も多い選手", R, "right"]);
    rcHead(g, cols, RC.top);
    const RH = 92, y0 = RC.top + 30;
    rows.forEach((r, i) => {
      const y = y0 + i * RH, mid = y + RH / 2;
      rcRank(g, r.rank, M + 56, mid + 14, 40);
      tcLogo(g, D.assets, r.tag, M + 76, mid - 26, 52);
      tcText(g, tcFit(r.name, tcF(700, 26), cBar - cName - 20), cName, mid + 10, tcF(700, 26), TC.ink);
      rcBar(g, cBar, mid - 9, cViews - cBar - 210, 18, r.views, max, TC.acc);
      rcNum(g, rcFmt(r.views) + (r.est ? "※" : ""), cViews, mid + 12, tcN(32), TC.ink, "right");
      rcNum(g, `${r.count}本`, cCount, mid + 10, tcN(24), TC.ink, "right");
      rcNum(g, rcHours(r.sec), cSec, mid + 10, tcN(24), TC.ink, "right");
      rcNum(g, r.median == null ? "-" : rcFmt(Math.round(r.median)), cMed, mid + 10, tcN(24), TC.ink, "right");
      if (!TC.avatar && r.best) tcText(g, tcFit(r.best[0], tcF(700, 20), 170), R, mid + 8, tcF(700, 20), TC.sub, "right");
      g.fillStyle = TC.line; g.fillRect(M, y + RH - 1, R - M, 1);
    });
    const est = rows.some(r => r.est) ? "※は Twitch の同接から換算した再生数を含む。" : "";
    tcFooter(g, RC.H, `YouTube のライブ配信・Twitch・Bilibili。配信時間は同時配信を1回分として数える。${est}`);
  }));
}

// 2. 配信ランキング（選手の上位10人）
function drawStreamPlayers(D, month) {
  const list = rcStreams(D, month);
  const names = [...new Set(list.map(s => s.player_name))];
  const rows = names.map(n => {
    const mine = list.filter(s => s.player_name === n), p = D.players.find(x => x.player_name === n) || { player_name: n, team_tag: mine[0].team_tag };
    return { p, ...rcSummarize(mine) };
  }).filter(r => r.views > 0).sort((a, b) => b.views - a.views).slice(0, 10);
  rows.forEach(r => { r.rank = 1 + rows.filter(x => x.views > r.views).length; });
  const max = Math.max(1, ...rows.map(r => r.views));
  return tcWide(() => tcCanvas(RC.H, g => {
    const R = rcRight(), M = TC.M;
    rcHeader(g, "SVPS 26-27 配信ランキング", "選手の合計再生数", `${rcMonthLabel(month)}のライブ配信　上位10人`);
    const cName = M + 140, cBar = M + 520, cMed = R, cSec = R - 170, cCount = R - 320, cViews = R - 470;
    rcHead(g, [["選手", cName, "left"], ["合計再生数", cViews, "right", true], ["配信本数", cCount, "right"], ["配信時間", cSec, "right"], ["再生数の中央値", cMed, "right"]], RC.top);
    const RH = 74, y0 = RC.top + 26;
    rows.forEach((r, i) => {
      const y = y0 + i * RH, mid = y + RH / 2;
      rcRank(g, r.rank, M + 40, mid + 12, 32);
      tcAvatar(g, D.assets, r.p, M + 60, mid - 25, 50);
      tcLogo(g, D.assets, r.p.team_tag, cName, mid - 14, 28);
      tcText(g, tcFit(r.p.player_name, tcF(700, 26), cBar - cName - 60), cName + 38, mid + 10, tcF(700, 26), TC.ink);
      rcBar(g, cBar, mid - 8, cViews - cBar - 210, 16, r.views, max, TC.acc);
      rcNum(g, rcFmt(r.views) + (r.est ? "※" : ""), cViews, mid + 11, tcN(30), TC.ink, "right");
      rcNum(g, `${r.count}本`, cCount, mid + 9, tcN(22), TC.ink, "right");
      rcNum(g, rcHours(r.sec), cSec, mid + 9, tcN(22), TC.ink, "right");
      rcNum(g, r.median == null ? "-" : rcFmt(Math.round(r.median)), cMed, mid + 9, tcN(22), TC.ink, "right");
      g.fillStyle = TC.line; g.fillRect(M, y + RH - 1, R - M, 1);
    });
    const est = rows.some(r => r.est) ? "※は Twitch の同接から換算した再生数を含む。" : "";
    tcFooter(g, RC.H, `YouTube のライブ配信・Twitch・Bilibili。配信時間は同時配信を1回分として数える。${est}`);
  }));
}

// 3. 貢献度（チーム）
function drawContribTeams(D) {
  const C = D.contrib, teams = C.teams, max = Math.max(1, ...teams.map(t => t.total));
  return tcWide(() => tcCanvas(RC.H, g => {
    const R = rcRight(), M = TC.M;
    rcHeader(g, "SVPS 26-27 貢献度", "チームの貢献度", `所属選手の合計点の平均にチームの活動を足した点　${C.meta.progress}終了時点`);
    const cName = M + 150, cBar = M + 640, cTot = R;
    rcHead(g, [["チーム", cName, "left"], ["人数", cBar - 30, "right"], ["貢献度", cTot, "right", true]], RC.top);
    // 凡例
    let lx = cBar;
    [["所属選手の平均", C.COL.comp], ["チームの活動", C.COL.act]].forEach(([t, c]) => { g.fillStyle = c; g.fillRect(lx, RC.top - 14, 14, 14); lx += 22 + tcText(g, t, lx + 22, RC.top, tcF(500, 14), TC.sub) + 26; });
    const RH = 92, y0 = RC.top + 30, bw = cTot - 140 - cBar;
    teams.forEach((t, i) => {
      const y = y0 + i * RH, mid = y + RH / 2;
      rcRank(g, i + 1, M + 56, mid + 14, 40);
      tcLogo(g, D.assets, t.tag, M + 76, mid - 26, 52);
      tcText(g, tcFit(t.t, tcF(700, 26), cBar - cName - 90), cName, mid + 10, tcF(700, 26), TC.ink);
      rcNum(g, `${t.n}名`, cBar - 30, mid + 9, tcN(20), TC.sub, "right");
      g.fillStyle = TC.soft; g.fillRect(cBar, mid - 12, bw, 24);
      const a = bw * Math.max(t.avg, 0) / max, b = bw * Math.max(t.tp + t.xp + Math.max(t.mp, 0), 0) / max;
      g.fillStyle = C.COL.comp; g.fillRect(cBar, mid - 12, a, 24);
      g.fillStyle = C.COL.act; g.fillRect(cBar + a, mid - 12, b, 24);
      rcNum(g, t.total.toFixed(1), cTot, mid + 13, tcN(34), TC.ink, "right");
      g.fillStyle = TC.line; g.fillRect(M, y + RH - 1, R - M, 1);
    });
    tcFooter(g, RC.H, `点数の出し方は貢献度のページに書いている。${C.meta.updated} 時点の配信データ。`);
  }));
}

// 4. 貢献度（選手の上位15人）
function drawContribPlayers(D) {
  const C = D.contrib, rows = C.rows.filter(x => !(typeof isDeparted === "function" && isDeparted(x.r.p))).slice(0, 15);
  const max = Math.max(1, ...rows.map(x => x.total));
  return tcWide(() => tcCanvas(RC.H, g => {
    const R = rcRight(), M = TC.M;
    rcHeader(g, "SVPS 26-27 貢献度", "選手の貢献度", `上位15人　${C.meta.progress}終了時点`);
    const cName = M + 120, cBar = M + 520, cTot = R;
    rcHead(g, [["選手", cName, "left"], ["貢献度", cTot, "right", true]], RC.top);
    let lx = cBar;
    C.LEGEND.forEach(([t, c]) => { g.fillStyle = c; g.fillRect(lx, RC.top - 14, 14, 14); lx += 22 + tcText(g, t, lx + 22, RC.top, tcF(500, 14), TC.sub) + 22; });
    const RH = 50, y0 = RC.top + 24, bw = cTot - 120 - cBar;
    rows.forEach((x, i) => {
      const y = y0 + i * RH, mid = y + RH / 2, p = D.players.find(q => q.player_name === x.r.p) || { player_name: x.r.p, team_tag: C.ABBR[x.r.t] };
      rcRank(g, 1 + rows.filter(z => z.total > x.total).length, M + 40, mid + 9, 24);
      tcAvatar(g, D.assets, p, M + 56, mid - 19, 38);
      tcLogo(g, D.assets, p.team_tag, cName, mid - 12, 24);
      tcText(g, tcFit(x.r.p, tcF(700, 22), cBar - cName - 60), cName + 34, mid + 8, tcF(700, 22), TC.ink);
      g.fillStyle = TC.soft; g.fillRect(cBar, mid - 10, bw, 20);
      let cx = cBar;
      const seg = (v, c) => { const w = bw * Math.max(v, 0) / max; if (w > 0) { g.fillStyle = c; g.fillRect(cx, mid - 10, w, 20); cx += w; } };
      seg(x.comp, C.COL.comp); seg(x.send + (x.conv || 0), C.COL.send); seg(x.bonus + (x.wq || 0) + (x.wg || 0), C.COL.tour);
      seg(x.lad + (x.fb || 0), C.COL.lad); seg(x.tact + x.xact + (x.dom || 0) + (x.org || 0), C.COL.act); seg(x.note + x.award + Math.max(x.adj, 0), C.COL.etc);
      rcNum(g, x.total.toFixed(1), cTot, mid + 10, tcN(28), TC.ink, "right");
      g.fillStyle = TC.line; g.fillRect(M, y + RH - 1, R - M, 1);
    });
    tcFooter(g, RC.H, "点数の出し方は貢献度のページに書いている。脱退した選手は除く。");
  }));
}

// 5. BEYOND（PS選手の BEYOND数。1期間で100位以内に入ったクラスの数。beyond.html と同じ数え方）
const RC_CLASS_ORDER = ["エルフ", "ロイヤル", "ウィッチ", "ドラゴン", "ナイトメア", "ビショップ", "ネメシス"];
function rcBeyond(D, period) {
  const groups = new Map();
  D.ladder.forEach(r => {
    if (period !== "all" && r.period !== period) return;
    const rank = parseInt(r.rank, 10); if (Number.isNaN(rank) || rank > 100) return;
    const p = lookupPlayer(D.lookup, r.player_name); if (!p) return;
    const key = r.period + "|" + p.player_name;
    let g = groups.get(key); if (!g) { g = { period: r.period, p, cls: {} }; groups.set(key, g); }
    const rating = parseFloat(r.rating) || 0;
    if (!g.cls[r.class] || rank < g.cls[r.class].rank) g.cls[r.class] = { rank, rating };
  });
  return [...groups.values()].map(g => { const l = Object.values(g.cls); return { ...g, count: l.length, avgRank: l.reduce((a, x) => a + x.rank, 0) / l.length, avgRating: l.reduce((a, x) => a + x.rating, 0) / l.length }; })
    .sort((a, b) => b.count - a.count || a.avgRank - b.avgRank || b.avgRating - a.avgRating);
}
function drawBeyond(D, period) {
  const all = rcBeyond(D, period).slice(0, 10);
  all.forEach(e => { e.rank = 1 + all.filter(x => x.count > e.count || (x.count === e.count && x.avgRank < e.avgRank)).length; });
  return tcWide(() => tcCanvas(RC.H, g => {
    const R = rcRight(), M = TC.M;
    rcHeader(g, "SVPS 26-27 ランクマッチ", "PS選手の BEYOND数", `${period === "all" ? "全期間" : period}　1期間で100位以内に入ったクラスの数　上位10人`);
    const cName = M + 140, cCls = M + 540, cCnt = R - 200, cAvg = R, slot = Math.min(100, (cCnt - 120 - cCls) / 7);
    rcHead(g, [["選手", cName, "left"], ["クラス別の順位", cCls, "left"], ["BEYOND数", cCnt, "right", true], ["平均順位", cAvg, "right"]], RC.top);
    const RH = 74, y0 = RC.top + 26;
    if (!all.length) tcText(g, "この期間に100位以内に入ったPS選手はいません", M, y0 + 60, tcF(500, 22), TC.sub);
    all.forEach((e, i) => {
      const y = y0 + i * RH, mid = y + RH / 2;
      rcRank(g, e.rank, M + 40, mid + 12, 32);
      tcAvatar(g, D.assets, e.p, M + 60, mid - 25, 50);
      tcLogo(g, D.assets, e.p.team_tag, cName, mid - 14, 28);
      tcText(g, tcFit(e.p.player_name, tcF(700, 26), cCls - cName - 60), cName + 38, mid + (period === "all" ? 0 : 10), tcF(700, 26), TC.ink);
      if (period === "all") tcText(g, tcFit(e.period, tcF(500, 15), cCls - cName - 60), cName + 38, mid + 24, tcF(500, 15), TC.sub);
      RC_CLASS_ORDER.forEach((c, k) => {
        const x = cCls + k * slot, hit = e.cls[c];
        g.globalAlpha = hit ? 1 : 0.18; tcClassIcon(g, D.assets, c, x, mid - 26, 34); g.globalAlpha = 1;
        rcNum(g, hit ? `${hit.rank}位` : "-", x + 17, mid + 28, tcN(15), hit ? TC.ink : TC.sub, "center");
      });
      rcNum(g, `${e.count}`, cCnt, mid + 13, tcN(36), TC.ink, "right");
      tcText(g, "/7", cCnt + 4, mid + 13, tcF(500, 16), TC.sub);
      rcNum(g, `${e.avgRank.toFixed(1)}位`, cAvg, mid + 10, tcN(22), TC.ink, "right");
      g.fillStyle = TC.line; g.fillRect(M, y + RH - 1, R - M, 1);
    });
    tcFooter(g, RC.H, "シャドラボの CRランキングまとめのクラス別100位以内の記録から数える。");
  }));
}

// 6. ランキングページ（分類ごとの項目の上位5人。ranking.html と同じ順位の出し方）
const RC_INT_UNITS = new Set(["回", "人", "日", "本", "件", "勝", "クラス", ""]);
const RC_GROUP_LABEL = { "おまけ": "変わった記録" };
function rcRankItem(D, it) {
  const d = it.dir || 1, P = D.review.players;
  const has = Object.keys(P).filter(n => P[n][it.key] !== null && P[n][it.key] !== undefined);
  const zero = it.none ? has.filter(n => Number(P[n][it.key]) === 0) : [];
  const rows = has.filter(n => !zero.includes(n)).map(n => ({ n, v: Number(P[n][it.key]) })).sort((a, b) => (b.v - a.v) * d || a.n.localeCompare(b.n));
  rows.forEach(r => { r.rank = 1 + rows.filter(x => (x.v - r.v) * d > 0).length; r.tie = rows.filter(x => x.v === r.v).length > 1; });
  const dec = Math.max(0, ...rows.map(r => { const t = String(Math.round(r.v * 100) / 100); return t.includes(".") ? t.split(".")[1].length : 0; }));
  return { rows, dec };
}
function rcVal(it, v, dec) {
  const n = Number(v);
  const s = it.unit === "%" || it.unit === "時間" ? n.toFixed(1) : RC_INT_UNITS.has(it.unit) ? Math.round(n).toLocaleString() : n.toLocaleString(undefined, { minimumFractionDigits: dec, maximumFractionDigits: dec });
  return `${s}${it.unit}`;
}
function rcItemsOf(D, group) { return D.review.items.filter(it => it.group === group && rcRankItem(D, it).rows.length); }
function drawRankingGroup(D, group, page) {
  const items = rcItemsOf(D, group);
  const per = TC.avatar ? 5 : 6, shown = items.slice(page * per, page * per + per);
  const pages = Math.max(1, Math.ceil(items.length / per));
  return tcWide(() => tcCanvas(RC.H, g => {
    const M = TC.M, gap = 28, cw = (TC.W - M * 2 - gap * 2) / 3, ch = 368;
    rcHeader(g, "SVPS 26-27 ランキング", RC_GROUP_LABEL[group] || group, `各項目の上位5人${pages > 1 ? `　${page + 1}/${pages}` : ""}`);
    shown.forEach((it, k) => {
      const col = k % 3, row = Math.floor(k / 3), x = M + col * (cw + gap), y = RC.top - 20 + row * (ch + 24);
      g.fillStyle = TC.soft; g.fillRect(x, y, cw, ch);
      g.fillStyle = TC.acc; g.fillRect(x, y, 6, ch);
      tcText(g, tcFit(it.label, tcF(700, 22), cw - 40), x + 26, y + 42, tcF(700, 22), TC.ink);
      const { rows, dec } = rcRankItem(D, it);
      rows.filter(r => r.rank <= 5).slice(0, 5).forEach((r, i) => {
        const yy = y + 68 + i * 58, mid = yy + 29, p = D.players.find(q => q.player_name === r.n) || { player_name: r.n, team_tag: "" };
        rcNum(g, `${r.rank}`, x + 54, mid + 9, tcN(24), r.rank === 1 ? TC.acc : TC.sub, "right");
        if (r.tie) tcText(g, "タイ", x + 58, mid + 8, tcF(500, 12), TC.sub);
        tcAvatar(g, D.assets, p, x + 92, mid - 19, 38);
        tcText(g, tcFit(r.n, tcF(700, 21), cw - 330), x + 140, mid + 8, tcF(700, 21), TC.ink);
        const sub = D.review.players[r.n][it.key + "_text"];
        const main = sub && it.key === "ps_wins" ? sub : rcVal(it, r.v, dec);
        rcNum(g, main, x + cw - 24, mid + 9, tcN(24), TC.ink, "right");
        if (sub && it.key !== "ps_wins") tcText(g, tcFit(sub, tcF(500, 14), 110), x + cw - 24 - 150, mid + 7, tcF(500, 14), TC.sub, "right");
        if (i < 4) { g.fillStyle = TC.line; g.fillRect(x + 20, yy + 57, cw - 40, 1); }
      });
    });
    tcFooter(g, RC.H, `個人比較・ランキングのページと同じ数字。${D.review.updated} 時点。`);
  }));
}

// ---- 配信のタイミングと再生数（data/stream_timing.json。scripts/build_stream_timing.py。2026-12-28〜）----
// 利用者「配信タイミングとその分析に関する調査をまとめた記事も配信に載せてほしい。配信用に簡潔で分かりやすいグラフで」
const rcX = v => `${v.toFixed(2)}倍`;
const rcPct = v => `${Math.round(v * 100)}%`;
function rcTimingFooter(g, T) {
  tcFooter(g, RC.H, `YouTube の20分以上の配信${rcFmt(T.n)}本。${T.from.slice(0, 4)}年${Number(T.from.slice(5, 7))}月から${Number(T.to.slice(5, 7))}月${Number(T.to.slice(8, 10))}日まで。同じ選手の前後30日の配信の中央値と比べた倍率。`);
}
// 横棒（倍率）。1倍の位置に縦線を引き、1倍より上は緑、下は灰
function rcRatioBars(g, rows, x0, x1, y0, rh, maxV) {
  const sx = v => x0 + (x1 - x0) * Math.min(v, maxV) / maxV;
  rows.forEach((r, i) => {
    const y = y0 + i * rh, mid = y + rh / 2;
    tcText(g, r.label, x0 - 24, mid + 10, tcF(700, 28), TC.ink, "right");
    if (r.median == null) return;
    g.fillStyle = TC.soft; g.fillRect(x0, mid - 18, x1 - x0, 36);
    g.fillStyle = r.median >= 1.05 ? TC.acc : TC.lossBar; g.fillRect(x0, mid - 18, sx(r.median) - x0, 36);
    // 値は棒の右の決まった列に置く（1倍の線と重ならないように）
    rcNum(g, rcX(r.median), x1 + 170, mid + 12, tcN(32), TC.ink, "right");
    tcText(g, `${r.n}本`, x1 + 186, mid + 10, tcF(500, 16), TC.sub);
  });
  const one = sx(1);
  g.fillStyle = TC.ink; g.fillRect(one - 1, y0 - 10, 2, rows.length * rh);
  tcText(g, "ふだん 1倍", one, y0 - 18, tcF(700, 15), TC.ink, "center");
}

function drawTimingSummary(D) {
  const T = D.timing, c = Object.fromEntries(T.cats.map(x => [x.key, x]));
  const early = T.days.slice(0, 3).map(d => d.median).filter(v => v != null);
  const earlyMed = early.length ? early.reduce((a, b) => a + b, 0) / early.length : null;
  return tcWide(() => tcCanvas(RC.H, g => {
    const M = TC.M, R = rcRight();
    rcHeader(g, "SVPS 26-27 配信の調査", "配信のタイミングと再生数", "PS選手の配信を、ゲームとPSの予定と合わせて調べました");
    const items = [
      ["新弾の初日から3日目が一番伸びる", earlyMed != null ? `ふだんの${earlyMed.toFixed(1)}倍` : "-", "新弾から1週間は伸びが続き、10日目ごろにふだんに戻る"],
      ["PSの日はミラー配信が伸びる", c.mirror && c.mirror.median != null ? `ふだんの${c.mirror.median.toFixed(1)}倍` : "-", "試合のあとに始めた配信はふだんと同じくらい"],
      ["シーズン最終日は1本あたりは伸びない", c.last && c.last.median != null ? `ふだんの${c.last.median.toFixed(1)}倍` : "-", "ランク上げで長く配信する人が多い日"],
    ];
    const bh = 210, y0 = 250, w = R - M;
    items.forEach(([head, num, note], i) => {
      const y = y0 + i * (bh + 28);
      g.fillStyle = TC.soft; g.fillRect(M, y, w, bh);
      g.fillStyle = TC.acc; g.fillRect(M, y, 10, bh);
      rcNum(g, String(i + 1), M + 70, y + 120, tcN(80), TC.acc, "center");
      tcText(g, head, M + 140, y + 86, tcF(900, 44), TC.ink);
      tcText(g, note, M + 140, y + 150, tcF(500, 24), TC.sub);
      rcNum(g, num.replace("ふだんの", ""), R - 40, y + 128, tcN(72), TC.ink, "right");
      tcText(g, "ふだんの", R - 40 - tcW(num.replace("ふだんの", ""), tcN(72)) - 14, y + 124, tcF(700, 22), TC.sub, "right");
    });
    rcTimingFooter(g, T);
  }));
}

function drawTimingBoost(D) {
  const T = D.timing, order = ["pack1", "pack2", "mirror", "cheer", "after", "half1", "last"];
  const rows = order.map(k => T.cats.find(c => c.key === k)).filter(Boolean);
  return tcWide(() => tcCanvas(RC.H, g => {
    const M = TC.M, R = rcRight();
    rcHeader(g, "SVPS 26-27 配信の調査", "再生数が伸びるタイミング", "同じ選手のふだんの配信と比べた再生数");
    rcRatioBars(g, rows, M + 300, R - 300, 280, 96, 2);
    rcTimingFooter(g, T);
  }));
}

function drawTimingDays(D) {
  const T = D.timing, rows = T.days.filter(d => d.median != null);
  return tcWide(() => tcCanvas(RC.H, g => {
    const M = TC.M, R = rcRight();
    rcHeader(g, "SVPS 26-27 配信の調査", "新弾から何日目まで伸びるか", "新弾の日を1日目として、その日に始めた配信の再生数");
    const x0 = M + 150, x1 = R - 20, yb = 920, yt = 300, maxV = 1.6, sy = v => yb - (yb - yt) * Math.min(v, maxV) / maxV;
    const bw = (x1 - x0) / rows.length;
    rows.forEach((d, i) => {
      const x = x0 + i * bw + bw * 0.16, w = bw * 0.68;
      g.fillStyle = d.median >= 1.05 ? TC.acc : TC.lossBar; g.fillRect(x, sy(d.median), w, yb - sy(d.median));
      rcNum(g, d.median.toFixed(2), x + w / 2, Math.min(sy(d.median), sy(1)) - 14, tcN(24), TC.ink, "center");
      rcNum(g, `${d.day}`, x + w / 2, yb + 38, tcN(26), TC.ink, "center");
    });
    tcText(g, "日目", x1, yb + 72, tcF(500, 18), TC.sub, "right");
    g.fillStyle = TC.ink; g.fillRect(x0, sy(1) - 1, x1 - x0, 2);
    tcText(g, "ふだん", x0 - 14, sy(1) - 2, tcF(700, 18), TC.ink, "right");
    tcText(g, "1倍", x0 - 14, sy(1) + 20, tcF(700, 18), TC.ink, "right");
    g.fillStyle = TC.line; g.fillRect(x0, yb, x1 - x0, 2);
    rcTimingFooter(g, T);
  }));
}

function drawTimingPacks(D) {
  const T = D.timing, rows = T.packs;
  return tcWide(() => tcCanvas(RC.H, g => {
    const M = TC.M, R = rcRight();
    rcHeader(g, "SVPS 26-27 配信の調査", "新弾初日の伸び", "PS選手が決まった最終ドラフトの後は、新弾初日の伸びが小さくなった");
    const x0 = M + 110, x1 = R - 20, yb = 860, yt = 300, maxV = 2, sy = v => yb - (yb - yt) * Math.min(v, maxV) / maxV;
    const bw = (x1 - x0) / rows.length;
    const firstAfter = rows.findIndex(p => p.after_draft);
    if (firstAfter >= 0) {
      g.fillStyle = TC.accSoft; g.fillRect(x0 + firstAfter * bw, yt - 40, x1 - (x0 + firstAfter * bw), yb - yt + 40);
      tcText(g, "最終ドラフトの後", x0 + firstAfter * bw + 16, yt - 12, tcF(700, 18), TC.acc);
    }
    rows.forEach((p, i) => {
      const x = x0 + i * bw + bw * 0.2, w = bw * 0.6;
      g.fillStyle = p.median >= 1.05 ? TC.acc : TC.lossBar; g.fillRect(x, sy(p.median), w, yb - sy(p.median));
      rcNum(g, p.median.toFixed(2), x + w / 2, Math.min(sy(p.median), sy(1)) - 14, tcN(26), TC.ink, "center");
      rcNum(g, `${Number(p.date.slice(2, 4))}年${Number(p.date.slice(5, 7))}月`, x + w / 2, yb + 36, tcN(20), TC.ink, "center");
      tcText(g, tcFit(p.label, tcF(500, 15), bw - 8), x + w / 2, yb + 62, tcF(500, 15), TC.sub, "center");
    });
    g.fillStyle = TC.ink; g.fillRect(x0, sy(1) - 1, x1 - x0, 2);
    tcText(g, "ふだん", x0 - 14, sy(1) - 2, tcF(700, 18), TC.ink, "right");
    tcText(g, "1倍", x0 - 14, sy(1) + 20, tcF(700, 18), TC.ink, "right");
    g.fillStyle = TC.line; g.fillRect(x0, yb, x1 - x0, 2);
    rcTimingFooter(g, T);
  }));
}

function drawTimingRate(D) {
  const T = D.timing, cols = T.rate.cols, avg = T.rate.avg;
  return tcWide(() => tcCanvas(RC.H, g => {
    const M = TC.M, R = rcRight();
    rcHeader(g, "SVPS 26-27 配信の調査", "節目の日に配信した選手の割合", `PS選手${T.rate.players.length}人の平均。その日に10分以上配信したか`);
    const x0 = M + 330, x1 = R - 160, y0 = 280, rh = 96, sx = v => x0 + (x1 - x0) * v;
    cols.forEach((c, i) => {
      const y = y0 + i * rh, mid = y + rh / 2, v = avg[c.key];
      tcText(g, c.label, x0 - 24, mid + 10, tcF(700, 28), TC.ink, "right");
      g.fillStyle = TC.soft; g.fillRect(x0, mid - 18, x1 - x0, 36);
      if (v == null) return;
      g.fillStyle = c.key === "normal" ? TC.sub : v > avg.normal + 0.03 ? TC.acc : TC.lossBar; g.fillRect(x0, mid - 18, sx(v) - x0, 36);
      rcNum(g, rcPct(v), x1 + 130, mid + 12, tcN(34), TC.ink, "right");
    });
    tcFooter(g, RC.H, "選手ごとに、記録の始まりから今日までのうち、その日に10分以上配信した割合。YouTube・Twitch・Bilibili。朝4時までは前の日に数える。");
  }));
}

const RC_TIMING = [["まとめ", drawTimingSummary], ["タイミングごとの伸び", drawTimingBoost], ["新弾からの日数", drawTimingDays], ["新弾ごとの初日", drawTimingPacks], ["節目の日の配信", drawTimingRate]];
