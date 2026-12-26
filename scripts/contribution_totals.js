// 貢献度の合計点を、サイトと同じ式（site/contribution.js の parts()）で計算して JSON で出す（2026-12-23〜）。
// scripts/record_contribution.py が呼ぶ。式を2か所に書かないよう、contribution.js の該当部分をそのまま読み込んで使う。
// 使い方: node contribution_totals.js <contribution.json のパス>
const fs = require("fs");
const path = require("path");
const C = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const src = fs.readFileSync(path.join(__dirname, "..", "site", "contribution.js"), "utf8");
const i = src.indexOf("const VS ="), j = src.indexOf("let cache = null;");
if (i < 0 || j < 0 || j < i) {
  console.error("contribution.js の形が変わったため、parts() を読み込めない");
  process.exit(1);
}
const parts = new Function("W", "K", src.slice(i, j) + ";return parts;")(C.W, C.K);
const rows = C.players.map(r => ({ p: r.p, t: r.t, ...parts(r) }));
rows.sort((a, b) => b.total - a.total || C.players.findIndex(x => x.p === a.p) - C.players.findIndex(x => x.p === b.p));
const r2 = v => Math.round(v * 100) / 100;
console.log(JSON.stringify(rows.map((x, k) => ({
  player: x.p, team: x.t, total: x.total, rank: 1 + rows.filter(y => y.total > x.total).length,
  // lad の列には全ビヨンド（2026-12-24〜）も含める
  comp: r2(x.comp), send: r2(x.send + x.conv), lad: r2(x.lad + (x.fb || 0)), team_act: r2(x.tact + (x.org || 0)), cross: r2(x.xact),  // team_act には主催（2026-12-25〜）も含める。cross が注釈の中に入って消えていたのを 2026-12-27 に直した
  bonus: r2(x.bonus + x.wq + x.wg), other: r2(x.note + x.award + x.adj + (x.dom || 0)),  // other には国内活動（2026-12-24〜）も含める
}))));
