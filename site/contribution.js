// 貢献度（contribution.html のグラフと、player.html の「貢献度」欄）。
// 値は公開時に scripts/build_contribution.py が毎日の取得データから計算して data/contribution.json に書く
// （2026-11-17 から。それまではこのファイルに第10節終了時点の値を直接書いていた）。
// 配点・表彰・大会結果・note・WGP予選・世界大会は data/contribution_manual.json の手入力分。
(function () {
  const DATA_URL = "data/contribution.json";
  let DATA = [], K = {}, W = {}, META = {};
  let loading = null;
  function load() {
    if (!loading) {
      loading = fetch(DATA_URL).then(r => {
        if (!r.ok) throw new Error(`${DATA_URL}: HTTP ${r.status}`);
        return r.json();
      }).then(j => { DATA = j.players; K = j.K; W = j.W; META = j; });
    }
    return loading;
  }
  const VS = () => W.VS || 0;  // ショート動画の配点（無ければ0）
  // "2026-11-04" を「11月4日」にする
  const md = iso => iso ? `${Number(iso.slice(5, 7))}月${Number(iso.slice(8, 10))}日` : "";
  const WQKEY = { win: "Q1", second: "Q2", top4: "Q4", top8: "Q8", top16: "Q16", w3: "Q3" };
  const WQ_LABEL = { win: "優勝", second: "準優勝", top4: "ベスト4", top8: "ベスト8", top16: "決勝トーナメント進出", w3: "予選3勝" };
  const TOUR_LABEL = { win: "優勝", second: "準優勝", third: "3位", top8: "ベスト8" };
  // 世界大会（Shadowverse World Grand Prix 2026。2026-12-17〜）。配点は weights の G1・G2・G4・G8・GD（2026-12-23 に見直し:
  // 決勝トーナメントの上位を上げ、Grand Finals に進めなかった Day 1 出場を下げた）
  const WGKEY = { win: "G1", second: "G2", top4: "G4", top8: "G8", day1: "GD" };
  const WG_LABEL = { win: "優勝", second: "準優勝", top4: "3位（ベスト4）", top8: "ベスト8", day1: "Day 1 出場" };
  const ABBR_TAG = { CR: "CR", ZETA: "ZETA", DFM: "DFM", VRL: "VRL", MRG: "MRG", RC: "RC", RDL: "RDL", LVH: "LVH" };
  const ABBR = { "Crazy Raccoon": "CR", "ZETA DIVISION": "ZETA", "DetonatioN FocusMe": "DFM", "VARREL": "VRL", "MURASH GAMING": "MRG", "REJECT": "RC", "RIDDLE ORDER": "RDL", "レバンガ北海道": "LVH" };
  // グラフの色は6つの分類にまとめる（2026-12-25 利用者の指示。全ビヨンドなどを細かく分けない）。
  // PS／配信／大会（大会加点・WGP予選・世界大会）／ランクマッチ（全ビヨンドを含む）／活動（チーム活動・チーム横断・国内活動）／その他（note・表彰・手入力の補正）。
  // 項目ごとの点は、選手ごとの「点数の計算」の表で分けて出す
  // 色合いは分類をまとめる前の色を使う（2026-12-25 利用者の指示。各分類の中心の項目の色: PS・配信・大会加点・ランクマッチ・チーム活動・note）
  const COL = { comp: "#2A78D6", send: "#EB6834", tour: "#0D366B", lad: "#D55181", act: "#2BA3B8", etc: "#8B5CC9", adj: "#8A8F98", muted: "#C9C8C2", ink: "#1F1E1D", sub: "#6B6A66" };
  const LEGEND = [["PS", COL.comp], ["配信", COL.send], ["大会", COL.tour], ["ランクマッチ", COL.lad], ["活動", COL.act], ["その他", COL.etc]];
  // チーム活動・チーム横断の点数（参加件数を、最多の選手を満点にして対数で比べる。2026-12-08〜）
  const actPts = (n, max, w) => n > 0 && max > 0 ? w * Math.log(1 + n) / Math.log(1 + max) : 0;

  const fmt = (v, d = 0) => Number(v).toLocaleString("ja-JP", { minimumFractionDigits: d, maximumFractionDigits: d });
  // 小数第1位への丸め（偶数丸め。集計時と同じ丸め方）
  const r1 = v => { const x = v * 10, f = Math.floor(x), d = x - f; if (Math.abs(d - 0.5) < 1e-9) return (f % 2 === 0 ? f : f + 1) / 10; return Math.round(x) / 10; };
  const lg = (v, max) => v < 1000 ? 0 : Math.log10(v / 1000) / Math.log10(max / 1000);
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const playerHref = name => `player.html?name=${encodeURIComponent(name)}#contribution`;

  function sendParts(r) {
    if (r.s === null) return null;
    if (r.est) { const t = r.s / 35 * (W.LT + W.LM + W.V + VS()); return { live: t, video: 0, short: 0, total: t }; }
    // lconv: ライブ配信の再生数に当たる数字が無い選手（Bilibiliが主な配信先）。投稿動画とショートだけ計算し、
    // ライブの2項目は parts() で他の項目から換算する（2026-11-29〜）
    if (r.lconv) {
      const video = lg(r.up, K.umax) * W.V, short = VS() ? lg(r.sh || 0, K.smax || 1) * VS() : 0;
      return { live: 0, video, short, total: video + short, lconv: true };
    }
    const live = lg(r.ls, K.tmax) * W.LT + lg(r.lm, K.mmax) * W.LM;
    const video = lg(r.up, K.umax) * W.V;
    // ショート動画は通常の投稿動画と分けて、ショートだけの合計再生数で比べる（2026-11-18〜）
    const short = VS() ? lg(r.sh || 0, K.smax || 1) * VS() : 0;
    return { live, video, short, total: live + video + short };
  }
  function parts(r) {
    const comp = r.c * W.C / 45;
    const award = r.pr * W.P + r.bb * W.B;
    const note = r.nt / 3 * W.N;
    const bonus = r.tour.reduce((s, t) => s + (W[t] || 0), 0);
    const wq = r.wq ? (W[WQKEY[r.wq]] || 0) : 0;
    const wg = r.wg ? (W[WGKEY[r.wg]] || 0) : 0;
    // ランクマッチ補正: 回数を、最多の選手を満点にして対数で比べる（2026-12-23〜。それまでは回数に比例。
    // 少ない回数でもトップ100に入ったことを評価するため。チーム活動と同じ形の式）
    const lad = r1(actPts(r.lad, K.ladmax, W.L));
    // 全ビヨンド（1つの期間で7クラスすべてトップ100。2026-12-24〜）: プロ入り後（7月以降）は1回 FBP 点、それより前は FBA 点
    const fb = (r.fb || []).reduce((a, x) => a + (x[1] ? (W.FBP || 0) : (W.FBA || 0)), 0);
    // 国内活動（海外の選手の母国での活動。2026-12-24〜）: 配信1時間 DS 点（上限 DSM）、フォロワー1,000人で DF 点（上限 DFM）、出演1件 DA 点
    const dm = r.dom;
    const domS = dm ? Math.min(dm.sh * (W.DS || 0), W.DSM || 0) : 0;
    const domF = dm ? Math.min(dm.fo / 1000 * (W.DF || 0), W.DFM || 0) : 0;
    const domA = dm ? dm.acts.length * (W.DA || 0) : 0;
    const dom = r1(domS + domF + domA);
    const sp = sendParts(r);
    let send = 0, conv = 0, base;
    if (sp === null) {
      const denom = W.C + W.N + W.P + W.B;
      base = (comp + note + award) * (W.C + W.LT + W.LM + W.V + VS() + W.N + W.P + W.B) / denom;
      conv = base - comp - note - award;
    } else if (sp.lconv) {
      const known = comp + note + award + sp.video + sp.short;
      conv = known * (W.LT + W.LM) / (W.C + W.N + W.P + W.B + W.V + VS());
      send = sp.total;
      // 本国基準（2026-12-24〜）: 日本の採点はライブ配信の再生数が中心で、本国の主な形が投稿動画の選手（Bilibili）は低く出る。
      // 本国の主な形（Bilibili の投稿動画）を、日本の選手のライブ配信と同じ2項目（合計 LT・1本あたり LM）で採点し、
      // 日本基準（換算を含む）より高ければそちらを使う。同じ動画を二重に数えないよう、本国基準では投稿動画の項目は使わない
      if (r.home) {
        const hl = Math.min(1, lg(r.home.tot, K.tmax)) * W.LT, hm = Math.min(1, lg(r.home.med, K.mmax)) * W.LM;
        if (hl + hm + sp.short > sp.total + conv) { sp.home = { hl, hm, jp: sp.total + conv }; send = hl + hm + sp.short; conv = 0; }
      }
      base = comp + note + award + send + conv;
    } else {
      send = sp.total;
      base = comp + send + note + award;
    }
    // チーム活動（個人の点。2026-12-24〜）: チームのチーム活動のうち本人が出た割合 × TP ＋ 配信者として開いた件数（対数）× TH。
    // チームとしての活動の量・続き方・広さは、チームの貢献度の方で採点する（teamScores）
    // 2026-12-25 から、個人のチーム活動は参加件数を対数で比べる元の式（配点 TI）に戻した（利用者の指示。出た割合の式では、多く開いている選手が低く出た）
    const tact = W.TI !== undefined ? actPts(r.ta || 0, K.tamax, W.TI) : W.TP !== undefined ? (r.tar || 0) * W.TP + actPts(r.tah || 0, K.tahmax || 1, W.TH || 0) : actPts(r.ta || 0, K.tamax, W.T || 0);
    // 主催（自分で開いた大会・リーグ。1件 OR 点。2026-12-25〜）
    const org = (r.org || []).length * (W.OR || 0);
    const xact = actPts(r.xa || 0, K.xamax, W.X || 0);
    // 手入力の個人の補正（contribution_manual.json の players[].adjustments。マイナスもある）
    const adj = (r.adj || []).reduce((a, x) => a + Number(x[1] || 0), 0);
    return { comp, send, note, award, bonus, wq, wg, lad, fb, dom, domS, domF, domA, tact, xact, org, adj, conv, sp, total: r1(r1(base) + bonus + wq + wg + lad + fb + dom + tact + xact + org + adj) };
  }
  let cache = null;
  function ranking() {
    if (cache) return cache;
    const rows = DATA.map(r => ({ r, ...parts(r) }));
    rows.sort((a, b) => b.total - a.total || DATA.indexOf(a.r) - DATA.indexOf(b.r));
    const pos = new Map(); rows.forEach((x, i) => pos.set(x.r.p, i + 1));
    cache = { rows, pos };
    return cache;
  }

  function rankSVG(rows) {
    const x0 = 250, w = 440, y0 = 72, rh = 22, sx = v => Math.max(v, 0) * w / 100;
    const H = y0 + rows.length * rh + 24;
    let s = `<svg viewBox="0 0 760 ${H}" role="img" aria-label="全${rows.length}選手の貢献度ランキング" font-size="12">`;
    // 凡例は左から並べ、右端を超えたら次の行へ
    let lx = 250, ly = 14;
    const legend = LEGEND;
    legend.forEach(([t, c]) => {
      const lw = 18 + t.length * 12 + 16;
      if (lx + lw > 750) { lx = 250; ly += 20; }
      s += `<rect x="${lx}" y="${ly}" width="12" height="12" fill="${c}"/><text x="${lx + 18}" y="${ly + 10}" fill="${COL.sub}">${t}</text>`;
      lx += lw;
    });
    s += `<text x="70" y="58" fill="${COL.sub}" font-size="11">選手</text><text x="188" y="58" fill="${COL.sub}" font-size="11">チーム</text>`;
    rows.forEach((x, i) => {
      const y = y0 + i * rh, r = x.r; let cx = x0;
      const seg = (v, c, extra = "") => { const ww = sx(v); const out = ww > 0 ? `<rect x="${cx.toFixed(2)}" y="${y}" width="${ww.toFixed(2)}" height="14" fill="${c}" ${extra}/>` : ""; cx += ww; return out; };
      // チームを脱退した選手（common.js の DEPARTED_PLAYERS）は、行を薄くして名前に「（脱退）」を付ける（2026-12-25〜）
      const dep = typeof isDeparted === "function" && isDeparted(r.p);
      if (dep) s += `<g opacity="0.4">`;
      s += `<text x="58" y="${y + 11}" text-anchor="end" fill="${COL.sub}">${i + 1}</text>`;
      s += `<a href="${playerHref(r.p)}"><text x="70" y="${y + 11}" fill="${COL.ink}">${esc(r.p)}${dep ? "（脱退）" : ""}</text></a>`;
      s += `<text x="188" y="${y + 11}" fill="${COL.sub}" font-size="11">${ABBR[r.t] || esc(r.t)}</text>`;
      s += seg(x.comp, COL.comp);
      s += seg(x.send, COL.send, r.est ? 'fill-opacity="0.45"' : "");
      if (x.conv > 0) { const ww = sx(x.conv); s += `<rect x="${cx.toFixed(2)}" y="${y + 0.5}" width="${ww.toFixed(2)}" height="13" fill="none" stroke="${COL.muted}" stroke-dasharray="3 2"/>`; cx += ww; }
      s += seg(x.bonus + (x.wq || 0) + (x.wg || 0), COL.tour);
      s += seg(x.lad + (x.fb || 0), COL.lad);
      s += seg(x.tact + x.xact + (x.dom || 0) + (x.org || 0), COL.act);
      s += seg(x.note + x.award + Math.max(x.adj, 0), COL.etc);
      if (x.adj < 0) s += minusSeg(cx, sx(-x.adj), y, 14);
      const end = Math.max(x0 + sx(x.total), cx);  // マイナスの補正がある行は、薄く塗った部分の右に数字を出す
      s += `<text x="${(end + 6).toFixed(2)}" y="${y + 11}" fill="${COL.ink}">${x.total.toFixed(1)}${r.s === null || r.lconv ? "（換算）" : ""}</text>`;
      if (dep) s += `</g>`;
    });
    return s + `</svg>`;
  }
  // チーム別の貢献度 = 所属選手の合計点の平均 ＋ チームの補正（チーム活動・チーム横断の点と、手入力のチームの補正）
  function teamScores(rows) {
    const TA = META.team_activity || { teams: {}, team_tmax: 1, team_xmax: 1 };
    const tagOf = Object.fromEntries(Object.entries(TA.teams).map(([tag, t]) => [t.name, tag]));
    const names = [...new Set(DATA.map(r => r.t))];
    return names.map(name => {
      const v = rows.filter(x => x.r.t === name), tag = tagOf[name];
      const t = TA.teams[tag] || { T: 0, X: 0 };
      const manual = (META.team_adjustments || {})[tag] || [];
      const avg = v.reduce((a, x) => a + x.total, 0) / v.length;
      // チームの活動点（2026-12-24〜）: 活動した日数（対数、4割）・活動した週の割合（3割）・1回あたりに出た選手の割合（3割）。
      // それぞれ最も高いチームを満点にする。チーム横断は個人の活動として選手の点にだけ入れる
      const NEW = W.TP !== undefined;
      const tp = NEW ? W.T * (0.4 * (t.days > 0 ? Math.log(1 + t.days) / Math.log(1 + (TA.team_daymax || 1)) : 0)
        + 0.3 * (t.weeks || 0) / (TA.team_weekmax || 1) + 0.3 * (t.share || 0) / (TA.team_sharemax || 1)) : actPts(t.T, TA.team_tmax, W.T || 0);
      const xp = NEW ? 0 : actPts(t.X, TA.team_xmax, W.X || 0);
      const mp = manual.reduce((a, x) => a + Number(x[1] || 0), 0);
      return { t: name, tag, n: v.length, avg, tp, xp, mp, manual, T: t.T, X: t.X, days: t.days || 0, weeks: t.weeks || 0, share: t.share || 0, total: r1(avg + tp + xp + mp) };
    }).sort((a, b) => b.total - a.total);
  }
  // マイナスの補正は、棒の右端からその分を薄く塗って破線で囲む（見えている濃い部分の長さが合計点になる）
  function minusSeg(endX, width, y, h) {
    const x = Math.max(endX - width, 0);
    return `<rect x="${x.toFixed(2)}" y="${y + 0.5}" width="${(endX - x).toFixed(2)}" height="${h - 1}" fill="#ffffff" fill-opacity="0.8" stroke="${COL.adj}" stroke-dasharray="3 2"/>`;
  }
  function teamSVG(rows) {
    const teams = teamScores(rows);
    const all = rows.reduce((a, x) => a + x.total, 0) / rows.length;
    const x0 = 230, w = 440, y0 = 120, rh = 34, sx = v => Math.max(v, 0) / 100 * w;
    let s = `<svg viewBox="0 0 760 ${y0 + teams.length * rh + 16}" role="img" aria-label="チーム別の貢献度" font-size="13">`;
    s += `<text x="40" y="32" font-size="17" fill="${COL.ink}">チームの貢献度は ${esc(teams[0].t)} が最高</text>`;
    s += `<text x="40" y="56" fill="${COL.sub}">所属選手の合計点の平均に、チームの補正を足した点。${esc(META.progress)}終了時点</text>`;
    s += `<text x="40" y="78" fill="${COL.sub}" font-size="12">全選手の平均は ${all.toFixed(1)} 点</text>`;
    const legend = [["所属選手の平均", COL.comp], ["チームの活動", COL.act]].concat(teams.some(t => t.mp) ? [["その他の補正", COL.adj]] : []);
    let lx = 40;
    legend.forEach(([t, c]) => { s += `<rect x="${lx}" y="90" width="12" height="12" fill="${c}"/><text x="${lx + 18}" y="100" fill="${COL.sub}" font-size="12">${t}</text>`; lx += 18 + t.length * 12 + 18; });
    teams.forEach((t, i) => {
      const y = y0 + i * rh;
      let cx = x0;
      const seg = (v, c) => { const ww = sx(v); const out = ww > 0 ? `<rect x="${cx.toFixed(2)}" y="${y}" width="${ww.toFixed(2)}" height="20" fill="${c}"/>` : ""; cx += ww; return out; };
      s += `<text x="40" y="${y + 15}" fill="${COL.ink}">${esc(t.t)}</text><text x="${x0 - 12}" y="${y + 15}" text-anchor="end" fill="${COL.sub}" font-size="11">${t.n}名</text>`;
      s += seg(t.avg, COL.comp) + seg(t.tp + t.xp, COL.act) + seg(Math.max(t.mp, 0), COL.adj);
      if (t.mp < 0) s += minusSeg(cx, sx(-t.mp), y, 20);
      s += `<text x="${(cx + 8).toFixed(2)}" y="${y + 15}" fill="${COL.ink}">${t.total.toFixed(1)}</text>`;
    });
    return s + `</svg>`;
  }

  // 評価の基準（どの活動をどう点にするか。配点は weights から読むので、配点を変えても文はそのまま。2026-12-25〜）
  // 配信用のスライドの1枚目にも同じ内容を使う（共有フォルダーの 評価基準_スライド用.md）
  function criteriaHTML() {
    const n = v => fmt(v, v % 1 ? 1 : 0);
    const rowsC = [
      [COL.comp, "PS", "公式戦の個人戦（バトル1〜3）の勝敗", `勝ち数と、試合数で補正した勝率から出す。一番高い選手が${n(W.C)}点`],
      [COL.send, "配信", "ライブ配信、投稿動画、ショート動画の再生数", `ライブの合計${n(W.LT)}点、ライブ1本あたり（中央値）${n(W.LM)}点、投稿動画${n(W.V)}点、ショート${n(VS())}点。Twitch・Bilibili も換算して入れる`],
      [COL.tour, "大会", "公式戦以外の大会、WGP予選、世界大会の成績", `大会は優勝${n(W.win)}点・準優勝${n(W.second)}点・3位${n(W.third)}点・ベスト8 ${n(W.top8)}点。WGP予選は優勝${n(W.Q1)}点から。世界大会は優勝${n(W.G1)}点から`],
      [COL.lad, "ランクマッチ", "各クラスの100位以内に入った回数、全ビヨンド", `7月以降の回数で、一番多い選手が${n(W.L)}点。1つの期間で7クラスすべて100位以内に入る全ビヨンドは1回${n(W.FBP)}点`],
      [COL.act, "活動", "チームの活動、他チームとの活動、大会の主催、海外の選手の母国での活動", `チーム活動は最大${n(W.TI)}点、他チームとの配信や外部大会のコーチ・解説は最大${n(W.X)}点、自分で開いた大会・リーグは1件${n(W.OR)}点。海外の選手は母国での配信と出演も入れる`],
      [COL.etc, "その他", "公式の表彰、note の記事", `プロモーションスター賞${n(W.P)}点、ベストバウト賞${n(W.B)}点、note は最大${n(W.N)}点`],
    ];
    return `
      <h2 class="contrib-title">評価の基準</h2>
      <p class="contrib-note">試合の強さに加えて、配信や大会、チームの活動など、シャドバPSを盛り上げた活動を点にしています。再生数や回数は、一番多い選手を満点にして比べます。差が開きすぎないよう対数で比べるので、少ない数でも点が入ります。毎日計算し直すため、ほかの選手が伸びると点が下がることがあります。</p>
      <div class="table-scroll"><table class="rank-table contrib-criteria">
        <thead><tr><th>分類</th><th>評価する活動</th><th>点の付け方</th></tr></thead>
        <tbody>${rowsC.map(([c, k, what, how]) => `<tr><td class="item"><span class="contrib-criteria__sw" style="background:${c}"></span>${k}</td><td>${what}</td><td>${how}</td></tr>`).join("")}</tbody>
      </table></div>`;
  }

  async function renderPage(el) {
    try { await load(); } catch (err) { el.innerHTML = loadErrorHTML(err); return; }
    const { rows } = ranking();
    el.innerHTML = `
      <h2 class="contrib-title">貢献度ランキング</h2>
      <div class="contrib-chart">${rankSVG(rows)}</div>
      <p class="contrib-note">チーム名は略称です。CRはCrazy Raccoon、ZETAはZETA DIVISION、DFMはDetonatioN FocusMe、VRLはVARREL、MRGはMURASH GAMING、RCはREJECT、RDLはRIDDLE ORDER、LVHはレバンガ北海道です。選手名を押すと、その選手のページで点数の計算内訳を確認できます。${esc(META.progress)}終了時点の成績と${md(META.live_to)}までの配信データで、毎日自動で計算し直しています。表彰・大会結果・noteは手入力です。</p>
      ${criteriaHTML()}
      <h2 class="contrib-title">チーム別の貢献度</h2>
      <div class="contrib-chart">${teamSVG(rows)}</div>
      ${teamActivityHTML()}`;
  }

  // チームの活動点と、判定した活動の一覧（scripts/team_activity.py。2026-12-08〜）
  const KIND_LABEL = { team_stream: "チーム配信", team_account: "チームアカウント", team_event: "チームのイベント", amateur_match: "アマチュアとの対抗戦", cross_stream: "他チームとの配信", cross_event: "外部大会・公式の場" };
  function activityItemsHTML(a) {
    return a.items.map(it => `${it[1] ? `<a href="${esc(it[1])}" target="_blank" rel="noopener">${esc(it[0])}</a>` : esc(it[0])}${it[2] ? `（${esc(it[2])}）` : ""}`).join("<br>");
  }
  function teamActivityHTML() {
    const TA = META.team_activity;
    if (!TA) return "";
    const teams = teamScores(ranking().rows);
    const anyManual = teams.some(t => t.manual.length);
    const NEW = W.TP !== undefined;
    const rowsHTML = teams.map((t, i) => `<tr><td class="num">${i + 1}</td><td>${esc(t.t)}</td><td class="num">${fmt(t.avg, 2)}</td>${NEW
      ? `<td class="num">${t.days}日</td><td class="num">${Math.round(t.weeks * 100)}%</td><td class="num">${Math.round(t.share * 100)}%</td><td class="num">${fmt(t.tp, 2)}</td>`
      : `<td class="num">${t.T}件</td><td class="num">${fmt(t.tp, 2)}</td><td class="num">${t.X}件</td><td class="num">${fmt(t.xp, 2)}</td>`}${anyManual ? `<td>${t.manual.length ? t.manual.map(m => `${esc(m[0])} ${Number(m[1]) > 0 ? "＋" : ""}${fmt(Number(m[1]), 2)}${m[2] ? `（${esc(m[2])}）` : ""}`).join("<br>") : "-"}</td>` : ""}<td class="num"><b>${t.total.toFixed(1)}</b></td></tr>`).join("");
    const acts = TA.activities.slice().reverse();
    const list = acts.map(a => `<tr><td class="contrib-act-date">${md(a.date)}</td><td>${KIND_LABEL[a.kind] || a.kind}</td><td>${a.teams.map(t => esc(ABBR_TAG[t] || t)).join("・")}</td><td>${a.players.map(esc).join("、") || "-"}</td><td>${activityItemsHTML(a)}</td></tr>`).join("");
    return `
      <h2 class="contrib-title">チームの補正</h2>
      <div class="contrib-scroll"><table class="rank-table contrib-team-act"><thead><tr><th class="num">順位</th><th>チーム</th><th class="num">所属選手の平均</th>${NEW
        ? `<th class="num">活動した日</th><th class="num">活動した週</th><th class="num">1回あたりの参加率</th><th class="num">チームの活動点（${W.T}点満点）</th>`
        : `<th class="num">チーム活動</th><th class="num">点（${W.T}点満点）</th><th class="num">チーム横断</th><th class="num">点（${W.X}点満点）</th>`}${anyManual ? "<th>その他の補正</th>" : ""}<th class="num">チームの貢献度</th></tr></thead><tbody>${rowsHTML}</tbody></table></div>
      ${NEW ? `<p class="contrib-note">${md(TA.from)}（最終ドラフトの翌日）以降の活動です。チームの活動点は、活動した日数（4割。対数で比べる）、活動した週の割合（3割）、1回あたりに出た選手の割合（3割。公式チャンネルの動画は除く）を、それぞれ最も高いチームを満点にして合わせたもので、所属選手の合計点の平均に足しています。チーム活動は、同じチームの選手が2人以上出た配信、「公開チーム練習」「チーム配信」などの配信、チームの公式YouTubeのシャドバの動画・配信、チームのイベント、アマチュアとの対抗戦です。他チームの選手との配信や外部大会のコーチ・解説（チーム横断）は、個人の活動として選手の点にだけ入れています。</p>` : `<p class="contrib-note">${md(TA.from)}（最終ドラフトの翌日）以降の活動の件数です。チーム活動は、同じチームの選手が2人以上出た配信（同じ日の配信は何本あっても1件）、チームの公式YouTubeのシャドバの動画・配信、チームのイベントです。チーム横断は、他チームのPS選手が出た配信と、外部大会のコーチ・解説や公式の場への出演です。件数は、最多のチームを満点にして対数で比べ、チームの補正として所属選手の合計点の平均に足しています。選手の貢献度には、その選手が参加した件数で同じように点を付けています（チームの補正とは別に数えています）。${TA.has_descriptions ? "" : "配信の概要欄はまだ取得していないため、今はタイトルだけで判定しています。"}</p>`}
      <details class="contrib-acts"><summary>判定した活動の一覧（${acts.length}件）</summary>
        <div class="contrib-scroll"><table class="rank-table contrib-act-list"><thead><tr><th>日付</th><th>種類</th><th>チーム</th><th>参加した選手</th><th>配信・内容</th></tr></thead><tbody>${list}</tbody></table></div>
        <p class="contrib-note">選手の配信は、タイトル・概要欄に出てくる選手名と「チーム配信」「公開チーム練習」などの言葉から自動で判定しています。誤りがあれば data/team_activity.json の除外リストで直します。</p>
      </details>`;
  }

  const SRC = {
    comp: () => [`Premier Series 公式サイトの試合結果（${META.progress}終了時点。SVPS選手データの通算成績）`, "rounds.html"],
    send: () => [`SVPS選手データ（YouTube Data APIで取得した配信ごとの再生数、${md(META.live_to)}更新）`, "streams.html"],
    uploads: () => [`SVPS選手データ（YouTube Data APIで取得した投稿動画の再生数、${md(META.uploads_updated)}更新）`, "index.html"],
    uploadsRef: ["shadowverse-reference.com の投稿動画の再生回数（11月4日時点。取得元の更新停止のため固定）", "https://shadowverse-reference.com/"],
    repo: ["SVPS選手データの公開リポジトリ（data/streams.json、data/uploads.json、data/contribution_manual.json）", "https://github.com/hirobosu-staff/svps-data"],
    twitch: ["TwitchTracker の配信一覧（配信ごとの平均同接・最大同接・配信時間。11月28日までの配信を11月30日に取り込み。data/twitch_streams.json）と、それ以降は配信中に記録した同接（data/live_sessions）", "https://twitchtracker.com/chappy916/streams"],
    twConv: ["SVPS選手データの換算式（data/twitch_conversion.json。YouTubeの配信の再生数と、shadowverse-reference.comの視聴時間から求めた式）", "https://github.com/hirobosu-staff/svps-data/blob/main/data/twitch_conversion.json"],
    bili: () => META.bilibili_src === "vision"
      ? [`Shadowverse Vision（Bilibiliの投稿動画の再生数、${md(META.bilibili_updated)}更新）`, "https://shadowverse-vision.com/streams?view=ranking&metric=videoViews"]
      : [`SVPS選手データ（Bilibiliの投稿動画の再生数、${md(META.bilibili_updated)}更新。data/bilibili_videos.json）`, "https://github.com/hirobosu-staff/svps-data/blob/main/data/bilibili_videos.json"],
    watch: ["SVPS選手データ（shadowverse-reference.comから取得した視聴時間、11月4日更新）", "index.html"],
    award1: ["Shadowverse Vision アワード", "https://shadowverse-vision.com/awards"],
    award2: ["Premier Series 公式サイト 第2回アワード表彰結果", "https://ps.shadowverse-wb.com/26-27/news/369/"],
    noteTag: ["noteの「#シャドバPS」タグ記事一覧", "https://note.com/hashtag/%E3%82%B7%E3%83%A3%E3%83%89%E3%83%90PS"],
    ladder: ["SVPS選手データ（svlabo.jpのランクマッチ上位100名の記録）", "beyond.html"],
    rating: ["Shadowverse Vision ゲーム内レート", "https://shadowverse-vision.com/rating"],
    wq1: ["Premier Series 公式サイト WGP Qualifier 2026 大会結果のお知らせ（決勝トーナメント表）", "https://ps.shadowverse-wb.com/26-27/news/381/"],
    wq2: ["Premier Series 公式サイト WGP Qualifier 2026 開催のお知らせ（大会形式）", "https://ps.shadowverse-wb.com/26-27/news/375/"],
    wq3: ["Premier Series 公式X（11月14日 スイスドロー各回戦の結果画像）", "https://x.com/shadowversePS"],
    wq4: ["シャドラボ Premier Series WGP Qualifier 2026 結果＆デッキ分布", "https://svlabo.jp/blog-entry-2027.html"],
    wg1: ["gamebiz「WGP 2026」Grand Finals レポート（トーナメント結果）", "https://gamebiz.jp/news/436919"],
    wg2: ["GameWith WGP 2026 の出場選手34名と使用デッキ", "https://gamewith.jp/shadowverse-wb/595072"]
  };
  const link = s => /^https?:/.test(s[1]) ? `<a href="${s[1]}" target="_blank" rel="noopener">${esc(s[0])}</a>` : `<a href="${s[1]}">${esc(s[0])}</a>`;

  // player.html の「貢献度」欄。該当する選手がいなければ何も表示しない。
  // 順位の推移（data/contribution_history.json。scripts/record_contribution.py が毎日記録する。2026-12-23〜）。
  // 直近の記録を新しい順に8件まで並べ、1週間前（無ければ一番古い記録）からの順位の変化を書く
  async function historyHTML(name) {
    let h = null;
    try { const res = await fetch("data/contribution_history.json"); if (res.ok) h = (await res.json()).players[name]; } catch (e) { h = null; }
    if (!h || !h.length) return "";
    const last = h[h.length - 1];
    const weekAgo = new Date(new Date(last[0]).getTime() - 7 * 864e5).toISOString().slice(0, 10);
    const base = [...h].reverse().find(x => x[0] <= weekAgo) || h[0];
    const d = base[2] - last[2];
    const change = base === last ? `記録は${md(h[0][0])}から（毎日1回）` :
      `${md(base[0])}から${d > 0 ? `${d}つ上がった` : d < 0 ? `${-d}つ下がった` : "変わらず"}（${last[1] - base[1] >= 0 ? "+" : ""}${fmt(last[1] - base[1], 1)}点）`;
    return `<h3 class="contrib-sub">順位の推移</h3><p style="font-size:13px;margin:4px 0 6px">${change}</p>
      <div class="contrib-scroll"><table class="rank-table"><thead><tr><th>日付</th><th class="num">順位</th><th class="num">点数</th></tr></thead><tbody>
      ${[...h].reverse().slice(0, 8).map(x => `<tr><td>${md(x[0])}</td><td class="num">${x[2]}位</td><td class="num">${fmt(x[1], 1)}</td></tr>`).join("")}</tbody></table></div>`;
  }

  async function renderPlayer(el, name) {
    try { await load(); } catch (err) { el.innerHTML = ""; return; }
    const r = DATA.find(d => d.p === name);
    if (!r) { el.innerHTML = ""; return; }
    const { pos } = ranking();
    const x = parts(r);
    const histHTML = await historyHTML(r.p);
    const rows = [];
    const raw = r.w + r.l === 0 ? 0 : 3 * r.w + 10 * (r.w + 2.5) / (r.w + r.l + 5);
    rows.push(`<tr><td class="item">PS</td><td>選手戦（バトル1〜3）${r.w}勝${r.l}敗</td><td class="f">${
      r.w + r.l === 0 ? "出場なしのため0点" :
      `素点 = 3 × ${r.w} ＋ 10 × (${r.w} ＋ 2.5) ÷ (${r.w} ＋ ${r.l} ＋ 5) = ${fmt(raw, 2)}<br>点数 = ${fmt(raw, 2)} ÷ ${K.cmax}（全選手の最高素点） × ${W.C} = ${fmt(x.comp, 2)}`}</td><td class="num">${fmt(x.comp, 2)}</td></tr>`);
    if (r.s === null) {
      rows.push(`<tr><td class="item">配信</td><td>主な配信先がBilibiliのため、再生数を取得できません</td><td class="f">配信は0点とせず、それ以外の項目の合計を全体の満点に換算します。<br>換算後 = (PS ＋ note ＋ 表彰) × (${W.C} ＋ ${W.LT} ＋ ${W.LM} ＋ ${W.V} ＋ ${VS()} ＋ ${W.N} ＋ ${W.P} ＋ ${W.B}) ÷ (${W.C} ＋ ${W.N} ＋ ${W.P} ＋ ${W.B})<br>換算による上乗せ分 = ${fmt(x.conv, 2)}</td><td class="num">${fmt(x.conv, 2)}</td></tr>`);
    } else if (r.est) {
      rows.push(`<tr><td class="item">配信</td><td>Twitchのみで配信しているため、YouTubeの再生数がありません。配信先を問わない視聴時間はシーズン中${fmt(r.wt)}時間です。</td><td class="f">再生数を取得できた${K.n}名で、視聴時間と配信点（35点満点）の関係を求めた式に当てはめています。<br>推計値 = −${fmt(-K.a, 2)} ＋ ${fmt(K.b, 3)} × log10(${fmt(r.wt)}) = ${fmt(r.s, 1)}（35点満点）<br>点数 = ${fmt(r.s, 1)} ÷ 35 × (${W.LT} ＋ ${W.LM} ＋ ${W.V} ＋ ${VS()}) = ${fmt(x.send, 2)}</td><td class="num">${fmt(x.send, 2)}</td></tr>`);
    } else if (r.tw) {
      const tc = META.twitch_conversion || {};
      const a1 = W.LT * lg(r.ls, K.tmax), a2 = W.LM * lg(r.lm, K.mmax);
      rows.push(`<tr><td class="item">配信</td><td colspan="2">Twitchのみで配信しています。Twitchには配信ごとの再生数が無いため、配信1本ごとの平均同接と配信時間を次の式に当てはめて、YouTubeの配信と同じ尺度の再生数に換算し、YouTubeの選手と同じ方法で採点します。<br>log10(再生数) = ${fmt(tc.a, 4)} ＋ ${fmt(tc.b, 4)} × log10(平均同接) ＋ ${fmt(tc.c, 4)} × log10(配信時間〔時間〕)<br>式は、YouTubeだけで配信している${tc.n}名の${tc.period ? `${md(tc.period[0])}〜${md(tc.period[1])}` : ""}の配信（1本あたり再生数・平均同接・1本あたり配信時間）から求めました（決定係数 ${tc.r2}）。</td><td></td></tr>`);
      rows.push(`<tr><td class="item sub">ライブ合計</td><td>${md(META.live_from)}〜${md(META.live_to)}のTwitchの配信${r.ln}本（合計${fmt(r.th, 1)}時間、平均同接の平均${fmt(r.ta, 1)}）、換算した再生数の合計${fmt(r.ls)}回</td><td class="f">${W.LT} × log10(${fmt(r.ls)} ÷ 1,000) ÷ log10(${fmt(K.tmax)} ÷ 1,000) = ${fmt(a1, 2)}</td><td class="num">${fmt(a1, 2)}</td></tr>`);
      rows.push(`<tr><td class="item sub">1本あたり</td><td>同期間の1本あたり換算再生数の中央値 ${fmt(r.lm)}回</td><td class="f">${W.LM} × log10(${fmt(r.lm)} ÷ 1,000) ÷ log10(${fmt(K.mmax)} ÷ 1,000) = ${fmt(a2, 2)}</td><td class="num">${fmt(a2, 2)}</td></tr>`);
      rows.push(`<tr><td class="item sub">投稿動画</td><td>YouTubeチャンネルが無いため0本</td><td class="f">0点</td><td class="num">${fmt(x.sp.video, 2)}</td></tr>`);
      if (VS()) rows.push(`<tr><td class="item sub">ショート</td><td>YouTubeチャンネルが無いため0本</td><td class="f">0点</td><td class="num">${fmt(x.sp.short, 2)}</td></tr>`);
    } else if (r.lconv && x.sp.home) {
      const h = r.home;
      rows.push(`<tr><td class="item">配信</td><td colspan="2">本国基準で採点しています。日本の採点はライブ配信の再生数が中心ですが、中国で主流の Bilibili は投稿動画が主な形のため、Bilibili の投稿動画を日本の選手のライブ配信と同じ2項目（合計・1本あたり）で採点します。日本基準（投稿動画・ショートとライブの換算で${fmt(x.sp.home.jp, 2)}点）より高いため、こちらを使います。同じ動画を二重に数えないよう、投稿動画の項目は使いません。</td><td></td></tr>`);
      rows.push(`<tr><td class="item sub">合計（本国基準）</td><td>${esc(h.pf)}の${esc(h.kind)} ${h.n}本 合計${fmt(h.tot)}回</td><td class="f">${W.LT} × log10(${fmt(h.tot)} ÷ 1,000) ÷ log10(${fmt(K.tmax)}（日本の選手のライブ合計の最高）÷ 1,000) = ${fmt(x.sp.home.hl, 2)}</td><td class="num">${fmt(x.sp.home.hl, 2)}</td></tr>`);
      rows.push(`<tr><td class="item sub">1本あたり（本国基準）</td><td>${esc(h.kind)}の再生数の中央値 ${fmt(h.med)}回</td><td class="f">${W.LM} × log10(${fmt(h.med)} ÷ 1,000) ÷ log10(${fmt(K.mmax)}（日本の選手のライブ1本あたりの最高）÷ 1,000)${h.med > K.mmax ? `（最高を超えるため満点）` : ""} = ${fmt(x.sp.home.hm, 2)}</td><td class="num">${fmt(x.sp.home.hm, 2)}</td></tr>`);
      if (VS()) rows.push(`<tr><td class="item sub">ショート</td><td>同期間のYouTubeのショート動画${r.sn}本 合計${fmt(r.sh)}回</td><td class="f">${VS()} × log10(${fmt(r.sh || 0)} ÷ 1,000) ÷ log10(${fmt(K.smax)} ÷ 1,000) = ${fmt(x.sp.short, 2)}</td><td class="num">${fmt(x.sp.short, 2)}</td></tr>`);
    } else if (r.lconv) {
      rows.push(`<tr><td class="item">配信</td><td colspan="2">主な配信先がBilibiliで、ライブ配信の再生数に当たる数字が無いため、ライブの2項目（ライブ合計・1本あたり）だけを他の項目から換算します。投稿動画とショートは、YouTubeとBilibiliの再生数で計算します。</td><td></td></tr>`);
      rows.push(`<tr><td class="item sub">ライブ（換算）</td><td>Bilibiliのライブ配信</td><td class="f">換算 = (PS ＋ note ＋ 表彰 ＋ 投稿動画 ＋ ショート) × (${W.LT} ＋ ${W.LM}) ÷ (${W.C} ＋ ${W.N} ＋ ${W.P} ＋ ${W.B} ＋ ${W.V} ＋ ${VS()})<br>= (${fmt(x.comp, 2)} ＋ ${fmt(x.note, 2)} ＋ ${fmt(x.award, 2)} ＋ ${fmt(x.sp.video, 2)} ＋ ${fmt(x.sp.short, 2)}) × ${W.LT + W.LM} ÷ ${W.C + W.N + W.P + W.B + W.V + VS()} = ${fmt(x.conv, 2)}</td><td class="num">${fmt(x.conv, 2)}</td></tr>`);
      rows.push(`<tr><td class="item sub">投稿動画</td><td>レギュラーシーズン中（${md(META.uploads_since)}〜）の投稿動画（ショートを除く）${r.un}本 合計${fmt(r.up)}回<br>うちBilibili ${r.bbn}本 ${fmt(r.bbu)}回${META.bilibili_src === "vision" ? "（Shadowverse Vision の集計。6月21日以降に投稿された動画）" : "（本人が共同クレジットに入っている動画を含み、ライブ配信の録画は除く）"}</td><td class="f">${W.V} × log10(${fmt(r.up)} ÷ 1,000) ÷ log10(${fmt(K.umax)} ÷ 1,000) = ${fmt(x.sp.video, 2)}</td><td class="num">${fmt(x.sp.video, 2)}</td></tr>`);
      if (VS()) rows.push(`<tr><td class="item sub">ショート</td><td>同期間のYouTubeのショート動画${r.sn}本 合計${fmt(r.sh)}回</td><td class="f">${VS()} × log10(${fmt(r.sh || 0)} ÷ 1,000) ÷ log10(${fmt(K.smax)} ÷ 1,000) = ${fmt(x.sp.short, 2)}</td><td class="num">${fmt(x.sp.short, 2)}</td></tr>`);
    } else {
      const a1 = W.LT * lg(r.ls, K.tmax), a2 = W.LM * lg(r.lm, K.mmax);
      rows.push(`<tr><td class="item">配信</td><td colspan="2">YouTubeの再生数を${VS() ? "4" : "3"}つの指標に分け、それぞれ全選手の最高値を満点として対数で比べます。1,000回未満は0点です。</td><td></td></tr>`);
      rows.push(`<tr><td class="item sub">ライブ合計</td><td>${md(META.live_from)}〜${md(META.live_to)}のライブ配信${r.ln}本、合計${fmt(r.ls)}回</td><td class="f">${W.LT} × log10(${fmt(r.ls)} ÷ 1,000) ÷ log10(${fmt(K.tmax)} ÷ 1,000) = ${fmt(a1, 2)}</td><td class="num">${fmt(a1, 2)}</td></tr>`);
      rows.push(`<tr><td class="item sub">1本あたり</td><td>同期間の1本あたり再生数の中央値 ${fmt(r.lm)}回</td><td class="f">${W.LM} × log10(${fmt(r.lm)} ÷ 1,000) ÷ log10(${fmt(K.mmax)} ÷ 1,000) = ${fmt(a2, 2)}</td><td class="num">${fmt(a2, 2)}</td></tr>`);
      rows.push(`<tr><td class="item sub">投稿動画</td><td>${r.up_src === "youtube" ? `レギュラーシーズン中（${md(META.uploads_since)}〜）の投稿動画（ショートを除く）${r.un}本 合計${fmt(r.up)}回` : `レギュラーシーズン中の投稿動画 合計${fmt(r.up)}回（11月4日時点の値）`}</td><td class="f">${W.V} × log10(${fmt(r.up)} ÷ 1,000) ÷ log10(${fmt(K.umax)} ÷ 1,000) = ${fmt(x.sp.video, 2)}</td><td class="num">${fmt(x.sp.video, 2)}</td></tr>`);
      if (VS()) rows.push(`<tr><td class="item sub">ショート</td><td>${r.up_src === "youtube" ? `同期間のショート動画${r.sn}本 合計${fmt(r.sh)}回` : "取得前のため0点"}</td><td class="f">${VS()} × log10(${fmt(r.sh || 0)} ÷ 1,000) ÷ log10(${fmt(K.smax)} ÷ 1,000) = ${fmt(x.sp.short, 2)}</td><td class="num">${fmt(x.sp.short, 2)}</td></tr>`);
    }
    rows.push(`<tr><td class="item">note</td><td>${r.narts.length ? `7月以降の記事${r.narts.length}本<br>${r.narts.map(a => `<a href="${a[2]}" target="_blank" rel="noopener">${esc(a[0])}</a>（${esc(a[1])}）`).join("<br>")}` : "7月以降のnote記事は確認できませんでした"}</td><td class="f">${r.nt ? `評価 ${r.nt}点（3点満点）を配点に合わせて換算<br>${r.nt} ÷ 3 × ${W.N} = ${fmt(x.note, 2)}` : "0点"}</td><td class="num">${fmt(x.note, 2)}</td></tr>`);
    rows.push(`<tr><td class="item">表彰</td><td>${r.aw.length ? r.aw.map(a => `${esc(a[0])}（${esc(a[1])}）`).join("<br>") : "受賞なし"}</td><td class="f">${r.aw.length ? r.aw.map(a => `${esc(a[0])} ${a[2] === "P" ? W.P : W.B}点`).join("<br>") : "0点"}</td><td class="num">${fmt(x.award, 2)}</td></tr>`);
    rows.push(`<tr><td class="item">大会加点</td><td>${r.tr.length ? r.tr.map(t => `${esc(t[0])} ${esc(t[1])}`).join("<br>") : "7月以降の公式大会で上位入賞の記録なし"}</td><td class="f">${r.tr.length ? r.tr.map(t => `${TOUR_LABEL[t[2]]} ${W[t[2]]}点`).join("<br>") : "0点"}</td><td class="num">${fmt(x.bonus, 2)}</td></tr>`);
    const wqDesc = !r.wqs ? `出場なし（${esc(r.p)}選手はWGP 2026の出場権を獲得済み）`
      : `予選スイスドロー ${r.wqs}` + (r.wq && r.wq !== "w3" ? `、決勝トーナメント ${WQ_LABEL[r.wq]}（${esc(r.wqt)}）` : (r.wq === "w3" ? "、決勝トーナメント進出ならず" : "、3敗でドロップ"));
    const wqCalc = r.wq ? `${WQ_LABEL[r.wq]} ${W[WQKEY[r.wq]]}点` : `0点（決勝トーナメント進出 ${W.Q16}点、予選3勝 ${W.Q3}点に届かず）`;
    rows.push(`<tr><td class="item">WGP予選</td><td>${wqDesc}</td><td class="f">${r.wqs ? wqCalc : "0点"}</td><td class="num">${fmt(x.wq, 2)}</td></tr>`);
    rows.push(`<tr><td class="item">世界大会</td><td>${r.wg ? `Shadowverse World Grand Prix 2026 ${WG_LABEL[r.wg]}${r.wgt ? `（${esc(r.wgt)}）` : ""}` : "Shadowverse World Grand Prix 2026（12月10日・12日）に出場なし"}</td><td class="f">${r.wg ? `${WG_LABEL[r.wg]} ${W[WGKEY[r.wg]]}点（優勝${W.G1}点・準優勝${W.G2}点・3位${W.G4}点・ベスト8 ${W.G8}点・Day 1 出場${W.GD}点）` : "0点"}</td><td class="num">${fmt(x.wg, 2)}</td></tr>`);
    rows.push(`<tr><td class="item">ランクマッチ補正</td><td>7月以降（${META.ladder_periods.map(esc).join("・")}）にクラス別トップ100へ入った回数 ${r.ladw > 1 ? `${r.ladn}回（${r.ladw}倍して${r.lad}回分）` : `${r.lad}回`}</td><td class="f">${r.lad ? `${W.L} × log(1 ＋ ${r.lad}) ÷ log(1 ＋ ${K.ladmax}（最多回数）） = ${fmt(x.lad, 1)}` : "0点"}</td><td class="num">${fmt(x.lad, 1)}</td></tr>`);
    {
      const fbs = r.fb || [];
      const fbText = fbs.length ? fbs.map(f => `${esc(f[0])}（${f[1] ? "プロ入り後" : "プロ入り前"}${f[2] === "manual" ? "。期間中のため手入力" : ""}）`).join("、") : "なし";
      const nPro = fbs.filter(f => f[1]).length, nPre = fbs.length - nPro;
      rows.push(`<tr><td class="item">全ビヨンド</td><td>1つの期間で7クラスすべてトップ100に入った回数（記録のある全期間。7月以降をプロ入り後とする）。${fbText}</td><td class="f">${fbs.length ? `プロ入り後 ${W.FBP} × ${nPro} ＋ プロ入り前 ${W.FBA} × ${nPre} = ${fmt(x.fb, 1)}` : "0点"}</td><td class="num">${fmt(x.fb, 1)}</td></tr>`);
    }
    if (r.dom) {
      const d = r.dom, KIND = { program: "番組", cast: "解説", tournament: "大会", event: "イベント" };
      const stream = d.pf ? `${esc(d.pf)}の配信 ${d.sn}本・${fmt(d.sh, 1)}時間、フォロワー ${fmt(d.fo)}人（Shadowverse Vision の集計。6月21日以降）` : "母国の配信先の記録なし";
      const acts = d.acts.length ? d.acts.map(a => `${md(a[0])} ${KIND[a[1]] || esc(a[1])}：${a[3] ? `<a href="${a[3]}" target="_blank" rel="noopener">${esc(a[2])}</a>` : esc(a[2])}`).join("<br>") : "番組・大会・イベントへの出演の記録なし";
      rows.push(`<tr><td class="item">国内活動</td><td>${esc(d.country)}での活動。${stream}<br>${acts}</td><td class="f">配信 ${W.DS} × ${fmt(d.sh, 1)}時間 = ${fmt(d.sh * W.DS, 2)}${d.sh * W.DS > W.DSM ? `（上限${W.DSM}点で${fmt(x.domS, 2)}）` : `（上限${W.DSM}点）`}<br>フォロワー ${W.DF} × ${fmt(d.fo)} ÷ 1,000 = ${fmt(d.fo / 1000 * W.DF, 2)}${d.fo / 1000 * W.DF > W.DFM ? `（上限${W.DFM}点で${fmt(x.domF, 2)}）` : `（上限${W.DFM}点）`}<br>出演 ${W.DA} × ${d.acts.length}件 = ${fmt(x.domA, 2)}</td><td class="num">${fmt(x.dom, 1)}</td></tr>`);
    }
    const TA = META.team_activity;
    // 件数が多い選手は一覧が長くなるので、種類ごとの件数だけ出し、一覧は開いたときだけ見せる（新しい順。2026-12-23〜）
    const actList = idx => {
      const list = idx.map(i => TA.activities[i]).sort((x, y) => (x.date < y.date ? 1 : -1));
      const cnt = {};
      list.forEach(a => { const k = KIND_LABEL[a.kind] || a.kind; cnt[k] = (cnt[k] || 0) + 1; });
      const head = Object.entries(cnt).map(([k, n]) => `${esc(k)} ${n}件`).join("、");
      return `<details><summary style="cursor:pointer">${head}（一覧を開く）</summary>${list.map(a => `${md(a.date)} ${KIND_LABEL[a.kind] || a.kind}：${activityItemsHTML(a)}`).join("<br>")}</details>`;
    };
    if (TA) {
      if (W.TI !== undefined) {
        rows.push(`<tr><td class="item">チーム活動</td><td>${md(TA.from)}以降、同じチームの選手が2人以上出た配信や、チームアカウント・チームのイベントへの参加 ${r.ta}件（うち配信者として開いたもの ${r.tah || 0}件）${r.ta ? `<br>${actList(r.tai)}` : ""}</td><td class="f">${r.ta ? `${W.TI} × log(1 ＋ ${r.ta}) ÷ log(1 ＋ ${K.tamax}（最多件数）) = ${fmt(x.tact, 2)}` : "0点"}</td><td class="num">${fmt(x.tact, 2)}</td></tr>`);
      } else if (W.TP !== undefined) {
        const tn = ((META.team_activity.teams[Object.keys(META.team_activity.teams).find(k => META.team_activity.teams[k].name === r.t)] || {}).n) || 0;
        const pPart = (r.tar || 0) * W.TP, pHost = actPts(r.tah || 0, K.tahmax || 1, W.TH || 0);
        rows.push(`<tr><td class="item">チーム活動</td><td>${md(TA.from)}以降に出たチームの活動 ${r.ta}件。出た選手が2人以上分かっているチームの活動${tn}件のうち、出た割合 ${Math.round((r.tar || 0) * 100)}%。配信者として開いたもの ${r.tah || 0}件${r.ta ? `<br>${actList(r.tai)}` : ""}</td><td class="f">出た割合 ${W.TP} × ${fmt(r.tar || 0, 3)} = ${fmt(pPart, 2)}<br>開いた件数 ${r.tah ? `${W.TH} × log(1 ＋ ${r.tah}) ÷ log(1 ＋ ${K.tahmax}（最多件数））= ${fmt(pHost, 2)}` : "0点"}</td><td class="num">${fmt(x.tact, 2)}</td></tr>`);
      } else {
        rows.push(`<tr><td class="item">チーム活動</td><td>${md(TA.from)}以降、同じチームの選手が2人以上出た配信や、チームアカウント・チームのイベントへの参加 ${r.ta}件${r.ta ? `<br>${actList(r.tai)}` : ""}</td><td class="f">${r.ta ? `${W.T} × log(1 ＋ ${r.ta}) ÷ log(1 ＋ ${K.tamax}（最多件数）) = ${fmt(x.tact, 2)}` : "0点"}</td><td class="num">${fmt(x.tact, 2)}</td></tr>`);
      }
      if ((r.org || []).length) rows.push(`<tr><td class="item">主催</td><td>自分で開いた大会・リーグの主催<br>${r.org.map(a => `${md(a[0])} ${a[2] ? `<a href="${a[2]}" target="_blank" rel="noopener">${esc(a[1])}</a>` : esc(a[1])}`).join("<br>")}</td><td class="f">${W.OR} × ${r.org.length}件 = ${fmt(x.org, 1)}</td><td class="num">${fmt(x.org, 1)}</td></tr>`);
      rows.push(`<tr><td class="item">チーム横断</td><td>${md(TA.from)}以降、他チームのPS選手との配信や、外部大会のコーチ・解説、公式の場への出演 ${r.xa}件${r.xa ? `<br>${actList(r.xai)}` : ""}</td><td class="f">${r.xa ? `${W.X} × log(1 ＋ ${r.xa}) ÷ log(1 ＋ ${K.xamax}（最多件数）) = ${fmt(x.xact, 2)}` : "0点"}</td><td class="num">${fmt(x.xact, 2)}</td></tr>`);
    }
    (r.adj || []).forEach(a => rows.push(`<tr><td class="item">${esc(a[0])}</td><td>${esc(a[2] || "")}${a[3] ? `<br><a href="${esc(a[3])}" target="_blank" rel="noopener">出典</a>` : ""}</td><td class="f">手入力の補正</td><td class="num">${Number(a[1]) > 0 ? "＋" : ""}${fmt(Number(a[1]), 2)}</td></tr>`));
    rows.push(`<tr class="total"><td>合計</td><td colspan="2">PS・配信・note・表彰の合計を小数第1位で丸め、大会加点、WGP予選、世界大会、ランクマッチ補正、全ビヨンド、${r.dom ? "国内活動、" : ""}チーム活動、チーム横断${(r.org || []).length ? "、主催" : ""}${(r.adj || []).length ? "、その他の補正" : ""}を足しています。</td><td class="num">${x.total.toFixed(1)}</td></tr>`);

    const ladderRows = r.ld.length ? r.ld.map(e => `<tr><td>${esc(e[0])}</td><td>${esc(e[1])}</td><td class="num">${e[2]}位</td><td class="num">${e[3]}</td></tr>`).join("") : `<tr><td colspan="4">記録なし</td></tr>`;
    const srcs = [SRC.comp()];
    if (r.slug) srcs.push(["Shadowverse Vision 選手ページ", `https://shadowverse-vision.com/players/${r.slug}`]);
    if (r.est) srcs.push(SRC.watch, SRC.repo);
    else if (r.tw) srcs.push(SRC.twitch, SRC.twConv, SRC.repo);
    else if (r.lconv) srcs.push(SRC.uploads(), SRC.bili(), SRC.repo);
    else if (r.s !== null) srcs.push(SRC.send(), r.up_src === "youtube" ? SRC.uploads() : SRC.uploadsRef, SRC.repo);
    if (r.nacc) srcs.push([`${r.p}選手のnote`, r.nacc]);
    srcs.push(SRC.noteTag);
    if (r.aw.length) srcs.push(SRC.award1, SRC.award2);
    r.tr.forEach(t => srcs.push([t[0] + "の結果", t[3]]));
    if (r.wqs) srcs.push(SRC.wq1, SRC.wq2, SRC.wq3, SRC.wq4);
    if (r.wg) srcs.push(SRC.wg1, SRC.wg2);
    srcs.push(SRC.ladder, SRC.rating);
    const uniq = [...new Map(srcs.map(s => [s[1] + s[0], s])).values()];

    el.innerHTML = `
      <h2 class="contrib-title">貢献度</h2>
      <div class="quick-stats">
        <div class="quick-stat">
          <div class="label">${esc(META.progress)}終了時点の貢献度</div>
          <div class="value">${x.total.toFixed(1)}点</div>
          <div class="contrib-rank">${DATA.length}名中${pos.get(r.p)}位</div>
          <a href="contribution.html" style="font-size:12px;">ランキングを見る</a>
        </div>
      </div>
      ${histHTML}
      <h3 class="contrib-sub">点数の計算</h3>
      <div class="contrib-scroll"><table class="rank-table contrib-calc"><thead><tr><th>項目</th><th>元のデータ</th><th>計算</th><th class="num">点数</th></tr></thead><tbody>${rows.join("")}</tbody></table></div>
      <h3 class="contrib-sub">ランクマッチの記録</h3>
      <div class="contrib-scroll"><table class="rank-table contrib-ladder"><thead><tr><th>期間</th><th>クラス</th><th class="num">最高順位</th><th class="num">レート</th></tr></thead><tbody>${ladderRows}</tbody></table></div>
      <h3 class="contrib-sub">データの出典</h3>
      <ul class="contrib-src">${uniq.map(s => `<li>${link(s)}</li>`).join("")}</ul>
      ${noteNote()}`;
  }

  function noteNote() {
    const scored = DATA.filter(d => d.nt > 0).sort((a, b) => b.nt - a.nt);
    if (!scored.length) return "";
    return `<p class="contrib-note">noteの点数は、記事数とスキ数をもとにした評価値（${scored.map(d => `${esc(d.p)}選手${d.nt}点`).join("、")}）です。</p>`;
  }

  // ランキングの画像（ranking-card.html。配信で映す 16:9 の画像）が、ページと同じ点数と色を使うための入口（2026-12-28〜）
  async function scores() {
    await load();
    const { rows } = ranking();
    return { rows, teams: teamScores(rows), meta: META, COL, LEGEND, ABBR };
  }

  window.Contribution = { renderPage, renderPlayer, scores };
})();
