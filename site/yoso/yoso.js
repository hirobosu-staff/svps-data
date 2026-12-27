// PS予想企画（https://uthomeless-public-tool.github.io/2026ps/）の結果発表の準備（2026-12-22〜）。
// 計算だけを持つ（画面は index.html、画像は yoso-draw.js）。
//
// 応募のデータ（予想企画のサイトから書き出した CSV）はリポジトリに入れない。ページで読み込み、このブラウザ（localStorage）にだけ置く。
// 「公開可否」が「非公開」の人は、企画のQ&Aで「チェックを外した場合は掲載しません」と約束しているので、
// 画像では名前を出さない（「非公開の参加者」と表示する）。
//
// オッズは企画のサイトの data/odds.json を写したもの（odds.json）。複勝・ワイドは幅があり、
// 企画のQ&Aでは「主催者が実際の結果をもとに確定オッズを計算します」としている。計算の仕方は画面で選べる（Y.finalOdds）。

const Y = {
  BUDGET: 20000,
  // 枠番＝企画のサイトのチーム番号。色は企画のサイトの枠の色（JRA と同じ並び）
  TEAMS: [
    { no: 1, tag: "CR", name: "Crazy Raccoon", logo: "cr.png", bg: "#f0f0f0", fg: "#111" },
    { no: 2, tag: "ZETA", name: "ZETA DIVISION", logo: "zeta.png", bg: "#111", fg: "#fff" },
    { no: 3, tag: "DFM", name: "DetonatioN FocusMe", logo: "dfm.png", bg: "#cc2200", fg: "#fff" },
    { no: 4, tag: "VRL", name: "VARREL", logo: "vrl.png", bg: "#1a4fd6", fg: "#fff" },
    { no: 5, tag: "MRG", name: "MURASH GAMING", logo: "mrg.png", bg: "#d4a000", fg: "#111" },
    { no: 6, tag: "RC", name: "REJECT", logo: "rc.png", bg: "#1a7a3a", fg: "#fff" },
    { no: 7, tag: "RDL", name: "RIDDLE ORDER", logo: "rdl.png", bg: "#d06000", fg: "#fff" },
    { no: 8, tag: "LVH", name: "レバンガ北海道", logo: "lvh.png", bg: "#c0357a", fg: "#fff" },
  ],
  KINDS: [
    { key: "win", label: "単勝", n: 1, ordered: true },
    { key: "place", label: "複勝", n: 1, ordered: true },
    { key: "wide", label: "ワイド", n: 2, ordered: false },
    { key: "quinella", label: "2連複", n: 2, ordered: false },
    { key: "exacta", label: "2連単", n: 2, ordered: true },
    { key: "trio", label: "3連複", n: 3, ordered: false },
    { key: "trifecta", label: "3連単", n: 3, ordered: true },
  ],
};
Y.byNo = Object.fromEntries(Y.TEAMS.map(t => [t.no, t]));
Y.byTag = Object.fromEntries(Y.TEAMS.map(t => [t.tag, t]));
Y.kindByLabel = Object.fromEntries(Y.KINDS.map(k => [k.label, k]));
Y.kindByKey = Object.fromEntries(Y.KINDS.map(k => [k.key, k]));

// ---- CSV ----
Y.parseCSV = function (text) {
  text = text.replace(/^\uFEFF/, "");
  const rows = [];
  let row = [], cell = "", q = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (q) {
      if (c === '"') {
        if (text[i + 1] === '"') { cell += '"'; i++; } else q = false;
      } else cell += c;
    } else if (c === '"') q = true;
    else if (c === ",") { row.push(cell); cell = ""; }
    else if (c === "\n" || c === "\r") {
      if (c === "\r" && text[i + 1] === "\n") i++;
      row.push(cell); rows.push(row); row = []; cell = "";
    } else cell += c;
  }
  if (cell !== "" || row.length) { row.push(cell); rows.push(row); }
  const head = rows.shift() || [];
  return rows.filter(r => r.some(x => x !== "")).map(r => Object.fromEntries(head.map((h, i) => [h, r[i] ?? ""])));
};

// ---- 組み合わせ ----
function yPerms(arr, n) {
  if (n === 0) return [[]];
  const out = [];
  arr.forEach((x, i) => yPerms(arr.filter((_, j) => j !== i), n - 1).forEach(p => out.push([x, ...p])));
  return out;
}
function yCombs(arr, n) {
  if (n === 0) return [[]];
  const out = [];
  arr.forEach((x, i) => yCombs(arr.slice(i + 1), n - 1).forEach(c => out.push([x, ...c])));
  return out;
}
const yNums = s => s.split(/[,、]/).map(x => Number(x.trim())).filter(x => x >= 1 && x <= 8);
const yUniq = a => [...new Set(a)];

// 買い目1つ（"[3連単(フォーメーション)]3 - 2,8 - 2,8,1,4/6点/300pt=1800pt" など）を読む。
// 戻り値: { kind, method, body, combos: ["3-2-8", ...], points, unit, mult, stake, total, raw, warn }
// stake は1点あたりの pt（unit × 件数）。combos の並びは、順番のある券種は着順どおり、無い券種は小さい順。
Y.parseBet = function (raw) {
  const m = raw.trim().match(/^\[([^\]（(]+)(?:[（(]([^)）]+)[)）])?\](.*)\/(\d+)点\/(\d+)pt(?:×(\d+)件)?=(\d+)pt$/);
  if (!m) return { raw, warn: "読めない形式", combos: [], stake: 0, total: 0 };
  const kind = Y.kindByLabel[m[1].trim()];
  if (!kind) return { raw, warn: `知らない券種「${m[1]}」`, combos: [], stake: 0, total: 0 };
  const [method, body] = [m[2] || "", m[3].trim()];
  const points = Number(m[4]), unit = Number(m[5]), mult = Number(m[6] || 1), total = Number(m[7]);
  const n = kind.n;
  let list = [], shape;
  const box = body.match(/^BOX\[([^\]]+)\]$/);
  const axis = body.match(/^軸\s*(\d)\s*-\s*相手\[([^\]]+)\]$/);
  if (box) {
    const t = yUniq(yNums(box[1]));
    shape = { type: "box", teams: t };
    list = kind.ordered ? yPerms(t, n) : yCombs(t.sort((a, b) => a - b), n);
  } else if (axis) {
    const a = Number(axis[1]), opp = yUniq(yNums(axis[2])).filter(x => x !== a);
    shape = { type: "axis", axis: a, teams: opp };
    yPerms(opp, n - 1).forEach(p => {
      for (let pos = 0; pos < n; pos++) { const c = [...p]; c.splice(pos, 0, a); list.push(c); }
    });
  } else {
    const cols = body.split(/\s*[-\/－]\s*/).map(yNums).filter(c => c.length);
    shape = cols.length === 1 && n > 1 ? { type: "box", teams: yUniq(cols[0]) } : { type: "formation", cols: cols.slice(0, Math.max(n, 1)) };
    if (cols.length === 1 && n === 1) list = cols[0].map(x => [x]);
    else if (cols.length === 1) list = kind.ordered ? yPerms(yUniq(cols[0]), n) : yCombs(yUniq(cols[0]).sort((a, b) => a - b), n);
    else {
      const use = cols.slice(0, n);
      // 列が券種の頭数より少ない（2列で3連系など）ことは無い想定。あれば読めないとする
      if (use.length < n) return { raw, kind: kind.key, warn: "列が足りない", combos: [], stake: 0, total };
      const prod = use.reduce((acc, col) => acc.flatMap(p => col.map(x => [...p, x])), [[]]);
      list = prod.filter(c => new Set(c).size === c.length);
    }
  }
  let keys = list.map(c => (kind.ordered ? c : [...c].sort((a, b) => a - b)).join("-"));
  keys = yUniq(keys);
  const stake = unit * mult;
  const warn = [];
  if (keys.length !== points) warn.push(`点数が合わない（記載${points}点、読み取り${keys.length}点）`);
  if (stake * keys.length !== total) warn.push(`金額が合わない（記載${total}pt、計算${stake * keys.length}pt）`);
  // 1点だけの買い目は、買い方によらず組番そのものとして見せる
  if (keys.length === 1) shape = { type: "single", key: keys[0] };
  return { raw, kind: kind.key, method, body, shape, combos: keys, points, unit, mult, stake, total, warn: warn.join("、") };
};

const yNormX = s => String(s || "").trim().replace(/^[@＠]+/, "").toLowerCase();

// CSV の行 → 応募。同じXアカウントは最後の送信だけ有効（企画のQ&A）。
Y.loadSubmissions = function (rows) {
  const subs = rows.map((r, i) => {
    // 「2026/7/10 23:59:50」（日本時間、月日がゼロ埋めでない）。ISO 形式に直さずに Date に渡すと読めないことがあるので、数字を取り出して組み立てる
    const tm = String(r["提出日時"] || "").match(/(\d{4})\D(\d{1,2})\D(\d{1,2})\D+(\d{1,2}):(\d{2})(?::(\d{2}))?/);
    const time = tm ? new Date(Date.UTC(+tm[1], +tm[2] - 1, +tm[3], +tm[4] - 9, +tm[5], +(tm[6] || 0))) : new Date(NaN);
    const bets = String(r["買い目明細"] || "").split(/\s*;\s*/).filter(Boolean).map(Y.parseBet);
    const spent = bets.reduce((a, b) => a + b.stake * b.combos.length, 0);
    const warns = bets.filter(b => b.warn).map(b => `${b.raw}: ${b.warn}`);
    const declared = Number(r["申告pt合計"] || 0);
    if (declared !== spent) warns.push(`申告の合計（${declared}pt）と買い目の合計（${spent}pt）が違う`);
    if (spent > Y.BUDGET) warns.push(`上限（${Y.BUDGET}pt）を超えている`);
    return {
      idx: i, time, timeStr: r["提出日時"], name: r["表示名"] || "(名前なし)", x: r["Xアカウント"], xKey: yNormX(r["Xアカウント"]),
      xUrl: r["Xリンク"], marks: r["印"], share: r["購入チーム割合"], comment: r["コメント"], feedback: r["フィードバック"],
      publish: String(r["公開可否"]).trim() === "公開OK", bets, spent, declared, warns, dupOf: null,
    };
  });
  // 重複: 新しい方を残す
  const latest = {};
  subs.forEach(s => { if (!latest[s.xKey] || latest[s.xKey].time < s.time) latest[s.xKey] = s; });
  subs.forEach(s => { if (latest[s.xKey] !== s) s.dupOf = latest[s.xKey].idx; });
  return subs;
};
Y.valid = subs => subs.filter(s => s.dupOf === null);

// ---- オッズ ----
Y.range = v => { const p = String(v).split(/\s*-\s*/).map(Number); return p.length === 2 ? p : [p[0], p[0]]; };

// 複勝・ワイドの確定オッズ。method:
//   "partner" … 幅の中で、一緒に3着以内に入ったチームの人気で決める（人気のチームと一緒なら下限寄り、不人気なら上限寄り）。
//               本物の競馬で、一緒に来た馬の人気によって複勝・ワイドの配当が上下するのに近づけた（既定）。
//   "support" … オッズを作ったときの支持率から、同じ式で計算する（既定。式は Y.supportCalc の上に書いた）。
//   "low" / "mid" / "high" … 幅の下限・まん中・上限
// overrides: { "place:3": 1.8, "wide:3-8": 2.5 } のように主催者が手で決めた値があればそれを使う。
Y.finalOdds = function (odds, kind, key, top3, method, overrides) {
  const ov = overrides && overrides[`${kind}:${key}`];
  if (ov !== undefined && ov !== "" && !isNaN(Number(ov))) return Number(ov);
  const v = odds[kind] && odds[kind][key];
  if (v === undefined) return 0;
  if (kind !== "place" && kind !== "wide") return Number(v);
  const [lo, hi] = Y.range(v);
  if (method === "support" && odds.support) {
    const c = Y.supportCalc(odds, kind, key, top3);
    if (c) return Math.min(hi, Math.max(lo, c.odds));
  }
  let f = 0.5;
  if (method === "low") f = 0;
  else if (method === "high") f = 1;
  else if (method === "partner") {
    const mine = key.split("-").map(Number);
    const others = top3.filter(t => !mine.includes(t));
    // 自分以外の7チーム（ワイドは6チーム）を単勝の人気順に並べ、一番人気を0、一番不人気を1とする
    const pool = Y.TEAMS.map(t => t.no).filter(t => !mine.includes(t))
      .sort((a, b) => Number(odds.win[a]) - Number(odds.win[b]));
    const pos = others.map(t => pool.indexOf(t) / (pool.length - 1));
    f = pos.length ? pos.reduce((a, b) => a + b, 0) / pos.length : 0.5;
  }
  return Math.round((lo + (hi - lo) * f) * 10) / 10;
};

// 支持率からの計算の中身（画面に式を出すのにも使う）
// 企画のオッズは、各チームの支持率（odds.json の support.rates、%で小数1位、合計で割って使う）から作られている。
//   1〜3着の確率はハービルの式（1着 p_a、2着 p_b/(1-p_a)、3着 p_c/(1-p_a-p_b)）
//   単勝・2連単・2連複・3連複・3連単 = (1 - 控除率) ÷ 確率、0.1倍未満切り捨て
//   複勝 = 1 + ((1 - 控除率) - 的中3チームの支持率の合計) ÷ (3 × 自分の支持率)
//   ワイド = 1 + ((1 - 控除率) - 的中3組の2連複の確率の合計) ÷ (3 × 自分の組の2連複の確率)
// この式で、公開されたオッズ556個（複勝・ワイドは幅の上限と下限）がすべて一致する（scripts/fit_yoso_support.py）。
Y.supportShares = function (odds) {
  const sp = odds.support;
  if (!sp || !sp.rates) return null;
  if (sp._p) return sp._p;
  const tot = Object.values(sp.rates).reduce((a, b) => a + b, 0);
  const p = Object.fromEntries(Object.entries(sp.rates).map(([k, v]) => [k, v / tot]));
  const q = {};
  for (const a in p) for (const b in p) if (a < b) q[`${a}-${b}`] = p[a] * p[b] / (1 - p[a]) + p[b] * p[a] / (1 - p[b]);
  sp._p = { place: p, wide: q };
  return sp._p;
};
Y.supportCalc = function (odds, kind, key, top3) {
  const sh = Y.supportShares(odds);
  if (!sh || !sh[kind] || !top3 || top3.length < 3) return null;
  const s3 = (...x) => [...x].sort((p, q) => p - q).join("-");
  const [a, b, c] = top3;
  const hitKeys = kind === "place" ? [a, b, c].map(String) : [s3(a, b), s3(a, c), s3(b, c)];
  if (!hitKeys.includes(key)) return null;
  const share = sh[kind], t = odds.support.takeout[kind];
  const S = hitKeys.reduce((x, k) => x + share[k], 0), s = share[key];
  const exact = 1 + ((1 - t) - S) / (3 * s);
  return { s, S, t, hitKeys, exact, odds: Math.floor(exact * 10) / 10 };
};

// 人気順（オッズの低い順。幅のある券種は下限で比べる）
Y.popularity = function (odds, kind) {
  const ks = Object.keys(odds[kind]).sort((a, b) => Y.range(odds[kind][a])[0] - Y.range(odds[kind][b])[0]);
  return Object.fromEntries(ks.map((k, i) => [k, i + 1]));
};

// ---- 的中 ----
// 着順 order は [1着, 2着, 3着, ...] のチーム番号
Y.winningKeys = function (order) {
  const [a, b, c] = order;
  const s = (...x) => [...x].sort((p, q) => p - q).join("-");
  return {
    win: [String(a)], place: [a, b, c].map(String),
    wide: [s(a, b), s(a, c), s(b, c)], quinella: [s(a, b)], exacta: [`${a}-${b}`],
    trio: [s(a, b, c)], trifecta: [`${a}-${b}-${c}`],
  };
};

// 応募ごとの払い戻し。opts: { odds, order, method, overrides, bonus, bonusBefore(Date) }
Y.settle = function (subs, opts) {
  const win = Y.winningKeys(opts.order);
  const top3 = opts.order.slice(0, 3);
  const res = subs.map(s => {
    const hits = [];
    s.bets.forEach(b => {
      if (!b.kind) return;
      b.combos.forEach(k => {
        if (win[b.kind].includes(k)) {
          const o = Y.finalOdds(opts.odds, b.kind, k, top3, opts.method, opts.overrides);
          hits.push({ kind: b.kind, key: k, stake: b.stake, odds: o, pay: Math.round(b.stake * o) });
        }
      });
    });
    const payout = hits.reduce((a, h) => a + h.pay, 0);
    const bonus = opts.bonus && opts.bonusBefore && s.time < opts.bonusBefore ? opts.bonus : 0;
    return { sub: s, hits, payout, bonus, score: payout + bonus, roi: s.spent ? payout / s.spent : 0,
      best: hits.reduce((m, h) => (!m || h.pay > m.pay ? h : m), null) };
  });
  res.sort((a, b) => b.score - a.score || b.roi - a.roi || a.sub.time - b.sub.time);
  // 同点は同じ順位
  let rank = 0, prev = null;
  res.forEach((r, i) => { if (prev === null || r.score !== prev) { rank = i + 1; prev = r.score; } r.rank = rank; });
  return res;
};

// 券種ごとの払戻金の表（JRA の払戻金のように 100pt あたり）と、的中した人数・pt
Y.payoutTable = function (subs, opts) {
  const win = Y.winningKeys(opts.order);
  const top3 = opts.order.slice(0, 3);
  return Y.KINDS.map(k => {
    const pop = Y.popularity(opts.odds, k.key);
    return {
      kind: k, rows: win[k.key].map(key => {
        const o = Y.finalOdds(opts.odds, k.key, key, top3, opts.method, opts.overrides);
        let people = 0, pts = 0;
        subs.forEach(s => {
          let hit = false;
          s.bets.forEach(b => { if (b.kind === k.key && b.combos.includes(key)) { hit = true; pts += b.stake; } });
          if (hit) people++;
        });
        return { key, odds: o, per100: Math.round(o * 100), pop: pop[key], people, pts };
      }),
    };
  });
};

// ---- 順位（schedule.csv から、ある節までの成績で並べる） ----
// 並びは公式と同じ ROUND の勝ち数 → W/L DIFF → BATTLE POINT。3つとも同じなら同じ順位（tie: true）
Y.standings = function (schedule, uptoSection) {
  const t = Object.fromEntries(Y.TEAMS.map(x => [x.tag, { team: x, w: 0, l: 0, diff: 0, bp: 0, played: 0 }]));
  schedule.forEach(r => {
    if (Number(r.section) > uptoSection || r.score1 === "" || r.score2 === "") return;
    const a = t[r.team1], b = t[r.team2], s1 = Number(r.score1), s2 = Number(r.score2);
    if (!a || !b) return;
    a.played++; b.played++;
    a.bp += s1; b.bp += s2; a.diff += s1 - s2; b.diff += s2 - s1;
    if (s1 > s2) { a.w++; b.l++; } else { b.w++; a.l++; }
  });
  const list = Object.values(t).sort((a, b) => b.w - a.w || b.diff - a.diff || b.bp - a.bp);
  let rank = 0, prevKey = null;
  list.forEach((x, i) => {
    const key = `${x.w}|${x.diff}|${x.bp}`;
    if (key !== prevKey) { rank = i + 1; prevKey = key; }
    x.rank = rank;
  });
  list.forEach(x => { x.tie = list.filter(y => y.rank === x.rank).length > 1; });
  return list;
};
// 試合が全部終わっている節の一番大きい番号
Y.doneSection = function (schedule) {
  const secs = [...new Set(schedule.map(r => Number(r.section)))].sort((a, b) => a - b);
  let done = 0;
  for (const s of secs) {
    if (schedule.filter(r => Number(r.section) === s).every(r => r.score1 !== "" && r.score2 !== "")) done = s;
    else break;
  }
  return done;
};

// 一人分の買い目ごとの的中（個人ページ用）。opts は Y.settle と同じ
Y.sheet = function (sub, opts) {
  const win = Y.winningKeys(opts.order), top3 = opts.order.slice(0, 3);
  return sub.bets.map(b => {
    const combos = (b.combos || []).map(k => {
      const hit = !!b.kind && win[b.kind].includes(k);
      const odds = b.kind ? (hit ? Y.finalOdds(opts.odds, b.kind, k, top3, opts.method, opts.overrides) : opts.odds[b.kind][k]) : "";
      return { key: k, hit, odds, pay: hit ? Math.round(b.stake * odds) : 0 };
    });
    return { bet: b, combos, hits: combos.filter(c => c.hit), pay: combos.reduce((a, c) => a + c.pay, 0), spent: b.stake * combos.length };
  });
};

// 印（"◎LVH ○CR ▲ZETA" など）を [{ mark: "◎", no: 8 }, ...] に
Y.parseMarks = s => [...String(s || "").matchAll(/([◎○〇▲△⟁☆✕×注穴])\s*([A-Za-z]+)/g)]
  .map(m => ({ mark: m[1], no: (Y.byTag[m[2].toUpperCase()] || {}).no })).filter(x => x.no);

// ---- 運営の収支（実質還元率・破産率） ----
// 還元率＝払い戻しの合計÷賭けられたptの合計。100%を超えると運営の持ち出し（破産）。
// 全336通りの1〜3着で計算し、単勝オッズから出した各チームの勝つ確率（1/オッズを合計1にそろえる）を
// Harville の式（2着は残りのチームの中で、3着はさらに残りの中で同じ比率）でつないで、着順ごとの確率とする。
Y.house = function (subs, opts) {
  const stakes = Object.fromEntries(Y.KINDS.map(k => [k.key, {}]));
  const people = Object.fromEntries(Y.KINDS.map(k => [k.key, {}]));
  let total = 0;
  subs.forEach(s => s.bets.forEach(b => {
    if (!b.kind) return;
    b.combos.forEach(k => {
      stakes[b.kind][k] = (stakes[b.kind][k] || 0) + b.stake;
      (people[b.kind][k] = people[b.kind][k] || new Set()).add(s.xKey);
      total += b.stake;
    });
  }));
  const bonus = subs.reduce((a, s) => a + (opts.bonus && opts.bonusBefore && s.time < opts.bonusBefore ? opts.bonus : 0), 0);
  const kindBet = Object.fromEntries(Y.KINDS.map(k => [k.key, Object.values(stakes[k.key]).reduce((a, b) => a + b, 0)]));
  const payFor = order => {
    const win = Y.winningKeys(order), top3 = order.slice(0, 3), byKind = {};
    let pay = 0;
    Y.KINDS.forEach(k => {
      byKind[k.key] = win[k.key].reduce((a, key) => a + Math.round((stakes[k.key][key] || 0) * Y.finalOdds(opts.odds, k.key, key, top3, opts.method, opts.overrides)), 0);
      pay += byKind[k.key];
    });
    return { pay, byKind };
  };
  // 確率
  const inv = Y.TEAMS.map(t => 1 / Number(opts.odds.win[t.no]));
  const sumInv = inv.reduce((a, b) => a + b, 0);
  const p = Object.fromEntries(Y.TEAMS.map((t, i) => [t.no, inv[i] / sumInv]));
  const nos = Y.TEAMS.map(t => t.no), all = [];
  nos.forEach(a => nos.forEach(b => nos.forEach(c => {
    if (a === b || b === c || a === c) return;
    const prob = p[a] * (p[b] / (1 - p[a])) * (p[c] / (1 - p[a] - p[b]));
    const rest = nos.filter(x => x !== a && x !== b && x !== c);
    const r = payFor([a, b, c, ...rest]);
    all.push({ order: [a, b, c], prob, pay: r.pay, ratio: total ? r.pay / total : 0 });
  })));
  const expPay = all.reduce((a, x) => a + x.prob * x.pay, 0);
  const bust = all.filter(x => x.pay + bonus > total);
  // オッズの設定上の還元率（全組番の 1/オッズ の合計の逆数。複勝・ワイドは当たりが3つなので3倍。幅はまん中で）
  const designed = Object.fromEntries(Y.KINDS.map(k => {
    const s = Object.values(opts.odds[k.key]).reduce((a, v) => { const [lo, hi] = Y.range(v); return a + 1 / ((lo + hi) / 2); }, 0);
    return [k.key, (k.key === "place" || k.key === "wide" ? 3 : 1) / s];
  }));
  // 当たったら大きく払う買い目（賭けpt×オッズ。幅は上限で）
  const liab = [];
  Y.KINDS.forEach(k => Object.entries(stakes[k.key]).forEach(([key, st]) => {
    const odds = Y.range(opts.odds[k.key][key])[1];
    liab.push({ kind: k.key, key, stake: st, odds, pay: Math.round(st * odds), people: people[k.key][key].size });
  }));
  liab.sort((a, b) => b.pay - a.pay);
  return { total, bonus, kindBet, current: payFor(opts.order), all: all.sort((a, b) => b.pay - a.pay), expPay, bust,
    bustProb: bust.reduce((a, x) => a + x.prob, 0), designed, liab, winProb: p };
};

// ---- 残り試合のシミュレーション ----
// 終わっていない試合（schedule.csv で点数が空）を、fixed で決めたもの以外は乱数で決めて最終順位を出し、それを n 回くり返す。
// 1試合は BATTLE1〜4 を行い、2-2 なら BATTLE5（スコアは 4-0／3-1／3-2 のどれか。実際の試合と同じ）。
// バトル1つの勝ち負けは、ここまでの各チームのバトル勝率 r から log5 の式 p = rA(1-rB) / (rA(1-rB) + rB(1-rA)) で決める。
// 並びは公式と同じ ROUND の勝ち数 → W/L DIFF → BATTLE POINT。それでも同じなら乱数で決める。
// fixed: { 試合のキー: "3-1" }（team1 から見たスコア）
Y.matchKey = r => `${r.section}|${r.half}|${r.round_no}|${r.team1}|${r.team2}`;
Y.remaining = schedule => schedule.filter(r => r.score1 === "" || r.score2 === "");
Y.simulate = function (schedule, subs, opts, fixed, n = 4000) {
  const tags = Y.TEAMS.map(t => t.tag);
  const base = Object.fromEntries(tags.map(t => [t, { w: 0, l: 0, diff: 0, bp: 0, lost: 0 }]));
  schedule.forEach(r => {
    if (r.score1 === "" || r.score2 === "") return;
    const a = base[r.team1], b = base[r.team2], s1 = +r.score1, s2 = +r.score2;
    if (!a || !b) return;
    a.bp += s1; b.bp += s2; a.lost += s2; b.lost += s1; a.diff += s1 - s2; b.diff += s2 - s1;
    if (s1 > s2) { a.w++; b.l++; } else { b.w++; a.l++; }
  });
  const rate = Object.fromEntries(tags.map(t => [t, (base[t].bp + 1) / (base[t].bp + base[t].lost + 2)]));
  const rem = Y.remaining(schedule);
  const memo = {};
  const settleFor = order => {
    const k = order.slice(0, 3).join("-");
    if (!memo[k]) {
      const res = Y.settle(subs, { ...opts, order });
      memo[k] = { res: Object.fromEntries(res.map(r => [r.sub.xKey, r])), top: res.filter(r => r.rank === 1).map(r => r.sub.xKey) };
    }
    return memo[k];
  };
  const people = Object.fromEntries(subs.map(s => [s.xKey, { win: 0, top3: 0, sum: 0, max: 0 }]));
  const teamPos = Object.fromEntries(tags.map(t => [t, Array(8).fill(0)]));
  const orders = {};
  const runs = rem.every(r => fixed[Y.matchKey(r)]) ? 1 : n;
  let lastStand = null;
  for (let it = 0; it < runs; it++) {
    const t = Object.fromEntries(tags.map(x => [x, { ...base[x] }]));
    rem.forEach(r => {
      let s1, s2;
      const f = fixed[Y.matchKey(r)];
      if (f) [s1, s2] = f.split("-").map(Number);
      else {
        const ra = rate[r.team1], rb = rate[r.team2], p = ra * (1 - rb) / (ra * (1 - rb) + rb * (1 - ra));
        let a = 0;
        for (let i = 0; i < 4; i++) if (Math.random() < p) a++;
        if (a === 2) { if (Math.random() < p) { s1 = 3; s2 = 2; } else { s1 = 2; s2 = 3; } }
        else { s1 = a; s2 = 4 - a; }
      }
      const A = t[r.team1], B = t[r.team2];
      if (!A || !B) return;
      A.bp += s1; B.bp += s2; A.diff += s1 - s2; B.diff += s2 - s1;
      if (s1 > s2) { A.w++; B.l++; } else { B.w++; A.l++; }
    });
    const list = tags.map(x => ({ tag: x, ...t[x], rnd: Math.random() }))
      .sort((a, b) => b.w - a.w || b.diff - a.diff || b.bp - a.bp || a.rnd - b.rnd);
    list.forEach((x, i) => teamPos[x.tag][i]++);
    const order = list.map(x => Y.byTag[x.tag].no);
    const k = order.slice(0, 3).join("-");
    orders[k] = (orders[k] || 0) + 1;
    const st = settleFor(order);
    subs.forEach(s => {
      const r = st.res[s.xKey], p = people[s.xKey];
      p.sum += r.score; if (r.score > p.max) p.max = r.score;
      if (r.rank <= 3) p.top3++;
    });
    if (st.top.length) st.top.forEach(x => { people[x].win += 1 / st.top.length; });
    if (runs === 1) lastStand = list;
  }
  const out = subs.map(s => ({ sub: s, win: people[s.xKey].win / runs, top3: people[s.xKey].top3 / runs, avg: people[s.xKey].sum / runs, max: people[s.xKey].max }))
    .sort((a, b) => b.win - a.win || b.top3 - a.top3 || b.avg - a.avg);
  const teams = tags.map(x => ({ team: Y.byTag[x], pos: teamPos[x].map(c => c / runs) }))
    .sort((a, b) => b.pos[0] - a.pos[0] || (b.pos[0] + b.pos[1] + b.pos[2]) - (a.pos[0] + a.pos[1] + a.pos[2]));
  const topOrders = Object.entries(orders).sort((a, b) => b[1] - a[1]).slice(0, 10).map(([k, c]) => ({ key: k, p: c / runs }));
  return { runs, people: out, teams, topOrders, remaining: rem.length, fixedAll: runs === 1, lastStand, rate };
};

// ---- 予想の傾向 ----
Y.trends = function (subs) {
  const teams = Y.TEAMS.map(t => ({ team: t, honmei: 0, marked: 0, winPt: 0, inBets: 0, firstPt: 0 }));
  const by = Object.fromEntries(teams.map(x => [x.team.no, x]));
  subs.forEach(s => {
    const ms = Y.parseMarks(s.marks);
    ms.forEach((m, i) => { by[m.no].marked++; if (m.mark === "◎") by[m.no].honmei++; });
    const inSet = new Set();
    s.bets.forEach(b => b.kind && b.combos.forEach(k => {
      const nos = k.split("-").map(Number);
      nos.forEach(no => inSet.add(no));
      if (b.kind === "win") by[nos[0]].winPt += b.stake;
      if (b.kind === "win" || b.kind === "exacta" || b.kind === "trifecta") by[nos[0]].firstPt += b.stake;
    }));
    inSet.forEach(no => by[no].inBets++);
  });
  const kinds = Y.KINDS.map(k => {
    const ppl = new Set(); let pt = 0, n = 0; const combos = {};
    subs.forEach(s => s.bets.filter(b => b.kind === k.key).forEach(b => {
      ppl.add(s.xKey); pt += b.stake * b.combos.length; n += b.combos.length;
      b.combos.forEach(c => { combos[c] = (combos[c] || 0) + b.stake; });
    }));
    return { kind: k, people: ppl.size, pt, n, top: Object.entries(combos).sort((a, b) => b[1] - a[1]).slice(0, 5).map(([key, pt]) => ({ key, pt })) };
  });
  const marked = subs.filter(s => Y.parseMarks(s.marks).length).length;
  const full = subs.filter(s => s.spent >= Y.BUDGET).length;
  const avgPoints = subs.reduce((a, s) => a + s.bets.reduce((c, b) => c + b.combos.length, 0), 0) / Math.max(1, subs.length);
  return { teams, kinds, marked, full, avgPoints, n: subs.length };
};

// ---- 第1節の開始前と開始後の売り上げ（2026-12-28 利用者「第一節が始まる前と後で、チームの売り上げがどう変わったかを示すページを追加して」
// 「当日13時までのものとそれ以外を比べて」）。第1節は 2026-07-11 13:00（日本時間）開始。公式の開演時刻と配信の概要欄の時刻で確かめた。
// 提出日時が開始時刻より前なら開始前、それ以外を開始後にする。単勝・複勝はそのチームのpt、全券種は買い目のptを組番のチームで等分して足す
Y.FIRST_START = new Date("2026-07-11T13:00:00+09:00");
Y.beforeAfter = function (subs, start) {
  start = start || Y.FIRST_START;
  const zero = () => Object.fromEntries(Y.TEAMS.map(t => [t.no, 0]));
  const mk = list => {
    const win = zero(), place = zero(), all = zero(), kinds = Object.fromEntries(Y.KINDS.map(k => [k.key, 0]));
    list.forEach(s => s.bets.forEach(b => b.kind && b.combos.forEach(k => {
      const nos = k.split("-").map(Number);
      kinds[b.kind] += b.stake;
      if (b.kind === "win") win[nos[0]] += b.stake;
      if (b.kind === "place") place[nos[0]] += b.stake;
      nos.forEach(no => { all[no] += b.stake / nos.length; });
    })));
    return { n: list.length, pt: list.reduce((a, s) => a + s.spent, 0), win, place, all, kinds };
  };
  const ok = subs.filter(s => !isNaN(s.time));
  return { start, before: mk(ok.filter(s => s.time < start)), after: mk(ok.filter(s => s.time >= start)), unknown: subs.length - ok.length };
};

Y.comboLabel = key => key.split("-").join(" - ");
Y.fmt = n => Number(n).toLocaleString("ja-JP");
