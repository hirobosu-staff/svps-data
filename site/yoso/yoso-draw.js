// PS予想企画の結果発表用の画像（canvas → PNG）。色は白地に深緑（チーム成績の画像と同じ）、チーム番号は企画のサイトの枠の色。
const YD = {
  W: 1200, M: 60, K: 2,
  acc: "#00463c", accSoft: "#e6f0ec", ink: "#121212", sub: "#5b6168", line: "#e2e4e7", soft: "#f4f6f5", gold: "#b8860b", loss: "#c8371e",
};
YD.BW = YD.W - YD.M * 2;
const ydF = (w, px) => `${w} ${px}px "Noto Sans JP", "Hiragino Kaku Gothic ProN", "Yu Gothic", sans-serif`;
const ydN = px => `700 ${px}px "Inter Tight", "Noto Sans JP", sans-serif`;
const ydMeasure = document.createElement("canvas").getContext("2d");
function ydW(t, font) { ydMeasure.font = font; return ydMeasure.measureText(String(t)).width; }
function ydFit(t, font, max) {
  t = String(t);
  if (ydW(t, font) <= max) return t;
  while (t.length > 1 && ydW(t + "…", font) > max) t = t.slice(0, -1);
  return t + "…";
}
// 2026-12-27 利用者「節とか点のフォントが合わないのが気に食わない」。
// Google Fonts の Noto Sans JP は字の範囲ごとにファイルが分かれていて、まだ読み込んでいない範囲の字は端末のフォントで描かれていた。
// 描いた字のうち読み込んでいないものを覚えておき、YD.loadNeeded で読み込んだあとに描き直す（index.html の drawPreviews）
YD.need = new Map();
function ydNeed(font, t) {
  try { if (document.fonts && !document.fonts.check(font, t)) YD.need.set(font, (YD.need.get(font) || "") + t); } catch (e) { /* 調べられない端末はそのまま */ }
}
YD.loadNeeded = async function () {
  if (!YD.need.size) return false;
  const jobs = [...YD.need].map(([f, t]) => document.fonts.load(f, [...new Set(t)].join("")));
  YD.need.clear();
  try { await Promise.all(jobs); } catch (e) { /* 読み込めなければ端末のフォントのまま */ }
  return true;
};
// 数字の幅をそろえて描く（2026-12-27 利用者「微妙に数字がそろってなくてガタガタしているように見える、特に人気とオッズ」）。
// Inter Tight は数字ごとに幅が違い、canvas では等幅の数字に切り替えられないため、0〜9 を一番広い数字の幅の枠に1字ずつ中央に置く
function ydNum(g, t, x, y, font, color, align) {
  t = String(t); g.font = font; g.fillStyle = color; ydNeed(font, t);
  const cell = Math.max(...[..."0123456789"].map(d => g.measureText(d).width));
  const ws = [...t].map(ch => /[0-9]/.test(ch) ? cell : g.measureText(ch).width), w = ws.reduce((a, b) => a + b, 0);
  let cx = align === "right" ? x - w : align === "center" ? x - w / 2 : x;
  [...t].forEach((ch, i) => {
    const cw = g.measureText(ch).width;
    g.fillText(ch, /[0-9]/.test(ch) ? cx + (cell - cw) / 2 : cx, y);
    cx += ws[i];
  });
  return w;
}
function ydText(g, t, x, y, font, color, align) {
  g.font = font; g.fillStyle = color;
  ydNeed(font, String(t));
  const w = g.measureText(String(t)).width;
  g.fillText(String(t), align === "right" ? x - w : align === "center" ? x - w / 2 : x, y);
  return w;
}
function ydCanvas(H, paint) {
  const c = document.createElement("canvas");
  c.width = YD.W * YD.K; c.height = H * YD.K;
  const g = c.getContext("2d");
  g.scale(YD.K, YD.K);
  g.fillStyle = "#fff"; g.fillRect(0, 0, YD.W, H);
  paint(g);
  return c;
}
const ydLogos = {};
YD.loadLogos = async function (base) {
  await Promise.all(Y.TEAMS.map(t => new Promise(res => {
    const i = new Image();
    i.onload = () => { ydLogos[t.no] = i; res(); };
    i.onerror = () => res();
    i.src = base + t.logo;
  })));
};
// 枠番の四角
function ydFrame(g, no, x, y, s) {
  const t = Y.byNo[no];
  g.fillStyle = t.bg; g.fillRect(x, y, s, s);
  if (no === 1) { g.strokeStyle = "#9aa0a6"; g.lineWidth = 1; g.strokeRect(x + 0.5, y + 0.5, s - 1, s - 1); }
  ydText(g, no, x + s / 2, y + s * 0.74, ydN(Math.round(s * 0.62)), t.fg, "center");
}
// 組番（枠の四角を並べる。順番のある券種は「→」の代わりに細い横線でつなぐ）
function ydCombo(g, key, x, y, s, ordered) {
  key.split("-").map(Number).forEach((no, i) => {
    const xx = x + i * (s + (ordered ? 14 : 6));
    if (i && ordered) { g.fillStyle = YD.sub; g.fillRect(xx - 11, y + s / 2 - 1, 8, 2); }
    ydFrame(g, no, xx, y, s);
  });
}
function ydLogo(g, no, x, y, s) {
  if (ydLogos[no]) g.drawImage(ydLogos[no], x, y, s, s);
}
function ydHeader(g, kicker, title, sub) {
  g.fillStyle = YD.acc; g.fillRect(0, 0, YD.W, 10);
  ydText(g, kicker, YD.M, 62, ydF(700, 18), YD.sub);
  ydText(g, title, YD.M, 128, ydF(900, 52), YD.ink);
  if (sub) ydText(g, sub, YD.M, 170, ydF(500, 17), YD.sub);
}
function ydSection(g, title, y, x, w) {
  x = x ?? YD.M; w = w ?? YD.BW;
  ydText(g, title, x, y, ydF(700, 21), YD.ink);
  g.fillStyle = YD.ink; g.fillRect(x, y + 14, w, 2);
}
function ydFooter(g, H, note) {
  g.fillStyle = YD.line; g.fillRect(YD.M, H - 60, YD.BW, 1);
  ydText(g, note, YD.M, H - 30, ydF(400, 13), YD.sub);
  ydText(g, "PS予想企画　PREMIER SERIES 26-27", YD.W - YD.M, H - 30, ydF(400, 13), YD.sub, "right");
}
// 上位3チームの帯
function ydPodium(g, st, y) {
  const w = (YD.BW - 24) / 3;
  st.slice(0, 3).forEach((s, i) => {
    const x = YD.M + i * (w + 12);
    g.fillStyle = ydSoft(i + 1) || YD.soft; g.fillRect(x, y, w, 96);
    ydText(g, `${i + 1}着`, x + 18, y + 38, ydF(900, 26), ydRankColor(i + 1));
    ydFrame(g, s.team.no, x + 82, y + 16, 30);
    ydLogo(g, s.team.no, x + 122, y + 14, 34);
    ydText(g, ydFit(s.team.name, ydF(700, 17), w - 180), x + 164, y + 38, ydF(700, 17), YD.ink);
    if (s.w !== undefined) ydText(g, `${s.w}勝${s.l}敗　DIFF ${s.diff > 0 ? "+" : ""}${s.diff}　BP ${s.bp}${s.tie ? "　同順位あり" : ""}`, x + 18, y + 74, ydF(500, 14), YD.sub);
  });
}
const ydKindShort = k => Y.kindByKey[k].label;

// 買い目の形（組番1つ／ボックス／軸マルチ／フォーメーション）を枠の色の番号で描く。戻り値は描いた幅。
// draw が false なら幅だけ測る
function ydShape(g, bet, x, y, s, draw = true) {
  const sh = bet.shape, ordered = bet.kind && Y.kindByKey[bet.kind].ordered, gap = 3;
  const lab = (t, xx) => { const f = ydF(700, Math.round(s * 0.55)); if (draw) ydText(g, t, xx, y + s * 0.72, f, YD.sub); return ydW(t, f) + 6; };
  const frames = (arr, xx) => { arr.forEach((no, i) => draw && ydFrame(g, no, xx + i * (s + gap), y, s)); return arr.length * (s + gap) - gap; };
  if (!sh) { const f = ydF(500, 15); if (draw) ydText(g, bet.raw, x, y + s * 0.75, f, YD.ink); return ydW(bet.raw, f); }
  if (sh.type === "single") {
    const k = sh.key.split("-").map(Number);
    if (draw) ydCombo(g, sh.key, x, y, s, ordered);
    return k.length * s + (k.length - 1) * (ordered ? 14 : 6);
  }
  let w = 0;
  if (sh.type === "box") { w += lab("ボックス", x); w += frames(sh.teams, x + w); return w; }
  if (sh.type === "axis") { w += lab("軸", x); w += frames([sh.axis], x + w) + 12; w += lab("相手", x + w); w += frames(sh.teams, x + w); return w; }
  sh.cols.forEach((col, i) => {
    if (i) { if (draw) { g.fillStyle = "#9aa0a6"; g.fillRect(x + w + 6, y - 2, 2, s + 4); } w += 14; }
    w += frames(col, x + w);
  });
  return w;
}
// 文章を幅で折り返す（改行はそのまま）
function ydWrap(t, font, max) {
  const out = [];
  String(t || "").split(/\r?\n/).forEach(p => {
    let line = "";
    for (const ch of p) { if (ydW(line + ch, font) > max && line) { out.push(line); line = ch; } else line += ch; }
    out.push(line);
  });
  return out;
}


// ---- 途中経過（参加者の順位、上位 n 人） ----
YD.progress = function (S, n = 20) {
  const H = 1600, list = S.results.slice(0, n), RH = 52, y0 = 420;
  return ydCanvas(H, g => {
    ydHeader(g, `PS予想企画　${S.label}`, "途中経過", `この順位で終わった場合の払い戻しで並べています（参加 ${S.results.length}人）`);
    ydPodium(g, S.standings, 206);
    ydSection(g, `参加者の順位（上位${list.length}人）`, 360);
    const c = { rank: YD.M, name: YD.M + 70, pay: YD.M + 640, hit: YD.M + 700, best: YD.M + 800 };
    [["順位", c.rank], ["名前", c.name], ["払い戻し", c.pay, "right"], ["的中", c.hit], ["一番大きい的中", c.best]]
      .forEach(([t, x, al]) => ydText(g, t, x, y0 - 8, ydF(700, 13), YD.sub, al));
    list.forEach((r, i) => {
      const y = y0 + i * RH;
      if (r.rank <= 3) { g.fillStyle = ydSoft(r.rank); g.fillRect(YD.M, y, YD.BW, RH - 2); }
      ydText(g, r.rank, c.rank + 10, y + 35, ydN(24), ydRankColor(r.rank));
      ydText(g, ydFit(S.name(r, true), ydF(700, 19), 380), c.name, y + 34, ydF(700, 19), YD.ink);
      ydText(g, `${Y.fmt(r.score)}pt`, c.pay, y + 35, ydN(22), YD.ink, "right");
      ydText(g, r.hits.length ? `${r.hits.length}点` : "-", c.hit, y + 34, ydF(500, 16), YD.ink);
      if (r.best) {
        ydText(g, ydKindShort(r.best.kind), c.best, y + 34, ydF(700, 15), YD.ink);
        ydCombo(g, r.best.key, c.best + 64, y + 13, 24, Y.kindByKey[r.best.kind].ordered);
        ydText(g, `${Y.fmt(r.best.pay)}pt`, YD.W - YD.M - 8, y + 34, ydF(500, 15), YD.sub, "right");
      }
      g.fillStyle = YD.line; g.fillRect(YD.M, y + RH - 1, YD.BW, 1);
    });
    ydFooter(g, H, "払い戻し＝賭けたpt×オッズ。複勝・ワイドは支持率から計算した確定オッズ。非公開を選んだ人は名前を出していません。");
  });
};

// ---- 順位の推移 ----
YD.trend = function (S, n = 20) {
  const cps = S.trend.checkpoints, rows = S.trend.rows.slice(0, n), RH = 52, y0 = 300, H = Math.max(1600, y0 + rows.length * RH + 140);
  return ydCanvas(H, g => {
    ydHeader(g, "PS予想企画", "順位の推移", `各節の終了時点で、その順位で終わった場合の払い戻しによる順位（上位${rows.length}人）`);
    const nameW = 360, cw = (YD.BW - nameW - 160) / cps.length;
    ydText(g, "名前", YD.M, y0 - 14, ydF(700, 13), YD.sub);
    cps.forEach((c, j) => ydText(g, `第${c}節`, YD.M + nameW + j * cw + cw / 2, y0 - 14, ydF(700, 14), YD.sub, "center"));
    ydText(g, "最新の払い戻し", YD.W - YD.M, y0 - 14, ydF(700, 13), YD.sub, "right");
    rows.forEach((r, i) => {
      const y = y0 + i * RH;
      ydText(g, ydFit(r.name, ydF(700, 18), nameW - 20), YD.M, y + 34, ydF(700, 18), YD.ink);
      r.ranks.forEach((rk, j) => {
        const cx = YD.M + nameW + j * cw + cw / 2;
        if (rk && rk <= 3) { g.fillStyle = ydSoft(rk); g.fillRect(cx - 30, y + 8, 60, 36); }
        ydText(g, rk ? `${rk}位` : "-", cx, y + 34, ydN(20), ydRankColor(rk), "center");
      });
      ydText(g, `${Y.fmt(r.last)}pt`, YD.W - YD.M, y + 34, ydN(20), YD.ink, "right");
      g.fillStyle = YD.line; g.fillRect(YD.M, y + RH - 1, YD.BW, 1);
    });
    ydFooter(g, H, "非公開を選んだ人は名前を出していません。");
  });
};

// ---- 結果発表（JRA の結果のページのような形） ----
// 2026-12-27 利用者「着順のページと払い戻しのページは横に並べないほうがいい。JRAの結果発表ページを参考にしてほしい。
// 3,6,9,12節終了時の経過順位を表示してほしい。結果の方に。」で、着順・払戻金・払い戻しの上位を上から順に1列に並べた。
// 同日「通過順位は着順のところに出す項目の一つとして出してほしい」で、通過順位は着順の表の列にした（競馬の「通過」の列と同じ形）。
// S.passing（第3・6・9・12節の終了時点の順位）から、チームごとに順位の数字を細い四角で囲んで並べる。
// 同日「名前を経過順位にして、各数字はしかくでかこむ」「勝敗は9-3みたいな表記」「一番右に人気と単勝オッズ」「10倍台以下は赤色で」。
// 人気と単勝オッズは odds.json の単勝のもの。同日「一桁で分けろ」で、10倍未満を赤にする。
// 同日「結局勝敗が一番重要なことを理解して勝敗を先に出して」で、勝敗をチーム名のすぐ右に置いた
YD.board = function (S) {
  const RH = 50, BH = 46;
  const passing = S.passing || [];
  const passRank = no => passing.map(ps => ps.order.find(st => st.team.no === no)?.rank ?? "");
  const winPop = S.opts && S.opts.odds && S.opts.odds.win ? Y.popularity(S.opts.odds, "win") : {};
  const winOdds = no => S.opts && S.opts.odds ? Y.finalOdds(S.opts.odds, "win", String(no), [], S.opts.method, S.opts.overrides) : 0;
  const payRows = S.table.reduce((a, t) => a + t.rows.length, 0);
  const yStand = 236;
  const yPay = yStand + 76 + S.standings.length * RH + 50;
  const yTop = yPay + 76 + payRows * BH + 70;
  const H = yTop + 40 + 10 * 48 + 120;
  return ydCanvas(H, g => {
    ydHeader(g, "PS予想企画　PREMIER SERIES 26-27", S.final ? "結果発表" : `結果発表（${S.label}）`, S.final ? "最終順位と払い戻し" : "この時点の順位で終わった場合の払い戻し");
    if (S.final) {
      g.strokeStyle = YD.loss; g.lineWidth = 4;
      g.strokeRect(YD.W - YD.M - 150, 64, 150, 70);
      ydText(g, "確定", YD.W - YD.M - 75, 115, ydF(900, 40), YD.loss, "center");
    }
    const X = YD.M, R = YD.W - YD.M;
    // 着順（着、枠、チーム、勝敗、経過順位、W/L DIFF、BATTLE POINT、人気、単勝オッズ）
    ydSection(g, "着順", yStand);
    const cWin = X + 480, cPass = X + 540, PB = 22, cDiff = X + 760, cBp = X + 900, cWPop = X + 985, cOdds = R;
    const passW = passing.length * (PB + 4) - 4;
    [["着順", X + 8, "left"], ["枠", X + 82, "left"], ["チーム", X + 170, "left"], ["勝敗", cWin, "right"], [passing.length ? "経過順位" : "", cPass + passW / 2, "center"], ["W/L DIFF", cDiff, "right"], ["BATTLE POINT", cBp, "right"], ["人気", cWPop, "right"], ["単勝オッズ", cOdds, "right"]]
      .forEach(([t, xx, al]) => ydText(g, t, xx, yStand + 48, ydF(700, 13), YD.sub, al));
    S.standings.forEach((st, i) => {
      const y = yStand + 60 + i * RH;
      if (i < 3) { g.fillStyle = ydSoft(i + 1); g.fillRect(X, y, YD.BW, RH - 3); }
      ydText(g, `${i + 1}着`, X + 12, y + 33, ydF(900, 20), ydRankColor(i + 1));
      ydFrame(g, st.team.no, X + 80, y + 10, 28);
      ydLogo(g, st.team.no, X + 124, y + 8, 32);
      ydText(g, ydFit(st.team.name, ydF(700, 18), cWin - X - 230), X + 170, y + 32, ydF(700, 18), YD.ink);
      passRank(st.team.no).forEach((rk, k) => {
        const bx = cPass + k * (PB + 4), by = y + (RH - 3 - PB) / 2;
        g.strokeStyle = YD.sub; g.lineWidth = 1; g.strokeRect(bx + 0.5, by + 0.5, PB - 1, PB - 1);
        ydNum(g, rk, bx + PB / 2, by + 16, ydN(13), YD.sub, "center");
      });
      const od = winOdds(st.team.no);
      if (winPop[st.team.no] !== undefined) ydNum(g, `${winPop[st.team.no]}`, cWPop, y + 32, ydN(18), YD.ink, "right");
      if (od) ydNum(g, od.toFixed(1), cOdds, y + 32, ydN(18), od < 10 ? YD.loss : YD.ink, "right");
      if (st.w !== undefined) {
        ydNum(g, `${st.w}-${st.l}`, cWin, y + 32, ydN(20), YD.ink, "right");
        ydNum(g, `${st.diff > 0 ? "+" : ""}${st.diff}`, cDiff, y + 32, ydN(18), YD.ink, "right");
        ydNum(g, String(st.bp), cBp, y + 32, ydN(18), YD.ink, "right");
      }
      g.fillStyle = YD.line; g.fillRect(X, y + RH - 1, YD.BW, 1);
    });
    // 払戻金（券種、組番、払戻金、人気、的中した人数）
    ydSection(g, "払戻金", yPay);
    const cCombo = X + 150, cPay = X + 760, cPop = X + 900, cPeople = R;
    [["券種", X + 8, "left"], ["組番", cCombo, "left"], ["100ptあたりの払戻金", cPay, "right"], ["人気", cPop, "right"], ["的中した人数", cPeople, "right"]]
      .forEach(([t, xx, al]) => ydText(g, t, xx, yPay + 48, ydF(700, 13), YD.sub, al));
    let y = yPay + 60;
    S.table.forEach(t => {
      t.rows.forEach((r, j) => {
        if (j === 0) { g.fillStyle = YD.ink; g.fillRect(X, y, YD.BW, 1); ydText(g, t.kind.label, X + 8, y + 30, ydF(700, 18), YD.ink); }
        ydCombo(g, r.key, cCombo, y + 8, 30, t.kind.ordered);
        ydNum(g, `${Y.fmt(r.per100)}pt`, cPay, y + 31, ydN(22), YD.ink, "right");
        ydText(g, `${r.pop}人気`, cPop, y + 30, ydF(500, 15), YD.sub, "right");
        ydText(g, `${r.people}人`, cPeople, y + 30, ydF(700, 16), r.people ? YD.acc : YD.sub, "right");
        g.fillStyle = YD.line; g.fillRect(cCombo, y + BH - 1, R - cCombo, 1);
        y += BH;
      });
    });
    g.fillStyle = YD.ink; g.fillRect(X, y, YD.BW, 1);
    // 払い戻しの上位
    ydSection(g, "払い戻しの上位", yTop);
    S.results.slice(0, 10).forEach((r, i) => {
      const yy = yTop + 34 + i * 48;
      ydText(g, `${r.rank}位`, X + 4, yy + 32, ydN(22), ydRankColor(r.rank));
      ydText(g, ydFit(S.name(r, true), ydF(700, 19), 620), X + 90, yy + 31, ydF(700, 19), YD.ink);
      ydNum(g, `${Y.fmt(r.score)}pt`, R, yy + 32, ydN(22), YD.ink, "right");
      g.fillStyle = YD.line; g.fillRect(X, yy + 46, YD.BW, 1);
    });
    ydFooter(g, H, `参加 ${S.results.length}人。複勝・ワイドは支持率から計算した確定オッズ。非公開を選んだ人は名前を出していません。`);
  });
};

// ---- 払い戻しの一覧（的中した人。page は 0 から） ----
YD.payoutList = function (S, page, per = 22) {
  const hitters = S.results.filter(r => r.payout > 0);
  const list = hitters.slice(page * per, (page + 1) * per), pages = Math.max(1, Math.ceil(hitters.length / per));
  const H = 1600, RH = 58, y0 = 250;
  return ydCanvas(H, g => {
    ydHeader(g, `PS予想企画　${S.label}`, "払い戻し", `的中した ${hitters.length}人${pages > 1 ? `（${page + 1}/${pages}）` : ""}`);
    ydText(g, "順位", YD.M, y0 - 12, ydF(700, 13), YD.sub);
    ydText(g, "名前", YD.M + 70, y0 - 12, ydF(700, 13), YD.sub);
    ydText(g, "的中した買い目", YD.M + 420, y0 - 12, ydF(700, 13), YD.sub);
    ydText(g, "払い戻し", YD.W - YD.M, y0 - 12, ydF(700, 13), YD.sub, "right");
    list.forEach((r, i) => {
      const y = y0 + i * RH;
      ydText(g, r.rank, YD.M + 10, y + 36, ydN(22), ydRankColor(r.rank));
      ydText(g, ydFit(S.name(r, true), ydF(700, 18), 330), YD.M + 70, y + 35, ydF(700, 18), YD.ink);
      let x = YD.M + 420;
      const groups = {};
      r.hits.forEach(h => { const k = h.kind + ":" + h.key; groups[k] = groups[k] || { ...h, pay: 0, stake: 0 }; groups[k].pay += h.pay; groups[k].stake += h.stake; });
      Object.values(groups).sort((a, b) => b.pay - a.pay).forEach(h => {
        const need = 52 + h.key.split("-").length * 28 + 8;
        if (x + need > YD.W - YD.M - 150) return;
        ydText(g, ydKindShort(h.kind), x, y + 35, ydF(700, 14), YD.ink);
        x += ydW(ydKindShort(h.kind), ydF(700, 14)) + 6;
        h.key.split("-").forEach((no, k) => ydFrame(g, Number(no), x + k * 24, y + 17, 22));
        x += h.key.split("-").length * 24 + 16;
      });
      ydText(g, `${Y.fmt(r.payout)}pt`, YD.W - YD.M, y + 36, ydN(22), YD.ink, "right");
      g.fillStyle = YD.line; g.fillRect(YD.M, y + RH - 1, YD.BW, 1);
    });
    ydFooter(g, H, "非公開を選んだ人は名前を出していません。ボーナス点は含めていません。");
  });
};

// ---- 表彰 ----
YD.awards = function (S) {
  const H = 1600;
  return ydCanvas(H, g => {
    ydHeader(g, "PS予想企画　PREMIER SERIES 26-27", "表彰", S.final ? "最終順位による払い戻しで決定" : `${S.label}の順位で終わった場合`);
    // 総合 TOP3
    ydSection(g, "総合（払い戻しの合計）", 236);
    const w = (YD.BW - 24) / 3;
    S.awards.top.forEach((r, i) => {
      const x = YD.M + i * (w + 12), y = 268;
      g.fillStyle = ydSoft(r.rank) || YD.soft; g.fillRect(x, y, w, 210);
      ydText(g, ["優勝", "準優勝", "3位"][i] ?? `${r.rank}位`, x + 24, y + 48, ydF(900, 30), ydRankColor(r.rank));
      ydText(g, ydFit(S.name(r, true), ydF(700, 22), w - 48), x + 24, y + 104, ydF(700, 22), YD.ink);
      ydText(g, `${Y.fmt(r.score)}pt`, x + 24, y + 160, ydN(36), YD.acc);
      if (r.best) ydText(g, `${ydKindShort(r.best.kind)} ${Y.comboLabel(r.best.key)} を的中`, x + 24, y + 192, ydF(500, 14), YD.sub);
    });
    // 部門賞
    ydSection(g, "部門賞", 530);
    const cards = S.awards.special;
    cards.forEach((c, i) => {
      const x = YD.M + (i % 2) * (YD.BW / 2 + 6), y = 562 + Math.floor(i / 2) * 230, cw = YD.BW / 2 - 6;
      g.fillStyle = YD.soft; g.fillRect(x, y, cw, 214);
      g.fillStyle = YD.acc; g.fillRect(x, y, 6, 214);
      ydText(g, c.title, x + 26, y + 42, ydF(900, 24), YD.acc);
      ydText(g, c.desc, x + 26, y + 72, ydF(500, 14), YD.sub);
      c.lines.slice(0, 3).forEach((l, j) => {
        ydText(g, ydFit(l.name, ydF(700, 19), cw - 220), x + 26, y + 116 + j * 34, ydF(700, 19), YD.ink);
        ydText(g, l.value, x + cw - 24, y + 116 + j * 34, ydF(700, 17), YD.ink, "right");
      });
      if (!c.lines.length) ydText(g, "該当なし", x + 26, y + 116, ydF(500, 18), YD.sub);
      if (c.lines.length > 3) ydText(g, `ほか${c.lines.length - 3}人`, x + 26, y + 200, ydF(500, 13), YD.sub);
    });
    ydFooter(g, H, "非公開を選んだ人は名前を出していません。");
  });
};

// ---- 一人分の買い目と払い戻し（個人ページ） ----
// showName が false で、その人が「非公開」なら名前を出さない
YD.sheet = function (S, r, showName) {
  const lines = Y.sheet(r.sub, S.opts);
  const name = r.sub.publish || showName ? r.sub.name : "非公開の参加者";
  const RH = 46, y0 = 480, H = Math.max(1200, y0 + lines.length * RH + 150);
  return ydCanvas(H, g => {
    ydHeader(g, `PS予想企画　${S.label}`, ydFit(name, ydF(900, 52), YD.BW - 330), "買い目と払い戻し");
    g.fillStyle = YD.soft; g.fillRect(YD.W - YD.M - 300, 40, 300, 150);
    g.fillStyle = YD.acc; g.fillRect(YD.W - YD.M - 300, 40, 8, 150);
    ydText(g, `${r.rank}位　払い戻し`, YD.W - YD.M - 270, 78, ydF(700, 15), YD.sub);
    const sw = ydText(g, Y.fmt(r.score), YD.W - YD.M - 270, 146, ydN(56), YD.acc);
    ydText(g, "pt", YD.W - YD.M - 270 + sw + 8, 146, ydF(700, 20), YD.acc);
    ydText(g, `使ったpt ${Y.fmt(r.sub.spent)}　回収率 ${Math.round(r.roi * 100)}%${r.bonus ? `　ボーナス ${Y.fmt(r.bonus)}pt` : ""}`, YD.W - YD.M - 270, 178, ydF(500, 13), YD.sub);
    if (r.sub.marks) ydText(g, ydFit(`印　${r.sub.marks}`, ydF(500, 17), YD.BW - 340), YD.M, 214, ydF(500, 17), YD.ink);
    ydPodium(g, S.standings, 246);
    ydSection(g, `買い目（${lines.length}件）`, y0 - 60);
    [["券種", YD.M], ["買い目", YD.M + 110], ["点数", YD.M + 590, "right"], ["pt", YD.M + 700, "right"], ["的中", YD.M + 740], ["払い戻し", YD.W - YD.M, "right"]]
      .forEach(([t, x, al]) => ydText(g, t, x, y0 - 12, ydF(700, 13), YD.sub, al));
    lines.forEach((l, i) => {
      const y = y0 + i * RH, b = l.bet;
      if (l.pay) { g.fillStyle = YD.accSoft; g.fillRect(YD.M, y, YD.BW, RH - 2); }
      ydText(g, b.kind ? Y.kindByKey[b.kind].label : "?", YD.M + 4, y + 30, ydF(700, 16), YD.ink);
      const s0 = Math.min(26, 26 * 450 / Math.max(450, ydShape(g, b, 0, 0, 26, false)));
      ydShape(g, b, YD.M + 110, y + 23 - s0 / 2, s0);
      ydText(g, l.combos.length, YD.M + 590, y + 30, ydN(17), YD.ink, "right");
      ydText(g, Y.fmt(l.spent), YD.M + 700, y + 30, ydN(17), YD.ink, "right");
      let hx = YD.M + 740;
      l.hits.slice(0, 2).forEach(h => {
        h.key.split("-").forEach((no, k) => ydFrame(g, Number(no), hx + k * 24, y + 12, 22));
        hx += h.key.split("-").length * 24 + 10;
        hx += ydText(g, `${h.odds.toFixed(1)}倍`, hx, y + 30, ydF(500, 13), YD.sub) + 12;
      });
      if (l.hits.length > 2) ydText(g, `ほか${l.hits.length - 2}`, hx, y + 30, ydF(500, 13), YD.sub);
      ydText(g, l.pay ? `${Y.fmt(l.pay)}pt` : "-", YD.W - YD.M, y + 30, ydN(19), l.pay ? YD.acc : YD.sub, "right");
      g.fillStyle = YD.line; g.fillRect(YD.M, y + RH - 1, YD.BW, 1);
    });
    ydFooter(g, H, "払い戻し＝賭けたpt×オッズ（1点のpt×的中した組番のオッズ）。");
  });
};

// ---- 記事に貼る用（予想・的中額・コメント） ----
// opt.showName: 非公開の人でも名前とコメントを出す（本人の了解がある場合など） / opt.feedback: 企画への感想も入れる
YD.article = function (S, r, opt = {}) {
  const sub = r.sub, open = sub.publish || opt.showName;
  const lines = Y.sheet(sub, S.opts);
  const marks = Y.parseMarks(sub.marks);
  const TF = ydF(400, 18), TW = YD.BW - 56;
  const cm = open && sub.comment ? ydWrap(sub.comment, TF, TW) : [];
  const fb = open && opt.feedback && sub.feedback ? ydWrap(sub.feedback, TF, TW) : [];
  const S0 = 24;
  const widths = lines.map(l => ydShape(null, l.bet, 0, 0, S0, false));
  const two = lines.length > 12 && Math.max(...widths) <= 250;
  const RH = 44, rows = two ? Math.ceil(lines.length / 2) : lines.length;
  let y = 236;
  const yMarks = y; if (marks.length) y += 66;
  const yCm = y; if (cm.length) y += 64 + cm.length * 32 + 56;
  const yFb = y; if (fb.length) y += 64 + fb.length * 32 + 56;
  const yBets = y; y += 70 + rows * RH;
  const yRes = y + 10; y += 70;
  const H = y + 90;
  return ydCanvas(H, g => {
    g.fillStyle = YD.acc; g.fillRect(0, 0, YD.W, 10);
    ydText(g, "PS予想企画　参加者の予想", YD.M, 62, ydF(700, 18), YD.sub);
    ydText(g, ydFit(open ? sub.name : "非公開の参加者", ydF(900, 50), YD.BW - 360), YD.M, 128, ydF(900, 50), YD.ink);
    if (open && sub.x) ydText(g, sub.x.startsWith("@") || sub.x.startsWith("＠") ? sub.x : "@" + sub.x, YD.M, 170, ydF(500, 18), YD.sub);
    // 的中額
    const bx = YD.W - YD.M - 330;
    g.fillStyle = r.payout ? YD.accSoft : YD.soft; g.fillRect(bx, 36, 330, 170);
    g.fillStyle = YD.acc; g.fillRect(bx, 36, 8, 170);
    ydText(g, "的中額", bx + 30, 74, ydF(700, 16), YD.sub);
    const w = ydText(g, Y.fmt(r.payout), bx + 30, 144, ydN(58), r.payout ? YD.acc : YD.sub);
    ydText(g, "pt", bx + 38 + w, 144, ydF(700, 20), r.payout ? YD.acc : YD.sub);
    ydText(g, `${r.rank}位 / ${S.results.length}人　回収率 ${Math.round(r.roi * 100)}%`, bx + 30, 180, ydF(500, 14), YD.sub);
    // 印
    if (marks.length) {
      let x = YD.M;
      ydText(g, "印", x, yMarks + 34, ydF(700, 16), YD.sub); x += 40;
      marks.forEach(m => {
        x += ydText(g, m.mark, x, yMarks + 36, ydF(900, 26), YD.ink) + 6;
        ydFrame(g, m.no, x, yMarks + 10, 32); x += 40;
        x += ydText(g, Y.byNo[m.no].tag, x, yMarks + 35, ydF(700, 18), YD.ink) + 28;
      });
    }
    const block = (title, ls, yy) => {
      ydSection(g, title, yy + 24);
      g.fillStyle = YD.soft; g.fillRect(YD.M, yy + 52, YD.BW, ls.length * 32 + 28);
      ls.forEach((l, i) => ydText(g, l, YD.M + 28, yy + 52 + 36 + i * 32, TF, YD.ink));
    };
    if (cm.length) block("コメント", cm, yCm);
    if (fb.length) block("企画への感想", fb, yFb);
    // 予想
    ydSection(g, `予想（買い目 ${lines.length}件・${Y.fmt(sub.spent)}pt）`, yBets + 24);
    const colW = two ? (YD.BW - 24) / 2 : YD.BW;
    lines.forEach((l, i) => {
      const col = two ? Math.floor(i / rows) : 0, row = two ? i % rows : i;
      const x = YD.M + col * (colW + 24), yy = yBets + 50 + row * RH;
      if (l.pay) { g.fillStyle = YD.accSoft; g.fillRect(x, yy, colW, RH - 2); }
      ydText(g, ydKindShort(l.bet.kind), x + 6, yy + 29, ydF(700, 15), YD.ink);
      const sw = widths[i], maxS = two ? 250 : colW - 330, s0 = sw > maxS ? S0 * maxS / sw : S0;
      ydShape(g, l.bet, x + 70, yy + 21 - s0 / 2, s0);
      ydText(g, `${Y.fmt(l.spent)}pt`, x + colW - (two ? 118 : 170), yy + 29, ydF(500, 15), YD.sub, "right");
      ydText(g, l.pay ? `${Y.fmt(l.pay)}pt` : "", x + colW - 8, yy + 29, ydN(18), YD.acc, "right");
      g.fillStyle = YD.line; g.fillRect(x, yy + RH - 1, colW, 1);
    });
    // 計算に使った着順
    let x = YD.M;
    x += ydText(g, `${S.label}の着順`, x, yRes + 30, ydF(700, 15), YD.sub) + 18;
    S.standings.slice(0, 3).forEach((st, i) => {
      x += ydText(g, `${i + 1}着`, x, yRes + 30, ydF(700, 15), YD.ink) + 8;
      ydFrame(g, st.team.no, x, yRes + 10, 26); x += 34;
      x += ydText(g, st.team.tag, x, yRes + 30, ydF(700, 15), YD.ink) + 24;
    });
    ydFooter(g, H, "的中額＝的中した買い目の 1点のpt×オッズ の合計。緑の行が的中。");
  });
};

// ---- 優勝の可能性（残り試合のシミュレーション） ----
YD.sim = function (S, R, n = 12) {
  const H = 1600, pct = v => `${(v * 100).toFixed(1)}%`;
  return ydCanvas(H, g => {
    ydHeader(g, `PS予想企画　${S.label}`, "優勝の可能性", R.fixedAll ? "残り試合の結果を決めた場合" : `残り${R.remaining}試合を${Y.fmt(R.runs)}回シミュレーションした結果`);
    // チームの着順の確率
    ydSection(g, "チームの最終順位の確率", 236);
    const cw = (YD.BW - 200) / 4;
    ["1着", "2着", "3着", "3着以内"].forEach((t, j) => ydText(g, t, YD.M + 200 + j * cw + cw - 10, 282, ydF(700, 13), YD.sub, "right"));
    R.teams.slice(0, 6).forEach((t, i) => {
      const y = 292 + i * 46;
      ydFrame(g, t.team.no, YD.M, y + 8, 28);
      ydLogo(g, t.team.no, YD.M + 38, y + 6, 32);
      ydText(g, t.team.tag, YD.M + 80, y + 30, ydF(700, 17), YD.ink);
      const vals = [t.pos[0], t.pos[1], t.pos[2], t.pos[0] + t.pos[1] + t.pos[2]];
      vals.forEach((v, j) => {
        const x = YD.M + 200 + j * cw;
        g.fillStyle = YD.soft; g.fillRect(x + 6, y + 12, cw - 90, 18);
        g.fillStyle = YD.acc; g.globalAlpha = j === 3 ? 0.45 : 0.8; g.fillRect(x + 6, y + 12, (cw - 90) * v, 18); g.globalAlpha = 1;
        ydText(g, pct(v), x + cw - 10, y + 30, ydN(17), YD.ink, "right");
      });
      g.fillStyle = YD.line; g.fillRect(YD.M, y + 45, YD.BW, 1);
    });
    // 参加者
    const y0 = 292 + 6 * 46 + 70;
    ydSection(g, `参加者の優勝の可能性（上位${Math.min(n, R.people.length)}人）`, y0);
    const c = { name: YD.M + 60, win: YD.M + 620, top3: YD.M + 780, avg: YD.M + 960, max: YD.W - YD.M };
    [["名前", c.name], ["優勝", c.win, "right"], ["3位以内", c.top3, "right"], ["払い戻しの見込み", c.avg, "right"], ["最大", c.max, "right"]]
      .forEach(([t, x, al]) => ydText(g, t, x, y0 + 46, ydF(700, 13), YD.sub, al));
    R.people.slice(0, n).forEach((p, i) => {
      const y = y0 + 56 + i * 50;
      if (i < 3) { g.fillStyle = ydSoft(i + 1); g.fillRect(YD.M, y, YD.BW, 48); }
      ydText(g, i + 1, YD.M + 10, y + 33, ydN(20), ydRankColor(i + 1));
      ydText(g, ydFit(S.name({ sub: p.sub }, true), ydF(700, 18), 460), c.name, y + 32, ydF(700, 18), YD.ink);
      ydText(g, pct(p.win), c.win, y + 33, ydN(20), YD.acc, "right");
      ydText(g, pct(p.top3), c.top3, y + 33, ydN(18), YD.ink, "right");
      ydText(g, `${Y.fmt(Math.round(p.avg))}pt`, c.avg, y + 33, ydF(500, 15), YD.ink, "right");
      ydText(g, `${Y.fmt(p.max)}pt`, c.max, y + 33, ydF(500, 15), YD.sub, "right");
      g.fillStyle = YD.line; g.fillRect(YD.M, y + 48, YD.BW, 1);
    });
    ydFooter(g, H, "1試合はBATTLE4つ（2-2ならBATTLE5）。バトルの勝ち負けは各チームのここまでのバトル勝率から決めた。");
  });
};

// ---- 予想の傾向 ----
// ---- 第1節の開始前と開始後の全券種の売り上げ（2026-12-28 利用者「前後の比較は予想の傾向みたいにグラフで出して」） ----
// R は Y.beforeAfter の結果。チームごとに開始前（灰）と開始後（緑）の割合を2本の横棒で並べ、右に割合の差を出す
YD.firstAll = function (S, R) {
  const B = R.before.all, A = R.after.all, X = YD.M, Rt = YD.W - YD.M;
  const tb = Y.TEAMS.reduce((a, t) => a + B[t.no], 0), ta = Y.TEAMS.reduce((a, t) => a + A[t.no], 0);
  const rows = Y.TEAMS.map(t => ({ t, sb: tb ? B[t.no] / tb * 100 : 0, sa: ta ? A[t.no] / ta * 100 : 0 })).sort((p, q) => q.sb - p.sb);
  const max = Math.max(1, ...rows.flatMap(r => [r.sb, r.sa]));
  const RH = 80, yTop = 236, H = yTop + 76 + rows.length * RH + 110;
  const GRAY = "#a9afb5";
  return ydCanvas(H, g => {
    ydHeader(g, "PS予想企画　PREMIER SERIES 26-27", "第1節の前と後", "全券種の売り上げのうち、各チームに集まった割合");
    ydSection(g, "全券種の売り上げの割合", yTop);
    // 凡例
    g.fillStyle = GRAY; g.fillRect(Rt - 250, yTop - 15, 16, 16); ydText(g, "開始前", Rt - 228, yTop, ydF(700, 14), YD.sub);
    g.fillStyle = YD.acc; g.fillRect(Rt - 150, yTop - 15, 16, 16); ydText(g, "開始後", Rt - 128, yTop, ydF(700, 14), YD.sub);
    const bx = X + 170, bw = Rt - 300 - bx, cPct = Rt - 140, cDiff = Rt;
    ydText(g, "割合の差", cDiff, yTop + 48, ydF(700, 13), YD.sub, "right");
    rows.forEach((r, i) => {
      const y = yTop + 60 + i * RH;
      ydFrame(g, r.t.no, X, y + 24, 28);
      ydLogo(g, r.t.no, X + 38, y + 22, 32);
      ydText(g, r.t.tag, X + 80, y + 46, ydF(700, 17), YD.ink);
      g.fillStyle = GRAY; g.fillRect(bx, y + 14, bw * r.sb / max, 22);
      g.fillStyle = YD.acc; g.fillRect(bx, y + 42, bw * r.sa / max, 22);
      ydNum(g, `${r.sb.toFixed(1)}%`, cPct, y + 32, ydN(17), YD.sub, "right");
      ydNum(g, `${r.sa.toFixed(1)}%`, cPct, y + 60, ydN(17), YD.ink, "right");
      const d = r.sa - r.sb;
      ydNum(g, `${d > 0 ? "+" : ""}${d.toFixed(1)}`, cDiff, y + 48, ydN(24), d > 0 ? YD.acc : d < 0 ? YD.loss : YD.sub, "right");
      g.fillStyle = YD.line; g.fillRect(X, y + RH - 1, YD.BW, 1);
    });
    ydFooter(g, H, `開始前 ${R.before.n}人 ${Y.fmt(R.before.pt)}pt、開始後 ${R.after.n}人 ${Y.fmt(R.after.pt)}pt。第1節は2026年7月11日13:00開始。買い目のptは組番のチームで等分。`);
  });
};

YD.trends = function (S, T) {
  const H = 1600;
  return ydCanvas(H, g => {
    ydHeader(g, "PS予想企画　PREMIER SERIES 26-27", "予想の傾向", `参加 ${T.n}人の買い目から`);
    ydSection(g, "チームごとの支持", 236);
    const cols = [["本命◎", "honmei", "人"], ["買い目に入れた人", "inBets", "人"], ["1着に置いたpt", "firstPt", "pt"]];
    const cw = (YD.BW - 170) / cols.length;
    cols.forEach(([t], j) => ydText(g, t, YD.M + 170 + j * cw + cw - 10, 282, ydF(700, 13), YD.sub, "right"));
    const maxOf = Object.fromEntries(cols.map(([, k]) => [k, Math.max(1, ...T.teams.map(x => x[k]))]));
    [...T.teams].sort((a, b) => b.firstPt - a.firstPt).forEach((x, i) => {
      const y = 292 + i * 48;
      ydFrame(g, x.team.no, YD.M, y + 9, 28);
      ydLogo(g, x.team.no, YD.M + 38, y + 7, 32);
      ydText(g, x.team.tag, YD.M + 80, y + 31, ydF(700, 17), YD.ink);
      cols.forEach(([, k, u], j) => {
        const xx = YD.M + 170 + j * cw;
        g.fillStyle = YD.soft; g.fillRect(xx + 6, y + 13, cw - 120, 18);
        g.fillStyle = YD.acc; g.globalAlpha = 0.8; g.fillRect(xx + 6, y + 13, (cw - 120) * x[k] / maxOf[k], 18); g.globalAlpha = 1;
        ydText(g, `${Y.fmt(x[k])}${u}`, xx + cw - 10, y + 31, ydF(700, 16), YD.ink, "right");
      });
      g.fillStyle = YD.line; g.fillRect(YD.M, y + 47, YD.BW, 1);
    });
    const y1 = 292 + 8 * 48 + 64;
    ydSection(g, "券種ごと", y1);
    const kw = YD.BW / 7;
    T.kinds.forEach((k, j) => {
      const x = YD.M + j * kw;
      ydText(g, k.kind.label, x + kw / 2, y1 + 54, ydF(700, 16), YD.ink, "center");
      ydText(g, `${k.people}人`, x + kw / 2, y1 + 92, ydN(26), YD.acc, "center");
      ydText(g, `${Y.fmt(k.pt)}pt`, x + kw / 2, y1 + 120, ydF(500, 14), YD.sub, "center");
    });
    const y2 = y1 + 180;
    ydSection(g, "ptが多く集まった組番", y2);
    ["trifecta", "trio", "quinella"].forEach((key, j) => {
      const k = T.kinds.find(x => x.kind.key === key), x = YD.M + j * (YD.BW / 3 + 4), w = YD.BW / 3 - 12;
      ydText(g, k.kind.label, x, y2 + 50, ydF(700, 16), YD.ink);
      k.top.forEach((c, i) => {
        const y = y2 + 66 + i * 42;
        ydCombo(g, c.key, x, y + 6, 26, k.kind.ordered);
        ydText(g, `${Y.fmt(c.pt)}pt`, x + w, y + 26, ydF(500, 15), YD.ink, "right");
        g.fillStyle = YD.line; g.fillRect(x, y + 40, w, 1);
      });
    });
    ydFooter(g, H, `印を付けた人 ${T.marked}人、20,000ptを使い切った人 ${T.full}人、1人あたりの買い目 平均${T.avgPoints.toFixed(1)}点。`);
  });
};

// ---- コメント集（公開OKの人。1枚に入るだけ入れ、入らなければ次の枚へ） ----
YD.commentPages = function (S, list) {
  const H = 1600, TF = ydF(400, 17), top = 220, bottom = H - 90, cards = [];
  list.forEach(r => {
    const lines = ydWrap(r.sub.comment, TF, YD.BW - 60);
    cards.push({ r, lines, h: 52 + lines.length * 29 + 14 });
  });
  const pages = [[]]; let y = top;
  cards.forEach(c => {
    if (y + c.h > bottom && pages[pages.length - 1].length) { pages.push([]); y = top; }
    pages[pages.length - 1].push(c); y += c.h + 14;
  });
  return pages.map((pg, pi) => ydCanvas(H, g => {
    ydHeader(g, "PS予想企画　PREMIER SERIES 26-27", "参加者のコメント", pages.length > 1 ? `${pi + 1} / ${pages.length}` : "");
    let yy = top;
    pg.forEach(c => {
      g.fillStyle = YD.soft; g.fillRect(YD.M, yy, YD.BW, c.h);
      g.fillStyle = YD.acc; g.fillRect(YD.M, yy, 6, c.h);
      ydText(g, ydFit(c.r.sub.name, ydF(700, 18), 600), YD.M + 28, yy + 36, ydF(700, 18), YD.ink);
      const ms = Y.parseMarks(c.r.sub.marks);
      let mx = YD.W - YD.M - 24;
      [...ms].reverse().forEach(m => { mx -= 26; ydFrame(g, m.no, mx, yy + 16, 24); mx -= ydW(m.mark, ydF(900, 18)) + 4; ydText(g, m.mark, mx, yy + 35, ydF(900, 18), YD.ink); mx -= 10; });
      c.lines.forEach((l, i) => ydText(g, l, YD.M + 28, yy + 66 + i * 29, TF, YD.ink));
      yy += c.h + 14;
    });
    ydFooter(g, H, "掲載を許可した人のコメントです。");
  }));
};

// ---- ZIP（無圧縮。PNG はもともと圧縮済み） ----
// 1位・2位・3位の色（金・銀・銅。2026-12-23〜）。枠番の色（四角）と混ざらないよう、順位は丸と行の地の色で示す。
// bg は丸の塗り、soft は行の地、text は順位の文字
YD.MEDAL = { 1: { bg: "#E5BE3C", soft: "#FBF4DC", text: "#8C6A00", fg: "#3A2C00" }, 2: { bg: "#B9BEC4", soft: "#F1F2F4", text: "#5F656C", fg: "#23272B" }, 3: { bg: "#C98A55", soft: "#F8ECE1", text: "#94562A", fg: "#FFFFFF" } };
const ydSoft = n => (YD.MEDAL[n] || {}).soft;
const ydRankColor = n => (YD.MEDAL[n] || {}).text || YD.ink;

const YD_CRC = (() => { const t = []; for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
function ydCrc32(u8) { let c = 0xffffffff; for (let i = 0; i < u8.length; i++) c = YD_CRC[(c ^ u8[i]) & 0xff] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; }
YD.zip = function (files) {
  const enc = new TextEncoder(), parts = [], central = [];
  let offset = 0;
  files.forEach(f => {
    const name = enc.encode(f.name), crc = ydCrc32(f.data), size = f.data.length;
    const h = new DataView(new ArrayBuffer(30));
    h.setUint32(0, 0x04034b50, true); h.setUint16(4, 20, true); h.setUint16(6, 0x0800, true);
    h.setUint32(14, crc, true); h.setUint32(18, size, true); h.setUint32(22, size, true); h.setUint16(26, name.length, true);
    parts.push(new Uint8Array(h.buffer), name, f.data);
    const c = new DataView(new ArrayBuffer(46));
    c.setUint32(0, 0x02014b50, true); c.setUint16(4, 20, true); c.setUint16(6, 20, true); c.setUint16(8, 0x0800, true);
    c.setUint32(16, crc, true); c.setUint32(20, size, true); c.setUint32(24, size, true); c.setUint16(28, name.length, true);
    c.setUint32(42, offset, true);
    central.push(new Uint8Array(c.buffer), name);
    offset += 30 + name.length + size;
  });
  const csize = central.reduce((a, p) => a + p.length, 0);
  const e = new DataView(new ArrayBuffer(22));
  e.setUint32(0, 0x06054b50, true); e.setUint16(8, files.length, true); e.setUint16(10, files.length, true);
  e.setUint32(12, csize, true); e.setUint32(16, offset, true);
  return new Blob([...parts, ...central, new Uint8Array(e.buffer)], { type: "application/zip" });
};
YD.bytes = c => new Promise(res => c.toBlob(b => b.arrayBuffer().then(a => res(new Uint8Array(a))), "image/png"));
YD.downloadBlob = function (blob, name) {
  const url = URL.createObjectURL(blob), a = document.createElement("a");
  a.href = url; a.download = name; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
};

YD.download = function (canvas, name) {
  canvas.toBlob(b => {
    const url = URL.createObjectURL(b), a = document.createElement("a");
    a.href = url; a.download = name; document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  }, "image/png");
};
