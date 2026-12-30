// チーム成績の画像（team-card.html）。canvas に描いて PNG にする。
// 集計は team-stats.js（team.html と共通）なので、チーム戦績ページの数字と必ず一致する。
// 色は白地に深緑（#00463c）を基調にする（2026-12-22 利用者の希望。目標配分の画像の色合い）。

const TC = {
  W: 1200, M: 64, K: 2,
  acc: "#00463c", accSoft: "#e6f0ec", ink: "#121212", sub: "#5b6168", line: "#e2e4e7",
  soft: "#f4f6f5", loss: "#c8371e", lossBar: "#d3d7db",
};
TC.BW = TC.W - TC.M * 2;
const TC_CLASSES = ["エルフ", "ロイヤル", "ウィッチ", "ドラゴン", "ナイトメア", "ビショップ", "ネメシス"];

const tcF = (w, px) => `${w} ${px}px "Noto Sans JP", "Hiragino Kaku Gothic ProN", "Yu Gothic", sans-serif`;
const tcN = (px) => `700 ${px}px "Inter Tight", "Noto Sans JP", sans-serif`;
const tcMeasure = document.createElement("canvas").getContext("2d");
function tcW(text, font) { tcMeasure.font = font; return tcMeasure.measureText(text).width; }
function tcFit(text, font, max) {
  text = String(text);
  if (tcW(text, font) <= max) return text;
  while (text.length > 1 && tcW(text + "…", font) > max) text = text.slice(0, -1);
  return text + "…";
}
function tcRate(r) { const n = r.w + r.l; return n ? Math.round(r.w / n * 100) + "%" : "-"; }
function tcRecord(r) { return `${r.w}勝${r.l}敗`; }
function tcToday() { const d = new Date(); return `${d.getFullYear()}年${d.getMonth() + 1}月${d.getDate()}日`; }

// 画像の読み込み（ロゴ・クラスアイコン・選手写真）。失敗したものは null にして、描く側で代わりを出す
const tcImageCache = {};
function tcImage(src) {
  if (!src) return Promise.resolve(null);
  if (!tcImageCache[src]) {
    tcImageCache[src] = new Promise(resolve => {
      const img = new Image();
      const timer = setTimeout(() => resolve(null), 8000);
      img.onload = () => { clearTimeout(timer); resolve(img); };
      img.onerror = () => { clearTimeout(timer); resolve(null); };
      img.src = src;
    });
  }
  return tcImageCache[src];
}
async function tcLoadAssets(players, images) {
  const out = { logo: {}, cls: {}, avatar: {} };
  const jobs = [];
  Object.entries(TEAM_LOGO_FILES).forEach(([t, f]) => jobs.push(tcImage(`images/teams/${f}`).then(i => { out.logo[t] = i; })));
  TC_CLASSES.forEach(c => jobs.push(tcImage(`images/classes/${CLASS_ICONS[c]}`).then(i => { out.cls[c] = i; })));
  players.forEach(p => jobs.push(tcImage(images[p.player_name]).then(i => { out.avatar[p.player_name] = i; })));
  await Promise.all(jobs);
  return out;
}

function tcCanvas(H, paint) {
  const c = document.createElement("canvas");
  c.width = TC.W * TC.K; c.height = H * TC.K;
  const g = c.getContext("2d");
  g.scale(TC.K, TC.K);
  g.fillStyle = "#fff"; g.fillRect(0, 0, TC.W, H);
  paint(g);
  return c;
}
function tcText(g, text, x, y, font, color, align) {
  g.font = font; g.fillStyle = color;
  const w = g.measureText(text).width;
  g.fillText(text, align === "right" ? x - w : align === "center" ? x - w / 2 : x, y);
  return w;
}
function tcLogo(g, assets, team, x, y, size) {
  const img = assets.logo[team];
  if (img) { g.drawImage(img, x, y, size, size); return; }
  g.fillStyle = TEAM_COLORS[team] || "#888"; g.fillRect(x, y, size, size);
  tcText(g, team, x + size / 2, y + size / 2 + 5, tcF(700, Math.round(size / 3.2)), "#fff", "center");
}
function tcClassIcon(g, assets, cls, x, y, size) {
  const img = assets.cls[cls];
  if (img) {
    // アイコンは 374x280 の横長。縦横比を保って正方形の枠の中央に置く
    const r = img.naturalWidth && img.naturalHeight ? img.naturalWidth / img.naturalHeight : 1;
    const w = r >= 1 ? size : size * r, h = r >= 1 ? size / r : size;
    g.drawImage(img, x + (size - w) / 2, y + (size - h) / 2, w, h);
  } else {
    tcText(g, cls.slice(0, 1), x + size / 2, y + size * 0.75, tcF(700, size * 0.7), TC.sub, "center");
  }
}
function tcAvatar(g, assets, player, x, y, size) {
  const img = assets.avatar[player.player_name];
  g.save();
  g.beginPath(); g.arc(x + size / 2, y + size / 2, size / 2, 0, Math.PI * 2); g.clip();
  if (img) {
    const s = Math.min(img.naturalWidth, img.naturalHeight);
    g.drawImage(img, (img.naturalWidth - s) / 2, (img.naturalHeight - s) / 2, s, s, x, y, size, size);
  } else {
    g.fillStyle = TEAM_COLORS[player.team_tag] || "#888"; g.fillRect(x, y, size, size);
    tcText(g, (player.player_name || "?").charAt(0), x + size / 2, y + size * 0.66, tcF(700, size * 0.45), "#fff", "center");
  }
  g.restore();
}
// 使ったクラスを、回数の多い順にアイコンで並べ、右下に回数を小さく添える（1回でも付ける）。
// 欄の幅はアイコン7個分で、7クラス全部使っても必ず収まる（2026-12-22〜。以前は「×3」を横に書いていたため、
// 5クラスを超えると欄からはみ出す分が描かれずに抜けていた）。slot は1クラス分の幅
function tcUsedClasses(g, assets, used, x, y, slot) {
  const size = Math.min(30, slot - 6);
  TC_CLASSES.filter(c => used[c])
    .sort((a, b) => used[b] - used[a] || TC_CLASSES.indexOf(a) - TC_CLASSES.indexOf(b))
    .forEach((c, i) => {
      const ix = x + i * slot;
      tcClassIcon(g, assets, c, ix, y, size);
      const t = String(used[c]), font = tcN(13);
      g.font = font;
      const tx = ix + size + 3 - g.measureText(t).width, ty = y + size + 4;
      g.lineWidth = 4; g.strokeStyle = "#fff"; g.lineJoin = "round";
      g.strokeText(t, tx, ty);
      g.fillStyle = TC.ink; g.fillText(t, tx, ty);
    });
}

// 勝ち（深緑）と負け（灰）を並べた棒。full は棒全体の長さに当たる試合数
function tcWinBar(g, rec, x, y, w, h, full) {
  g.fillStyle = TC.soft; g.fillRect(x, y, w, h);
  const n = rec.w + rec.l;
  if (!n || !full) return;
  const ww = w * rec.w / full, lw = w * rec.l / full;
  g.fillStyle = TC.acc; g.fillRect(x, y, ww, h);
  g.fillStyle = TC.lossBar; g.fillRect(x + ww, y, lw, h);
}
function tcSection(g, title, y) {
  tcText(g, title, TC.M, y, tcF(700, 21), TC.ink);
  g.fillStyle = TC.ink; g.fillRect(TC.M, y + 14, TC.BW, 2);
}
function tcPill(g, win, x, y) {
  const label = win ? "勝ち" : "負け", font = tcF(700, 13), w = tcW(label, font) + 18;
  g.fillStyle = win ? TC.acc : "#fff"; g.fillRect(x - w, y, w, 24);
  if (!win) { g.strokeStyle = TC.loss; g.lineWidth = 1.5; g.strokeRect(x - w + 0.75, y + 0.75, w - 1.5, 22.5); }
  tcText(g, label, x - w / 2, y + 17, font, win ? "#fff" : TC.loss, "center");
}

// 何節まで終わっているか（その節以前の試合が全部終わっている一番大きい節）
function tcDoneSection(schedule) {
  const secs = [...new Set(schedule.map(r => Number(r.section)))].sort((a, b) => a - b);
  let done = 0;
  for (const s of secs) {
    if (schedule.filter(r => Number(r.section) === s).every(r => r.score1 !== "" && r.score2 !== "")) done = s;
    else break;
  }
  return done;
}

function tcFooter(g, H, note) {
  // 横長（配信用）には出さない（2026-12-31 配信の決まり「頼まれていない表記（時点、説明の文など）を出さない」、利用者「消していい」）
  if (TC.W === TC_WIDE.W) return;
  // アバター考慮版では、右下のアバターの場所（TC_AVATAR）に線も文字も置かない
  const right = TC.avatar ? TC_AVATAR.x - 20 : TC.W - TC.M;
  g.fillStyle = TC.line; g.fillRect(TC.M, H - 64, right - TC.M, 1);
  tcText(g, note, TC.M, H - 34, tcF(400, 13), TC.sub);
  // 2026-12-28 利用者「右下のURLいらないな」で、URLを外して日付だけにした
  tcText(g, tcToday(), right, H - 34, tcF(400, 13), TC.sub, "right");
}

// 出場した3人の組み合わせ別の戦績（2026-12-27〜 利用者の希望「どの3人が出るかの組み合わせ別の戦績も欲しい」「組み合わせの多いトップ3だけ」）。
// 個人戦（BATTLE1〜3）に出た3人を1つの組み合わせとして、試合数の多い順に最大4つ。勝敗は節の勝ち負け（順位表と同じ）、個人戦は3人の勝敗の合計
function tcLineups(D, team, rounds, order) {
  const res = {};
  rounds.filter(it => it.played).forEach(it => {
    const ms = D.matches.filter(m => Number(m.section) === it.section && m.team_tag === team);
    const names = [...new Set(ms.map(m => m.player_name))];
    if (names.length !== 3) return;
    names.sort((a, b) => (order[a] ?? 99) - (order[b] ?? 99) || a.localeCompare(b, "ja"));
    const k = names.join("|");
    const o = res[k] || (res[k] = { names, n: 0, w: 0, l: 0, bw: 0, bl: 0 });
    o.n++; if (it.win) o.w++; else o.l++;
    ms.forEach(m => { if (m.result === "WIN") o.bw++; else o.bl++; });
  });
  const all = Object.values(res).sort((a, b) => b.n - a.n || b.w - a.w);
  // 上位4つまで出し、5つ目より後ろは「ほかに何通り・何試合」とだけ添える（2026-12-27 利用者「4組み合わせある以上ことは匂わせて」「4組み合わせ出しちゃおうかな」）
  const rest = all.slice(4);
  return { top: all.slice(0, 4), restKinds: rest.length, restGames: rest.reduce((a, l) => a + l.n, 0) };
}

// ---- チームごとの画像 ----
function drawTeamCard(D, team) {
  const { M, W, BW } = TC;
  const ctx = { battleDetails: D.battleDetails, matches: D.matches };
  const rounds = tsTeamRounds(D.schedule, team);
  const agg = tsAggregate(ctx, team, rounds);
  const st = D.standings.find(t => t.team_tag === team) || { wins: 0, losses: 0, diff: 0, points: 0 };
  const roster = D.players.filter(p => p.team_tag === team);
  const done = tcDoneSection(D.schedule);
  const teamName = (roster[0] && roster[0].team_name) || team;

  // 選手: 個人戦の試合数の多い順、同じなら勝ち数の多い順
  const prow = roster.map(p => ({ p, ind: agg.byPlayer[p.player_name] || { w: 0, l: 0 }, own: agg.byOwner[p.player_name] || { w: 0, l: 0 },
    used: agg.used[p.player_name] || {}, pool: agg.pool[p.player_name] || {} }))
    .sort((a, b) => (b.ind.w + b.ind.l) - (a.ind.w + a.ind.l) || b.ind.w - a.ind.w);
  const maxInd = Math.max(1, ...prow.map(r => r.ind.w + r.ind.l));
  const classes = TC_CLASSES.filter(c => agg.byClass[c])
    .sort((a, b) => (agg.byClass[b].w + agg.byClass[b].l) - (agg.byClass[a].w + agg.byClass[a].l) || TC_CLASSES.indexOf(a) - TC_CLASSES.indexOf(b));
  const maxCls = Math.max(1, ...classes.map(c => agg.byClass[c].w + agg.byClass[c].l));
  const tbs = agg.teamBattles;
  const tbCols = tbs.length > 8 ? 2 : 1, tbPerCol = Math.ceil(tbs.length / tbCols);

  const yRounds = 262, cellH = 100, yPlayers = yRounds + 40 + cellH * 2 + 12 + 60;
  const order = Object.fromEntries(prow.map((r, i) => [r.p.player_name, i]));
  const LU = tcLineups(D, team, rounds, order), lineups = LU.top;
  const PR = 68, yHead = yPlayers + 40, yLine = yHead + 30 + prow.length * PR + 60;
  const LR = 64, yClass = yLine + 40 + 30 + Math.max(lineups.length, 1) * LR + (LU.restKinds ? 36 : 0) + 60;
  const CR = 46, rightH = 300, yTB = yClass + 40 + Math.max(classes.length * CR, rightH) + 60;
  const TR = 44, H = yTB + 40 + 30 + Math.max(tbPerCol, 1) * TR + 110;

  return tcCanvas(H, g => {
    g.fillStyle = TC.acc; g.fillRect(0, 0, W, 10);
    // 見出し
    tcText(g, `SVPS 26-27 チーム成績　第${done}節終了時点`, M, 62, tcF(700, 18), TC.sub);
    tcLogo(g, D.assets, team, M, 86, 76);
    tcText(g, tcFit(teamName, tcF(900, 50), BW - 300 - 100), M + 96, 144, tcF(900, 50), TC.ink);
    let x = M;
    [["ROUND", `${st.wins}勝${st.losses}敗`], ["W/L DIFF", (st.diff > 0 ? "+" : "") + st.diff], ["BATTLE POINT", String(st.points)]].forEach(([k, v]) => {
      x += tcText(g, k, x, 200, tcF(700, 14), TC.sub) + 10;
      x += tcText(g, v, x, 202, tcF(700, 22), TC.ink) + 32;
    });
    // 順位
    const bx = W - M - 250, by = 40, bw = 250, bh = 176;
    g.fillStyle = TC.soft; g.fillRect(bx, by, bw, bh);
    g.fillStyle = TC.acc; g.fillRect(bx, by, 8, bh);
    tcText(g, "現在の順位", bx + 30, by + 38, tcF(700, 15), TC.sub);
    const rk = String(st.rank || "-");
    const rw = tcText(g, rk, bx + 30, by + 134, tcN(96), TC.acc);
    tcText(g, "位", bx + 36 + rw, by + 132, tcF(700, 30), TC.acc);
    tcText(g, `${D.standings.length}チーム中`, bx + 30, by + 162, tcF(400, 13), TC.sub);

    // 節ごとの結果（7列×2段）
    tcSection(g, "節ごとの結果", yRounds);
    const gap = 10, cw = (BW - gap * 6) / 7;
    rounds.slice(0, 14).forEach((it, i) => {
      const cx = M + (i % 7) * (cw + gap), cy = yRounds + 32 + Math.floor(i / 7) * (cellH + gap);
      if (it.played) { g.fillStyle = it.win ? TC.accSoft : TC.soft; g.fillRect(cx, cy, cw, cellH); }
      else { g.strokeStyle = TC.line; g.lineWidth = 1; g.strokeRect(cx + 0.5, cy + 0.5, cw - 1, cellH - 1); }
      tcText(g, `第${it.section}節`, cx + 12, cy + 24, tcF(700, 13), TC.sub);
      tcLogo(g, D.assets, it.opponent, cx + 12, cy + 36, 26);
      tcText(g, it.opponent, cx + 44, cy + 55, tcF(700, 15), TC.ink);
      if (it.played) {
        tcText(g, `${it.myScore}-${it.oppScore}`, cx + 12, cy + 90, tcN(24), TC.ink);
        tcText(g, it.win ? "勝ち" : "負け", cx + cw - 12, cy + 88, tcF(700, 14), it.win ? TC.acc : TC.loss, "right");
      } else {
        tcText(g, `${shortDate(it.row.date)}(${weekdayJa(it.row.weekday)})`, cx + 12, cy + 88, tcF(400, 14), TC.sub);
      }
    });

    // 選手別
    tcSection(g, "選手別の成績", yPlayers);
    const cName = M, cBar = M + 270, cRec = M + 500, cRate = M + 668, cOwn = M + 704, cUsed = M + 850;
    [["選手", cName, "left"], ["個人戦（BATTLE1〜3）", cBar, "left"], ["勝率", cRate, "right"], ["チームバトル担当", cOwn, "left"], ["使用クラス", cUsed, "left"]]
      .forEach(([t, xx, al]) => tcText(g, t, xx, yHead + 12, tcF(700, 13), TC.sub, al));
    prow.forEach((r, i) => {
      const y = yHead + 30 + i * PR;
      tcAvatar(g, D.assets, r.p, cName, y + 10, 46);
      tcText(g, tcFit(r.p.player_name, tcF(700, 19), 200), cName + 60, y + 41, tcF(700, 19), TC.ink);
      const n = r.ind.w + r.ind.l;
      if (n) {
        tcWinBar(g, r.ind, cBar, y + 24, 210, 18, maxInd);
        tcText(g, tcRecord(r.ind), cRec - 6, y + 40, tcF(700, 17), TC.ink);
        tcText(g, tcRate(r.ind), cRate, y + 42, tcN(24), TC.ink, "right");
      } else {
        tcText(g, "出場なし", cBar, y + 40, tcF(400, 16), TC.sub);
      }
      const on = r.own.w + r.own.l;
      tcText(g, on ? tcRecord(r.own) : "-", cOwn, y + 40, tcF(on ? 700 : 400, 17), on ? TC.ink : TC.sub);
      tcUsedClasses(g, D.assets, r.used, cUsed, y + 16, (W - M - cUsed) / 7);
      g.fillStyle = TC.line; g.fillRect(M, y + PR - 1, BW, 1);
    });

    // 出場した3人の組み合わせ（試合数の多い順に最大4つ）
    tcSection(g, "出場した3人の組み合わせ", yLine);
    const lName = M, lN = M + 600, lBar = M + 680, lRec = M + 840, lRate = M + 980, lInd = BW + M;
    [["組み合わせ", lName, "left"], ["試合", lN, "left"], ["勝敗", lBar, "left"], ["勝率", lRate, "right"], ["個人戦", lInd, "right"]]
      .forEach(([t, xx, al]) => tcText(g, t, xx, yLine + 40 + 12, tcF(700, 13), TC.sub, al));
    const maxLine = Math.max(1, ...lineups.map(l => l.n));
    lineups.forEach((l, i) => {
      const y = yLine + 40 + 30 + i * LR;
      l.names.forEach((nm, k) => {
        const p = roster.find(r => r.player_name === nm) || { player_name: nm, team_tag: team };
        tcAvatar(g, D.assets, p, lName + k * 34, y + 12, 40);
      });
      tcText(g, tcFit(l.names.join("・"), tcF(700, 18), lN - lName - 150), lName + 130, y + 39, tcF(700, 18), TC.ink);
      tcText(g, `${l.n}試合`, lN, y + 39, tcF(700, 17), TC.ink);
      tcWinBar(g, l, lBar, y + 24, 140, 16, maxLine);
      tcText(g, tcRecord(l), lRec, y + 39, tcF(700, 17), TC.ink);
      tcText(g, tcRate(l), lRate, y + 41, tcN(24), TC.ink, "right");
      tcText(g, `${l.bw}勝${l.bl}敗`, lInd, y + 39, tcF(500, 16), TC.ink, "right");
      g.fillStyle = TC.line; g.fillRect(M, y + LR - 1, BW, 1);
    });
    if (!lineups.length) tcText(g, "試合の記録はまだありません", M, yLine + 100, tcF(400, 16), TC.sub);
    if (LU.restKinds) tcText(g, `ほかに${LU.restKinds}通りの組み合わせで${LU.restGames}試合`, M, yLine + 40 + 30 + lineups.length * LR + 28, tcF(500, 15), TC.sub);

    // クラス別（左）と先攻・後攻・チームバトル（右）
    const colW = (BW - 48) / 2, rx = M + colW + 48;
    tcText(g, "クラス別の成績", M, yClass, tcF(700, 21), TC.ink);
    g.fillStyle = TC.ink; g.fillRect(M, yClass + 14, colW, 2);
    tcText(g, "先攻・後攻とチームバトル", rx, yClass, tcF(700, 21), TC.ink);
    g.fillStyle = TC.ink; g.fillRect(rx, yClass + 14, colW, 2);
    classes.forEach((c, i) => {
      const y = yClass + 30 + i * CR, rec = agg.byClass[c];
      tcClassIcon(g, D.assets, c, M, y + 10, 26);
      tcText(g, c, M + 36, y + 30, tcF(700, 16), TC.ink);
      tcWinBar(g, rec, M + 150, y + 16, 190, 14, maxCls);
      tcText(g, tcRecord(rec), M + 352, y + 30, tcF(500, 15), TC.ink);
      tcText(g, tcRate(rec), M + colW, y + 31, tcN(19), TC.ink, "right");
      g.fillStyle = TC.line; g.fillRect(M, y + CR - 1, colW, 1);
    });
    const blocks = [["先攻", agg.byFise["先攻"]], ["後攻", agg.byFise["後攻"]], ["チームバトル", agg.teamBattle]];
    blocks.forEach(([label, rec], i) => {
      const bw2 = i < 2 ? (colW - 16) / 2 : colW, bx2 = i === 1 ? rx + bw2 + 16 : rx, by2 = yClass + 34 + (i < 2 ? 0 : 140);
      g.fillStyle = TC.soft; g.fillRect(bx2, by2, bw2, 124);
      tcText(g, label, bx2 + 20, by2 + 32, tcF(700, 15), TC.sub);
      tcText(g, tcRate(rec), bx2 + 20, by2 + 86, tcN(46), TC.acc);
      tcText(g, `${tcRecord(rec)}（${rec.w + rec.l}戦）`, bx2 + 20, by2 + 112, tcF(500, 14), TC.ink);
    });

    // チームバトルの担当デッキ
    tcSection(g, "チームバトルの担当デッキ", yTB);
    const tw = tbCols === 2 ? (BW - 48) / 2 : BW;
    for (let col = 0; col < tbCols; col++) {
      const x0 = M + col * (tw + 48), hy = yTB + 40;
      [["節", x0], ["BATTLE", x0 + 70], ["相手", x0 + 136], ["クラス", x0 + 226], ["担当", x0 + 340]].forEach(([t, xx]) => tcText(g, t, xx, hy + 12, tcF(700, 13), TC.sub));
      tbs.slice(col * tbPerCol, (col + 1) * tbPerCol).forEach((t, i) => {
        const y = hy + 24 + i * TR;
        tcText(g, `第${t.section}節`, x0, y + 28, tcF(500, 15), TC.ink);
        tcText(g, String(t.no), x0 + 70, y + 28, tcF(500, 15), TC.ink);
        tcLogo(g, D.assets, t.opponent, x0 + 136, y + 10, 24);
        tcText(g, t.opponent, x0 + 166, y + 28, tcF(500, 14), TC.ink);
        tcClassIcon(g, D.assets, t.cls, x0 + 226, y + 9, 26);
        tcText(g, t.cls, x0 + 258, y + 28, tcF(500, 15), TC.ink);
        tcText(g, tcFit(t.owner || "-", tcF(700, 15), tw - 340 - 62), x0 + 340, y + 28, tcF(700, 15), TC.ink);
        tcPill(g, t.win, x0 + tw, y + 10);
        g.fillStyle = TC.line; g.fillRect(x0, y + TR - 1, tw, 1);
      });
    }
    if (!tbs.length) tcText(g, "チームバトルの記録はまだありません", M, yTB + 70, tcF(400, 16), TC.sub);

    const miss = agg.missingTeamBattle ? `（${agg.missingTeamBattle}節分は個人戦のみ）` : "";
    tcFooter(g, H, `公式サイトと svlabo の試合記録から集計${miss}。担当は、チームバトルで使ったクラスを持ち込んだ選手。`);
  });
}

// ---- チームごとの画像（まとめ版。team-summary.html） ----
// 詳細版（drawTeamCard）から、チームバトルの担当デッキの一覧と担当の列を外し、
// チームバトルは選手別の一番下に1行でまとめる（2026-12-22 利用者の希望「情報が多すぎる」）。
function drawTeamSummary(D, team) {
  const { M, W, BW } = TC;
  const ctx = { battleDetails: D.battleDetails, matches: D.matches };
  const rounds = tsTeamRounds(D.schedule, team);
  const agg = tsAggregate(ctx, team, rounds);
  const st = D.standings.find(t => t.team_tag === team) || { wins: 0, losses: 0, diff: 0, points: 0 };
  const roster = D.players.filter(p => p.team_tag === team);
  const done = tcDoneSection(D.schedule);
  const teamName = (roster[0] && roster[0].team_name) || team;

  const prow = roster.map(p => ({ p, rec: agg.byPlayer[p.player_name] || { w: 0, l: 0 }, used: agg.used[p.player_name] || {} }))
    .sort((a, b) => (b.rec.w + b.rec.l) - (a.rec.w + a.rec.l) || b.rec.w - a.rec.w);
  const tbUsed = {};
  agg.teamBattles.forEach(t => { if (t.cls) tbUsed[t.cls] = (tbUsed[t.cls] || 0) + 1; });
  const rows = [...prow, { team: true, rec: agg.teamBattle, used: tbUsed }];
  const maxN = Math.max(1, ...rows.map(r => r.rec.w + r.rec.l));
  const classes = TC_CLASSES.filter(c => agg.byClass[c])
    .sort((a, b) => (agg.byClass[b].w + agg.byClass[b].l) - (agg.byClass[a].w + agg.byClass[a].l) || TC_CLASSES.indexOf(a) - TC_CLASSES.indexOf(b));
  const maxCls = Math.max(1, ...classes.map(c => agg.byClass[c].w + agg.byClass[c].l));

  const yRounds = 262, cellH = 100, yPlayers = yRounds + 40 + cellH * 2 + 12 + 60;
  // 画像の大きさは選手の人数・使ったクラスの数によらず一定（横1200×縦1600、3:4）にする（2026-12-22 利用者の希望）。
  // 選手別の欄は「5人＋チームバトル」の6行分の高さに固定し、人数が少ないチームは1行を高くして埋める。
  // クラス別の欄は7クラス分の高さに固定する（使っていないクラスがあれば下が空く）。
  const PAREA = Math.max(6 * 68, rows.length * 60), PR = PAREA / rows.length;
  const yHead = yPlayers + 40, yClass = yHead + 30 + PAREA + 60;
  const CR = 46, H = Math.max(1600, yClass + 40 + Math.max(TC_CLASSES.length, classes.length) * CR + 110);
  // 出場した3人の組み合わせ（2026-12-27〜 利用者「入れろよ」。右の列の先攻・後攻の下に、詳細版と同じく最大4つ）
  const LU = tcLineups(D, team, rounds, Object.fromEntries(prow.map((r, i) => [r.p.player_name, i]))), yLU = yClass + 34 + 124 + 44, LR = 32;

  return tcCanvas(H, g => {
    g.fillStyle = TC.acc; g.fillRect(0, 0, W, 10);
    tcText(g, `SVPS 26-27 チーム成績　第${done}節終了時点`, M, 62, tcF(700, 18), TC.sub);
    tcLogo(g, D.assets, team, M, 86, 76);
    tcText(g, tcFit(teamName, tcF(900, 50), BW - 300 - 100), M + 96, 144, tcF(900, 50), TC.ink);
    let x = M;
    [["ROUND", `${st.wins}勝${st.losses}敗`], ["W/L DIFF", (st.diff > 0 ? "+" : "") + st.diff], ["BATTLE POINT", String(st.points)]].forEach(([k, v]) => {
      x += tcText(g, k, x, 200, tcF(700, 14), TC.sub) + 10;
      x += tcText(g, v, x, 202, tcF(700, 22), TC.ink) + 32;
    });
    const bx = W - M - 250, by = 40, bw = 250, bh = 176;
    g.fillStyle = TC.soft; g.fillRect(bx, by, bw, bh);
    g.fillStyle = TC.acc; g.fillRect(bx, by, 8, bh);
    tcText(g, "現在の順位", bx + 30, by + 38, tcF(700, 15), TC.sub);
    const rw = tcText(g, String(st.rank || "-"), bx + 30, by + 134, tcN(96), TC.acc);
    tcText(g, "位", bx + 36 + rw, by + 132, tcF(700, 30), TC.acc);
    tcText(g, `${D.standings.length}チーム中`, bx + 30, by + 162, tcF(400, 13), TC.sub);

    tcSection(g, "節ごとの結果", yRounds);
    const gap = 10, cw = (BW - gap * 6) / 7;
    rounds.slice(0, 14).forEach((it, i) => {
      const cx = M + (i % 7) * (cw + gap), cy = yRounds + 32 + Math.floor(i / 7) * (cellH + gap);
      if (it.played) { g.fillStyle = it.win ? TC.accSoft : TC.soft; g.fillRect(cx, cy, cw, cellH); }
      else { g.strokeStyle = TC.line; g.lineWidth = 1; g.strokeRect(cx + 0.5, cy + 0.5, cw - 1, cellH - 1); }
      tcText(g, `第${it.section}節`, cx + 12, cy + 24, tcF(700, 13), TC.sub);
      tcLogo(g, D.assets, it.opponent, cx + 12, cy + 36, 26);
      tcText(g, it.opponent, cx + 44, cy + 55, tcF(700, 15), TC.ink);
      if (it.played) {
        tcText(g, `${it.myScore}-${it.oppScore}`, cx + 12, cy + 90, tcN(24), TC.ink);
        tcText(g, it.win ? "勝ち" : "負け", cx + cw - 12, cy + 88, tcF(700, 14), it.win ? TC.acc : TC.loss, "right");
      } else {
        tcText(g, `${shortDate(it.row.date)}(${weekdayJa(it.row.weekday)})`, cx + 12, cy + 88, tcF(400, 14), TC.sub);
      }
    });

    // 選手別（一番下にチームバトル）
    tcSection(g, "選手別の成績", yPlayers);
    const cName = M, cBar = M + 280, cRec = M + 580, cRate = M + 780, cUsed = M + 830;
    [["選手", cName, "left"], ["成績", cBar, "left"], ["勝率", cRate, "right"], ["使用クラス", cUsed, "left"]]
      .forEach(([t, xx, al]) => tcText(g, t, xx, yHead + 12, tcF(700, 13), TC.sub, al));
    rows.forEach((r, i) => {
      const top = yHead + 30 + i * PR, y = top + (PR - 68) / 2; // 行の中身は高さ68を前提に描き、行の中で上下中央に置く
      if (r.team) {
        g.fillStyle = TC.soft; g.fillRect(M, top + 1, BW, PR - 2);
        tcLogo(g, D.assets, team, cName + 4, y + 14, 38);
        tcText(g, "チームバトル", cName + 60, y + 41, tcF(700, 19), TC.ink);
      } else {
        tcAvatar(g, D.assets, r.p, cName, y + 10, 46);
        tcText(g, tcFit(r.p.player_name, tcF(700, 19), 200), cName + 60, y + 41, tcF(700, 19), TC.ink);
      }
      const n = r.rec.w + r.rec.l;
      if (n) {
        tcWinBar(g, r.rec, cBar, y + 24, 280, 18, maxN);
        tcText(g, tcRecord(r.rec), cRec, y + 40, tcF(700, 17), TC.ink);
        tcText(g, tcRate(r.rec), cRate, y + 42, tcN(24), TC.ink, "right");
      } else {
        tcText(g, "出場なし", cBar, y + 40, tcF(400, 16), TC.sub);
      }
      tcUsedClasses(g, D.assets, r.used, cUsed, y + 16, (W - M - cUsed) / 7);
      g.fillStyle = TC.line; g.fillRect(M, top + PR - 1, BW, 1);
    });

    // クラス別（左）と先攻・後攻（右）
    const colW = (BW - 48) / 2, rx = M + colW + 48;
    tcText(g, "クラス別の成績", M, yClass, tcF(700, 21), TC.ink);
    g.fillStyle = TC.ink; g.fillRect(M, yClass + 14, colW, 2);
    tcText(g, "先攻・後攻", rx, yClass, tcF(700, 21), TC.ink);
    g.fillStyle = TC.ink; g.fillRect(rx, yClass + 14, colW, 2);
    classes.forEach((c, i) => {
      const y = yClass + 30 + i * CR, rec = agg.byClass[c];
      tcClassIcon(g, D.assets, c, M, y + 10, 26);
      tcText(g, c, M + 36, y + 30, tcF(700, 16), TC.ink);
      tcWinBar(g, rec, M + 150, y + 16, 190, 14, maxCls);
      tcText(g, tcRecord(rec), M + 352, y + 30, tcF(500, 15), TC.ink);
      tcText(g, tcRate(rec), M + colW, y + 31, tcN(19), TC.ink, "right");
      g.fillStyle = TC.line; g.fillRect(M, y + CR - 1, colW, 1);
    });
    [["先攻", agg.byFise["先攻"]], ["後攻", agg.byFise["後攻"]]].forEach(([label, rec], i) => {
      const bw2 = (colW - 16) / 2, bx2 = rx + i * (bw2 + 16), by2 = yClass + 34;
      g.fillStyle = TC.soft; g.fillRect(bx2, by2, bw2, 124);
      tcText(g, label, bx2 + 20, by2 + 32, tcF(700, 15), TC.sub);
      tcText(g, tcRate(rec), bx2 + 20, by2 + 86, tcN(46), TC.acc);
      tcText(g, `${tcRecord(rec)}（${rec.w + rec.l}戦）`, bx2 + 20, by2 + 112, tcF(500, 14), TC.ink);
    });

    tcText(g, "出場した3人の組み合わせ", rx, yLU, tcF(700, 21), TC.ink);
    g.fillStyle = TC.ink; g.fillRect(rx, yLU + 14, colW, 2);
    const uN = rx + 322, uRec = rx + 390, uInd = rx + colW;
    [["組み合わせ", rx, "left"], ["試合", uN, "left"], ["勝敗", uRec, "left"], ["個人戦", uInd, "right"]]
      .forEach(([t, xx, al]) => tcText(g, t, xx, yLU + 38, tcF(700, 13), TC.sub, al));
    LU.top.forEach((l, i) => {
      const y = yLU + 44 + i * LR;
      tcText(g, tcFit(l.names.join("・"), tcF(700, 15), uN - rx - 10), rx, y + 22, tcF(700, 15), TC.ink);
      tcText(g, `${l.n}試合`, uN, y + 22, tcF(500, 15), TC.ink);
      tcText(g, tcRecord(l), uRec, y + 22, tcF(700, 15), TC.ink);
      tcText(g, `${l.bw}勝${l.bl}敗`, uInd, y + 22, tcF(500, 15), TC.ink, "right");
      g.fillStyle = TC.line; g.fillRect(rx, y + LR - 1, colW, 1);
    });
    if (!LU.top.length) tcText(g, "試合の記録はまだありません", rx, yLU + 70, tcF(400, 15), TC.sub);
    if (LU.restKinds) tcText(g, `ほかに${LU.restKinds}通りの組み合わせで${LU.restGames}試合`, rx, yLU + 44 + LU.top.length * LR + 20, tcF(500, 13), TC.sub);

    const miss = agg.missingTeamBattle ? `（${agg.missingTeamBattle}節分は個人戦のみ）` : "";
    tcFooter(g, H, `公式サイトと svlabo の試合記録から集計${miss}。クラス別と先攻・後攻はチームバトルを含む。`);
  });
}

// ---- 順位表の画像 ----
function drawStandingsCard(D, wide, avatar) {
  if (avatar && !TC.avatar) return tcAvatarMode(() => drawStandingsCard(D, true, true));
  if (wide && TC.W !== TC_WIDE.W) return tcWide(() => drawStandingsCard(D, true, avatar));
  const { M, W, BW } = TC;
  const done = tcDoneSection(D.schedule);
  // 横長（1920×1080）のときは行の高さを詰めて縦1080に収める（2026-12-24〜）
  const RH = wide ? 86 : 92, y0 = 220, H = wide ? TC_WIDE.H : y0 + 40 + D.standings.length * RH + 110;
  return tcCanvas(H, g => {
    g.fillStyle = TC.acc; g.fillRect(0, 0, W, 10);
    tcText(g, wide ? "SVPS 26-27" : `SVPS 26-27　第${done}節終了時点`, M, 62, tcF(700, 18), TC.sub);
    tcText(g, "順位表", M, 130, tcF(900, 54), TC.ink);
    if (!wide) tcText(g, "並びは ROUND の勝ち数、W/L DIFF、BATTLE POINT の順", M, 172, tcF(400, 15), TC.sub);
    const cRank = M, cLogo = M + 76, cName = M + 140, cRec = M + 520, cDiff = M + 660, cBP = M + 760, cForm = M + 800;
    [["順位", cRank, "left"], ["チーム", cName, "left"], ["ROUND", cRec, "right"], ["DIFF", cDiff, "right"], ["BP", cBP, "right"], ["節ごとの結果", cForm, "left"]]
      .forEach(([t, xx, al]) => tcText(g, t, xx, y0 + 12, tcF(700, 13), TC.sub, al));
    g.fillStyle = TC.ink; g.fillRect(M, y0 + 24, BW, 2);
    D.standings.forEach((t, i) => {
      const y = y0 + 30 + i * RH;
      tcText(g, String(t.rank || "-"), cRank + 8, y + 60, tcN(40), TC.acc);
      tcLogo(g, D.assets, t.team_tag, cLogo, y + 20, 52);
      tcText(g, tcFit(t.team_name || t.team_tag, tcF(700, 22), cRec - cName - 110), cName, y + 54, tcF(700, 22), TC.ink);
      tcText(g, `${t.wins}勝${t.losses}敗`, cRec, y + 56, tcF(700, 20), TC.ink, "right");
      tcText(g, (t.diff > 0 ? "+" : "") + t.diff, cDiff, y + 57, tcN(22), TC.ink, "right");
      tcText(g, String(t.points), cBP, y + 57, tcN(22), TC.ink, "right");
      const rounds = tsTeamRounds(D.schedule, t.team_tag);
      const sw = ((TC.avatar ? TC_AVATAR.x - 20 : W - M) - cForm - 13 * 4) / 14;  // アバター考慮版は右下を空けるため、節ごとの結果の幅を詰める
      rounds.slice(0, 14).forEach((r, j) => {
        const x = cForm + j * (sw + 4), yy = y + 30;
        if (r.played) { g.fillStyle = r.win ? TC.acc : TC.lossBar; g.fillRect(x, yy, sw, 32); }
        else { g.strokeStyle = TC.line; g.lineWidth = 1; g.strokeRect(x + 0.5, yy + 0.5, sw - 1, 31); }
      });
      g.fillStyle = TC.line; g.fillRect(M, y + RH - 1, TC.avatar ? TC_AVATAR.x - 20 - M : BW, 1);
    });
    const ly = y0 + 30 + D.standings.length * RH + 30;
    g.fillStyle = TC.acc; g.fillRect(cForm, ly - 12, 14, 14);
    tcText(g, "勝ち", cForm + 20, ly, tcF(400, 13), TC.sub);
    g.fillStyle = TC.lossBar; g.fillRect(cForm + 70, ly - 12, 14, 14);
    tcText(g, "負け", cForm + 90, ly, tcF(400, 13), TC.sub);
    tcFooter(g, H, "公式サイトの試合結果から集計。");
  });
}

// ---- 横長（16:9、1920×1080）の画像（2026-12-24〜） ----
// 縦長のまとめ版（drawTeamSummary）と同じ項目（見出し・節ごとの結果・選手別の成績・クラス別の成績・先攻・後攻）を、
// 左右2列に並べ替えて描く。右の列の下には「出場した3人の組み合わせ」を置く
// （2026-12-28 利用者「右下のチームバトルと、スコアの内訳消していいから、組み合わせ別の勝敗を横長にも入れて」。それまではチームバトルの成績とスコアの内訳を置いていた）。
// 描いている間だけ TC.W・TC.BW を横長の幅にする（tcCanvas・tcSection・tcFooter が TC.W を使うため）
const TC_WIDE = { W: 1920, H: 1080 };
// アバター考慮版（2026-12-24〜）: 配信画面の右下に重ねるアバター（VTuber の体）の場所。この範囲（横 x から右、縦 y から下）に文字・数字・線を置かない。
// 数字は配信・動画制作のチャットからの仮の値（共有フォルダーの 配信・動画制作/作業内容.md の「共有事項」）。決まったらここを直す
const TC_AVATAR = { x: 1440, y: 740 };
TC.avatar = false;
function tcAvatarMode(fn) {
  TC.avatar = true;
  try { return fn(); } finally { TC.avatar = false; }
}
function tcWide(fn) {
  const w = TC.W, bw = TC.BW;
  TC.W = TC_WIDE.W; TC.BW = TC.W - TC.M * 2;
  try { return fn(); } finally { TC.W = w; TC.BW = bw; }
}
function drawTeamSummaryWide(D, team, avatar) {
  if (avatar && !TC.avatar) return tcAvatarMode(() => drawTeamSummaryWide(D, team, true));
  return tcWide(() => {
    const { M, W } = TC, H = TC_WIDE.H;
    const ctx = { battleDetails: D.battleDetails, matches: D.matches };
    const rounds = tsTeamRounds(D.schedule, team);
    const agg = tsAggregate(ctx, team, rounds);
    const st = D.standings.find(t => t.team_tag === team) || { wins: 0, losses: 0, diff: 0, points: 0 };
    const roster = D.players.filter(p => p.team_tag === team);
    const done = tcDoneSection(D.schedule);
    const teamName = (roster[0] && roster[0].team_name) || team;
    const prow = roster.map(p => ({ p, rec: agg.byPlayer[p.player_name] || { w: 0, l: 0 }, used: agg.used[p.player_name] || {} }))
      .sort((a, b) => (b.rec.w + b.rec.l) - (a.rec.w + a.rec.l) || b.rec.w - a.rec.w);
    const tbUsed = {};
    agg.teamBattles.forEach(t => { if (t.cls) tbUsed[t.cls] = (tbUsed[t.cls] || 0) + 1; });
    const rows = [...prow, { team: true, rec: agg.teamBattle, used: tbUsed }];
    const maxN = Math.max(1, ...rows.map(r => r.rec.w + r.rec.l));
    const classes = TC_CLASSES.filter(c => agg.byClass[c])
      .sort((a, b) => (agg.byClass[b].w + agg.byClass[b].l) - (agg.byClass[a].w + agg.byClass[a].l) || TC_CLASSES.indexOf(a) - TC_CLASSES.indexOf(b));
    const maxCls = Math.max(1, ...classes.map(c => agg.byClass[c].w + agg.byClass[c].l));

    // 左の列（節ごとの結果・選手別の成績）と右の列（クラス別・先攻後攻・出場した3人の組み合わせ）
    const LW = 1060, RX = M + LW + 56, RW = W - M - RX;
    const head = (title, x, y, w) => { tcText(g0, title, x, y, tcF(700, 21), TC.ink); g0.fillStyle = TC.ink; g0.fillRect(x, y + 14, w, 2); };
    let g0 = null;
    return tcCanvas(H, g => {
      g0 = g;
      g.fillStyle = TC.acc; g.fillRect(0, 0, W, 10);
      tcText(g, "SVPS 26-27 チーム成績", M, 58, tcF(700, 18), TC.sub);
      tcLogo(g, D.assets, team, M, 78, 76);
      tcText(g, tcFit(teamName, tcF(900, 50), 900), M + 96, 136, tcF(900, 50), TC.ink);
      let x = M + 96;
      [["ROUND", `${st.wins}勝${st.losses}敗`], ["W/L DIFF", (st.diff > 0 ? "+" : "") + st.diff], ["BATTLE POINT", String(st.points)]].forEach(([k, v]) => {
        x += tcText(g, k, x, 180, tcF(700, 14), TC.sub) + 10;
        x += tcText(g, v, x, 182, tcF(700, 22), TC.ink) + 32;
      });
      const bx = W - M - 250, by = 32, bw = 250, bh = 168;
      g.fillStyle = TC.soft; g.fillRect(bx, by, bw, bh);
      g.fillStyle = TC.acc; g.fillRect(bx, by, 8, bh);
      tcText(g, "現在の順位", bx + 30, by + 36, tcF(700, 15), TC.sub);
      const rw = tcText(g, String(st.rank || "-"), bx + 30, by + 128, tcN(92), TC.acc);
      tcText(g, "位", bx + 36 + rw, by + 126, tcF(700, 30), TC.acc);
      tcText(g, `${D.standings.length}チーム中`, bx + 30, by + 154, tcF(400, 13), TC.sub);

      // 節ごとの結果（7×2）
      const yRounds = 250, cellH = 92, gap = 10, cw = (LW - gap * 6) / 7;
      head("節ごとの結果", M, yRounds, LW);
      rounds.slice(0, 14).forEach((it, i) => {
        const cx = M + (i % 7) * (cw + gap), cy = yRounds + 30 + Math.floor(i / 7) * (cellH + gap);
        if (it.played) { g.fillStyle = it.win ? TC.accSoft : TC.soft; g.fillRect(cx, cy, cw, cellH); }
        else { g.strokeStyle = TC.line; g.lineWidth = 1; g.strokeRect(cx + 0.5, cy + 0.5, cw - 1, cellH - 1); }
        tcText(g, `第${it.section}節`, cx + 12, cy + 22, tcF(700, 13), TC.sub);
        tcLogo(g, D.assets, it.opponent, cx + 12, cy + 32, 24);
        tcText(g, it.opponent, cx + 42, cy + 50, tcF(700, 15), TC.ink);
        if (it.played) {
          tcText(g, `${it.myScore}-${it.oppScore}`, cx + 12, cy + 82, tcN(22), TC.ink);
          tcText(g, it.win ? "勝ち" : "負け", cx + cw - 12, cy + 80, tcF(700, 14), it.win ? TC.acc : TC.loss, "right");
        } else {
          tcText(g, `${shortDate(it.row.date)}(${weekdayJa(it.row.weekday)})`, cx + 12, cy + 80, tcF(400, 14), TC.sub);
        }
      });

      // 選手別の成績（一番下にチームバトル。6行分の高さに固定）
      const yPlayers = yRounds + 30 + cellH * 2 + gap + 56, yHead = yPlayers + 36;
      head("選手別の成績", M, yPlayers, LW);
      const PAREA = H - 64 - 24 - (yHead + 24), PR = PAREA / Math.max(6, rows.length);
      const cName = M, cBar = M + 250, cRec = M + 500, cRate = M + 680, cUsed = M + 712;
      [["選手", cName, "left"], ["成績", cBar, "left"], ["勝率", cRate, "right"], ["使用クラス", cUsed, "left"]]
        .forEach(([t, xx, al]) => tcText(g, t, xx, yHead + 10, tcF(700, 13), TC.sub, al));
      rows.forEach((r, i) => {
        const top = yHead + 24 + i * PR, y = top + (PR - 60) / 2; // 行の中身は高さ60を前提に描き、行の中で上下中央に置く
        if (r.team) {
          g.fillStyle = TC.soft; g.fillRect(M, top + 1, LW, PR - 2);
          tcLogo(g, D.assets, team, cName + 4, y + 11, 36);
          tcText(g, "チームバトル", cName + 56, y + 37, tcF(700, 18), TC.ink);
        } else {
          tcAvatar(g, D.assets, r.p, cName, y + 8, 44);
          tcText(g, tcFit(r.p.player_name, tcF(700, 18), 180), cName + 56, y + 37, tcF(700, 18), TC.ink);
        }
        if (r.rec.w + r.rec.l) {
          tcWinBar(g, r.rec, cBar, y + 22, 230, 16, maxN);
          tcText(g, tcRecord(r.rec), cRec, y + 36, tcF(700, 16), TC.ink);
          tcText(g, tcRate(r.rec), cRate, y + 38, tcN(22), TC.ink, "right");
        } else {
          tcText(g, "出場なし", cBar, y + 36, tcF(400, 15), TC.sub);
        }
        tcUsedClasses(g, D.assets, r.used, cUsed, y + 14, (M + LW - cUsed) / 7);
        g.fillStyle = TC.line; g.fillRect(M, top + PR - 1, LW, 1);
      });

      // クラス別の成績（右の列。7クラス分の高さ）
      // アバター考慮版は、右の列のうちアバターの上に入るのはクラス別と組み合わせまで。行を詰め、先攻・後攻はアバターの左に置く
      const AV = TC.avatar, yClass = 250, CR = AV ? 36 : 44;
      head("クラス別の成績", RX, yClass, RW);
      classes.forEach((c, i) => {
        const y = yClass + 28 + i * CR, rec = agg.byClass[c];
        tcClassIcon(g, D.assets, c, RX, y + 9, 26);
        tcText(g, c, RX + 36, y + 29, tcF(700, 16), TC.ink);
        tcWinBar(g, rec, RX + 150, y + 15, RW - 150 - 200, 14, maxCls);
        tcText(g, tcRecord(rec), RX + RW - 170, y + 29, tcF(500, 15), TC.ink);
        tcText(g, tcRate(rec), RX + RW, y + 30, tcN(19), TC.ink, "right");
        g.fillStyle = TC.line; g.fillRect(RX, y + CR - 1, RW, 1);
      });

      // 先攻・後攻と出場した3人の組み合わせ
      const order = Object.fromEntries(prow.map((r, i) => [r.p.player_name, i]));
      const LU = tcLineups(D, team, rounds, order), LR = 30;
      const yFS = yClass + 28 + TC_CLASSES.length * CR + 44, BH = 100;
      const yLU = AV ? yClass + 28 + TC_CLASSES.length * CR + 40 : yFS + 30 + BH + 44;
      const fsRec = rec => `${tcRecord(rec)}（${rec.w + rec.l}戦）`;
      if (!AV) {
        head("先攻・後攻", RX, yFS, RW);
        const bw2 = (RW - 16) / 2;
        [["先攻", agg.byFise["先攻"]], ["後攻", agg.byFise["後攻"]]].forEach(([label, rec], i) => {
          const bx2 = RX + i * (bw2 + 16), by2 = yFS + 30;
          g.fillStyle = TC.soft; g.fillRect(bx2, by2, bw2, BH);
          tcText(g, label, bx2 + 18, by2 + 28, tcF(700, 15), TC.sub);
          tcText(g, tcRate(rec), bx2 + 18, by2 + 76, tcN(40), TC.acc);
          tcText(g, fsRec(rec), bx2 + bw2 - 18, by2 + 76, tcF(500, 14), TC.ink, "right");
        });
      } else {
        // アバターの左（横 TC_AVATAR.x より左、縦 TC_AVATAR.y より下）に2つを縦に並べる
        const yA = TC_AVATAR.y + 50, SW = TC_AVATAR.x - 20 - RX;
        head("先攻・後攻", RX, yA, SW);
        [["先攻", agg.byFise["先攻"]], ["後攻", agg.byFise["後攻"]]].forEach(([label, rec], i) => {
          const by2 = yA + 30 + i * 90;
          g.fillStyle = TC.soft; g.fillRect(RX, by2, SW, 80);
          tcText(g, label, RX + 14, by2 + 24, tcF(700, 14), TC.sub);
          tcText(g, tcRate(rec), RX + 14, by2 + 64, tcN(30), TC.acc);
          tcText(g, fsRec(rec), RX + SW - 14, by2 + 64, tcF(500, 13), TC.ink, "right");
        });
      }
      head("出場した3人の組み合わせ", RX, yLU, RW);
      const uN = RX + 400, uRec = RX + 480, uRate = RX + 590, uInd = RX + RW;
      [["組み合わせ", RX, "left"], ["試合", uN, "left"], ["勝敗", uRec, "left"], ["勝率", uRate, "right"], ["個人戦", uInd, "right"]]
        .forEach(([t, xx, al]) => tcText(g, t, xx, yLU + 36, tcF(700, 13), TC.sub, al));
      LU.top.forEach((l, i) => {
        const y = yLU + 42 + i * LR;
        tcText(g, tcFit(l.names.join("・"), tcF(700, 16), uN - RX - 16), RX, y + 21, tcF(700, 16), TC.ink);
        tcText(g, `${l.n}試合`, uN, y + 21, tcF(500, 15), TC.ink);
        tcText(g, tcRecord(l), uRec, y + 21, tcF(700, 15), TC.ink);
        tcText(g, tcRate(l), uRate, y + 22, tcN(17), TC.ink, "right");
        tcText(g, `${l.bw}勝${l.bl}敗`, uInd, y + 21, tcF(500, 15), TC.ink, "right");
        g.fillStyle = TC.line; g.fillRect(RX, y + LR - 1, RW, 1);
      });
      if (!LU.top.length) tcText(g, "試合の記録はまだありません", RX, yLU + 66, tcF(400, 15), TC.sub);
      if (LU.restKinds) tcText(g, `ほかに${LU.restKinds}通りの組み合わせで${LU.restGames}試合`, RX, yLU + 42 + LU.top.length * LR + 19, tcF(500, 13), TC.sub);

      const miss = agg.missingTeamBattle ? `（${agg.missingTeamBattle}節分は個人戦のみ）` : "";
      tcFooter(g, H, `公式サイトと svlabo の試合記録から集計${miss}。クラス別と先攻・後攻はチームバトルを含む。`);
    });
  });
}

// ---- ZIP（無圧縮。PNG はもともと圧縮済みなので圧縮しない） ----
const TC_CRC = (() => { const t = []; for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
function tcCrc32(u8) { let c = 0xffffffff; for (let i = 0; i < u8.length; i++) c = TC_CRC[(c ^ u8[i]) & 0xff] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; }
function tcZip(files) {
  const enc = new TextEncoder(), parts = [], central = [];
  let offset = 0;
  files.forEach(f => {
    const name = enc.encode(f.name), crc = tcCrc32(f.data), size = f.data.length;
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
}
function tcCanvasBytes(c) {
  return new Promise(res => c.toBlob(b => b.arrayBuffer().then(a => res(new Uint8Array(a))), "image/png"));
}
function tcDownload(blob, name) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url; a.download = name;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}
