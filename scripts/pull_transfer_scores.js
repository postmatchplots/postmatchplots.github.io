// Scores centre-backs, strikers and left-backs in the top five leagues for the transfer posts
// (who-/which-striker-/which-left-back-should-united-sign.html, January 2027).
// Run in a browser tab on fotmob.com. Returns JSON strings: keep them OUTSIDE this repo, raw data never goes on the site.
//
// It fetches about 750 pages, so it runs in stages. Paste the whole file once, then:
//   await PTS.boards()                  who played, per league (stops if any game is in play)
//   await PTS.players()                 repeat until it returns left: 0 (each call works for about 25 seconds)
//   await PTS.matches()                 repeat until it returns left: 0 (every finished PL match, for the team charts)
//   PTS.scores('CB') / ('ST') / ('LB')  counts, overall top 12, shortlist top 12, United's own players
//   PTS.teams()                         table, team shot quality for and against, United's left-side starters
//
// Players who started the season in another league are left out: their page shows that league's stats first (LEAGUE_NAME check).
// PTS.scores() lists them as leftOut. Say in the post how many there were.
//
// Method: everyone with 450+ league minutes, percentile within his own league (ties count half), plain average = score.
// Shortlist: 800+ minutes, 30 or younger, FotMob value 50m euros or less.
const PTS = window.PTS = (() => {
  const UTD = 10260, LEAGUES = {47: 'premier-league', 87: 'laliga', 55: 'serie', 54: 'bundesliga', 53: 'ligue-1'};
  const LEAGUE_NAME = {47: 'Premier League', 87: 'LaLiga', 55: 'Serie A', 54: 'Bundesliga', 53: 'Ligue 1'};
  const LEFT = [38, 59, 68, 79];
  const posOf = c => c >= 33 && c <= 37 ? 'CB' : LEFT.includes(c) ? 'LB' : c >= 100 && c !== 103 && c !== 107 ? 'ST' : null;
  const MEAS = {CB: [['g'], ['gw90'], ['db', 1], ['lb']], ST: [['nx'], ['ib'], ['q']], LB: [['g'], ['db', 1], ['cc'], ['xa']]};  // 1 = lower is better
  const OWN = {CB: /Mart[ií]nez|Maguire|Yoro|Heaven|de Ligt/, ST: /Zirkzee|ko$/, LB: /Shaw|Dorgu|Dalot/};
  const B = {}, D = {}, G = {};
  let fixtures = [];
  const page = async u => JSON.parse((await fetch(u).then(r => r.text())).match(/<script id="__NEXT_DATA__"[^>]*>(.*?)<\/script>/s)[1]).props.pageProps;
  const run = async (todo, work, ms = 25000) => {
    const t0 = Date.now(), q = todo.slice();
    await Promise.all(Array.from({length: 8}, async () => {
      while (q.length && Date.now() - t0 < ms) { const x = q.shift(); try { await work(x); } catch (e) { await new Promise(r => setTimeout(r, 600)); } }
    }));
  };
  const wanted = () => Object.entries(B).flatMap(([k, b]) => b.filter(x => (x.MinutesPlayed >= 450 && posOf(x.Positions?.[0])) ||
    (x.TeamId === UTD && Object.values(OWN).some(r => r.test(x.ParticipantName)))).map(x => [+k, x]));
  const stats = d => { const o = {}; const w = x => { if (x && typeof x === 'object') { if (x.localizedTitleId && x.statValue != null && !(x.localizedTitleId in o)) o[x.localizedTitleId] = [x.per90, +String(x.statValue).replace(/,/g, '')]; Object.values(x).forEach(w); } }; w(d.firstSeasonStats); return o; };
  const info = (d, k) => d.playerInformation?.find(i => i.translationKey === k)?.value;
  const measure = (k, x) => {
    const d = D[x.ParticiantId], s = d && stats(d), m = x.MinutesPlayed;
    if (!s?.duel_won?.[1] || !s.duel_won_percent?.[1] || d.statSeasons?.[0]?.tournaments?.[0]?.name !== LEAGUE_NAME[k]) return null;
    const all = Math.round(s.duel_won[1] / s.duel_won_percent[1] * 100);
    const air = s.aerials_won_percent?.[1] ? Math.round(s.aerials_won[1] / s.aerials_won_percent[1] * 100) : 0;
    const gw = s.duel_won[1] - (s.aerials_won?.[1] || 0), gn = all - air;   // ground duels = all duels minus aerials
    const sh = (d.firstSeasonStats?.shotmap || []).filter(z => !z.isOwnGoal && z.situation !== 'Penalty');
    return {n: x.ParticipantName, t: x.TeamName, k, id: x.ParticiantId, utd: x.TeamId === UTD, m, g: gn ? 100 * gw / gn : 0, gw, gn, gw90: gw * 90 / m,
      db: s.dribbled_past?.[0] || 0, lb: s.line_breaking_passes?.[0] || 0, air: s.aerials_won_percent?.[1] || 0, cc: s.chances_created?.[0] || 0, xa: s.expected_assists?.[0] || 0,
      nx: s.non_penalty_xg?.[0] || 0, ib: sh.filter(z => z.isFromInsideBox).length * 90 / m, q: sh.length ? sh.reduce((a, z) => a + (z.expectedGoals || 0), 0) / sh.length : 0,
      goals: sh.filter(z => z.eventType === 'Goal').length, xgTotal: sh.reduce((a, z) => a + (z.expectedGoals || 0), 0), shots: sh.length,
      age: +(info(d, 'age_sentencecase')?.fallback || 0), foot: info(d, 'preferred_foot')?.fallback, value: (info(d, 'transfer_value')?.numberValue || 0) / 1e6,
      injury: d.injuryInformation?.name ? `${d.injuryInformation.name} / ${d.injuryInformation.expectedReturn?.expectedReturnFallback || ''}` : null};
  };
  const score = (o, pool, p) => {
    const v = pool.filter(z => z.k === o.k && z.id !== o.id).concat(pool.some(z => z.id === o.id) ? [o] : []);
    o.pct = MEAS[p].map(([f, low]) => Math.round(100 * (v.filter(z => low ? z[f] > o[f] : z[f] < o[f]).length + 0.5 * v.filter(z => z[f] === o[f]).length) / v.length));
    o.score = +(o.pct.reduce((a, b) => a + b, 0) / o.pct.length).toFixed(1);
    return o;
  };
  const tidy = o => Object.fromEntries(Object.entries(o).filter(([k]) => k !== 'id').map(([k, v]) => [k, typeof v === 'number' ? +v.toFixed(3) : v]));
  return {
    async boards() {
      for (const [id, slug] of Object.entries(LEAGUES)) {
        const p = await page(`https://www.fotmob.com/en-GB/leagues/${id}/stats/${slug}/players`);
        const u = p.stats.players.find(x => /mins_played/.test(x.fetchAllUrl || '')).fetchAllUrl;
        B[id] = (await fetch(u).then(r => r.json())).TopLists[0].StatList;
      }
      const all = [];
      for (const [id, slug] of Object.entries(LEAGUES)) {
        const f = (await page(`https://www.fotmob.com/en-GB/leagues/${id}/fixtures/${slug}`)).fixtures.allMatches;
        all.push(...f.filter(x => x.status.started && !x.status.finished && !x.status.cancelled).map(x => `${x.home.name} v ${x.away.name}`));
        if (+id === 47) fixtures = f.filter(x => x.status.finished);
      }
      // player stats move during a match but minutes don't, so per-90 numbers are wrong until it ends
      if (all.length) throw new Error('Games in play, run again when they finish: ' + all.join(', '));
      return {players: wanted().length, finishedPLmatches: fixtures.length, lastMatch: fixtures.map(f => f.status.utcTime).sort().at(-1)};
    },
    async players() {
      await run(wanted().filter(([, x]) => !D[x.ParticiantId]), async ([, x]) => { const p = await page('https://www.fotmob.com/en-GB/players/' + x.ParticiantId); D[x.ParticiantId] = p.data || p; });
      return {left: wanted().filter(([, x]) => !D[x.ParticiantId]).length};
    },
    async matches() {
      await run(fixtures.filter(f => !G[f.id]), async f => {
        const p = await page('https://www.fotmob.com/en-GB/match/' + f.id);
        if (String(p.general.matchId) !== String(f.id)) throw new Error('wrong match');
        const h = p.general.homeTeam, a = p.general.awayTeam, side = h.id === UTD ? p.content.lineup.homeTeam : a.id === UTD ? p.content.lineup.awayTeam : null;
        G[f.id] = {h: h.id, a: a.id, names: {[h.id]: h.name, [a.id]: a.name}, date: p.general.matchTimeUTCDate,
          left: side?.starters.find(x => [38, 68].includes(x.positionId))?.name, leftPos: side?.starters.find(x => [38, 68].includes(x.positionId))?.positionId,
          s: p.content.shotmap.shots.map(z => ({t: z.teamId, x: z.expectedGoals || 0, goal: z.eventType === 'Goal', og: z.isOwnGoal, pen: z.situation === 'Penalty', box: z.isFromInsideBox}))};
      });
      return {left: fixtures.filter(f => !G[f.id]).length};
    },
    scores(p) {
      const group = Object.entries(B).flatMap(([k, b]) => b.filter(x => x.MinutesPlayed >= 450 && posOf(x.Positions?.[0]) === p).map(x => [x, measure(+k, x)]));
      const pool = group.map(g => g[1]).filter(Boolean), leftOut = group.filter(g => !g[1]).map(([x]) => `${x.ParticipantName} (${x.TeamName}, ${x.MinutesPlayed} mins)`);
      pool.forEach(o => score(o, pool, p));
      pool.sort((a, b) => b.score - a.score).forEach((o, i) => { o.rank = i + 1; });
      const cut = pool.filter(o => o.m >= 800 && o.age <= 30 && o.value > 0 && o.value <= 50);
      const own = B[47].filter(x => x.TeamId === UTD && OWN[p].test(x.ParticipantName)).map(x => pool.find(o => o.id === x.ParticiantId) || measure(47, x)).filter(Boolean)
        .map(o => o.rank ? o : {...score(o, pool, p), rank: 'not in the group: shows where he would rank'});
      const per = {}; pool.forEach(o => { per[o.k] = (per[o.k] || 0) + 1; });
      return JSON.stringify({position: p, scored: pool.length, leftOut, perLeague: per, shortlisted: cut.length, top: pool.slice(0, 12).map(tidy), shortlist: cut.slice(0, 12).map(tidy), united: own.map(tidy)});
    },
    async teams() {
      const T = {};
      Object.values(G).forEach(g => g.s.filter(z => !z.og && !z.pen).forEach(z => {
        const vs = z.t === g.h ? g.a : g.h;
        const f = T[g.names[z.t]] ??= {shots: 0, xg: 0, goals: 0, box: 0, against: 0, xga: 0}, a = T[g.names[vs]] ??= {shots: 0, xg: 0, goals: 0, box: 0, against: 0, xga: 0};
        f.shots++; f.xg += z.x; f.goals += z.goal; f.box += z.box; a.against++; a.xga += z.x;
      }));
      const starts = Object.values(G).filter(g => g.h === UTD || g.a === UTD).sort((a, b) => new Date(a.date) - new Date(b.date))
        .map(g => [g.date.slice(0, 16), g.names[g.h === UTD ? g.a : g.h], g.left ?? null, g.leftPos === 68 ? 'wing-back' : 'left-back']);
      const table = (await page('https://www.fotmob.com/en-GB/leagues/47/table/premier-league')).table[0].data.table.all.map(r => [r.idx, r.name, r.played, r.scoresStr, r.pts]);
      return JSON.stringify({matches: Object.keys(G).length, table, unitedLeftSide: starts,
        teams: Object.entries(T).map(([n, v]) => ({n, shots: v.shots, xg: +v.xg.toFixed(2), goals: v.goals, perShot: +(v.xg / v.shots).toFixed(4), boxShare: +(v.box / v.shots).toFixed(3), against: v.against, xga: +v.xga.toFixed(2), perShotAgainst: +(v.xga / v.against).toFixed(4)}))});
    }
  };
})();
