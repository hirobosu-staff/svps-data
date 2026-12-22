// チームの戦績の集計（team.html と team-card.html の共通処理）。
//
// データの出どころ:
//   - 節ごとの行（日付・対戦相手・スコア）: schedule.csv（公式。全14節分あるので未実施の節も出せる）
//   - バトル内訳: battle_details.csv（svlabo由来。チームバトル・使用/持ち込みクラス・配信URLあり）
//     battle_details.csv にまだ無いROUND（svlaboの記事が出る前など）は match_results.csv（公式）で代替する。
//     こちらは個人戦3枠だけでチームバトル・クラス候補・配信URLは持っていない。
//
// チームバトルの担当（2026-12-22〜）:
//   チームバトル（BATTLE4・5）は、個人戦で使わなかったクラスから選ぶ。各クラスは個人戦の選手のだれか1人が
//   持ち込んだもの（class_pool）なので、チームバトルで使ったクラスを持ち込んだ選手を「担当」とする。
//   Shadowverse Vision の「チーム戦(バトル4・5)をピックしたデッキの担当選手」と同じ考え方。
//   2026-12-22 時点の全122件（第1〜11節、両チーム分）で担当が1人に決まることを確かめた。

// 指定チーム視点で、1ROUND分のバトル一覧を返す。
// 戻り値: { source: "svlabo" | "official" | "none",
//           battles: [{ no, me, mePool, meUsed, opp, oppPool, oppUsed, fise, win, video, isTeam, owner, oppOwner }] }
// owner / oppOwner はチームバトルの担当選手（個人戦の行と、決まらないときは ""）。
function tsRoundBattles(ctx, team, r) {
  // 節と対戦カード（2チームの組み合わせ）で突き合わせる。1節で同じ組み合わせは1回だけ。
  // 1日開催の節（3節・6節・10節など）は schedule.csv が half 空・ROUND 1〜4、battle_details.csv が
  // 前半戦/後半戦・ROUND 1〜2 と付け方が違うため、half と round_no は見ない（2026-11-17 修正）。
  const pair = [r.team1, r.team2].sort().join("|");
  const fromDetails = ctx.battleDetails.filter(b =>
    b.section === r.section && [b.team1, b.team2].sort().join("|") === pair
    && (b.team1 === team || b.team2 === team));
  if (fromDetails.length) {
    const battles = fromDetails.map(b => {
      const mine = b.team1 === team;
      const t1win = b.winlose === "WIN";
      return {
        no: Number(b.battle_no),
        me: mine ? b.player1 : b.player2,
        mePool: mine ? b.class1_pool : b.class2_pool,
        meUsed: mine ? b.class1_used : b.class2_used,
        opp: mine ? b.player2 : b.player1,
        oppPool: mine ? b.class2_pool : b.class1_pool,
        oppUsed: mine ? b.class2_used : b.class1_used,
        // fiseはteam1側から見た先攻/後攻なので、team2視点では反転する
        fise: mine ? b.fise : (b.fise === "先攻" ? "後攻" : b.fise === "後攻" ? "先攻" : b.fise),
        win: mine ? t1win : !t1win,
        video: b.video_url || "",
        isTeam: b.player1 === "チームバトル",
        owner: "", oppOwner: "",
      };
    }).sort((a, b) => a.no - b.no);
    const singles = battles.filter(b => !b.isTeam);
    const ownerOf = (cls, poolKey, nameKey) => {
      const hit = singles.filter(s => (s[poolKey] || "").split("|").includes(cls));
      return hit.length === 1 ? hit[0][nameKey] : "";
    };
    battles.filter(b => b.isTeam).forEach(b => {
      b.owner = ownerOf(b.meUsed, "mePool", "me");
      b.oppOwner = ownerOf(b.oppUsed, "oppPool", "opp");
    });
    return { source: "svlabo", battles };
  }

  // match_results.csvのhalfは「前半」「後半」表記（schedule側は「前半戦」「後半戦」）
  const half = r.half.replace(/戦$/, "");
  const fromMatches = ctx.matches.filter(m =>
    m.section === r.section && m.half === half && m.round_no === r.round_no && m.team_tag === team);
  if (fromMatches.length) {
    const battles = fromMatches.map(m => ({
      no: Number(m.battle_no),
      me: m.player_name, mePool: "", meUsed: m.class,
      opp: m.opponent_name, oppPool: "", oppUsed: m.opponent_class,
      fise: "", win: m.result === "WIN", video: "", isTeam: false, owner: "", oppOwner: "",
    })).sort((a, b) => a.no - b.no);
    return { source: "official", battles };
  }
  return { source: "none", battles: [] };
}

// そのチームの全14節分の行（schedule.csv）を節順に返す
function tsTeamRounds(schedule, team) {
  return schedule
    .filter(r => r.team1 === team || r.team2 === team)
    .map(r => {
      const mine = r.team1 === team;
      const played = r.score1 !== "" && r.score2 !== "";
      const myScore = mine ? Number(r.score1) : Number(r.score2);
      const oppScore = mine ? Number(r.score2) : Number(r.score1);
      return {
        row: r,
        section: Number(r.section),
        opponent: mine ? r.team2 : r.team1,
        played,
        myScore, oppScore,
        win: played && myScore > oppScore,
      };
    })
    .sort((a, b) => a.section - b.section || (a.row.date < b.row.date ? -1 : 1));
}

// 選手別・クラス別などの集計。どれも上の内訳と同じ tsRoundBattles() の結果から数える。
//   byPlayer   … 個人戦（BATTLE1〜3）の選手別
//   byOwner    … チームバトルの担当選手別
//   byClass    … 使用クラス別（個人戦とチームバトルの両方）
//   byFise     … 先攻/後攻別（個人戦とチームバトルの両方）
//   teamBattle … チームバトル全体
//   teamBattles… チームバトル1戦ごと（節・相手・BATTLE番号・クラス・担当・先後・勝敗）
//   used / pool… 選手ごとの個人戦の使用クラスの回数 / 持ち込んだクラスの回数
function tsAggregate(ctx, team, rounds) {
  const rec = () => ({ w: 0, l: 0 });
  const byPlayer = {}, byOwner = {}, byClass = {}, byFise = { 先攻: rec(), 後攻: rec() };
  const teamBattle = rec(), teamBattles = [], used = {}, pool = {};
  let missingTeamBattle = 0;
  rounds.filter(x => x.played).forEach(item => {
    const { source, battles } = tsRoundBattles(ctx, team, item.row);
    if (source !== "svlabo") missingTeamBattle++;
    battles.forEach(b => {
      const k = b.win ? "w" : "l";
      if (b.isTeam) {
        teamBattle[k]++;
        teamBattles.push({ section: item.section, opponent: item.opponent, no: b.no, cls: b.meUsed,
          owner: b.owner, oppCls: b.oppUsed, oppOwner: b.oppOwner, fise: b.fise, win: b.win });
        if (b.owner) (byOwner[b.owner] = byOwner[b.owner] || rec())[k]++;
      } else {
        (byPlayer[b.me] = byPlayer[b.me] || rec())[k]++;
        if (b.meUsed) {
          used[b.me] = used[b.me] || {};
          used[b.me][b.meUsed] = (used[b.me][b.meUsed] || 0) + 1;
        }
        (b.mePool || "").split("|").filter(Boolean).forEach(c => {
          pool[b.me] = pool[b.me] || {};
          pool[b.me][c] = (pool[b.me][c] || 0) + 1;
        });
      }
      if (b.meUsed) (byClass[b.meUsed] = byClass[b.meUsed] || rec())[k]++;
      if (byFise[b.fise]) byFise[b.fise][k]++;
    });
  });
  return { byPlayer, byOwner, byClass, byFise, teamBattle, teamBattles, used, pool, missingTeamBattle };
}
