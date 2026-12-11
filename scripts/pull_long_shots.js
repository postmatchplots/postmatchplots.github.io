/* Long-shot table: pulls every finished Premier League match's shot map from FotMob
   and returns team and player totals for shots from outside the box.
   Run in the browser console on any fotmob.com page (top-level await).
   Save what it returns as a .json file OUTSIDE this repo, then run
   python scripts/build_long_shots.py longshots.json
   Own goals are left out. "Outside the box" is FotMob's own isFromInsideBox flag. */
(async () => {
  const P = async u => {
    const h = await fetch(u).then(r => r.text());
    return JSON.parse(h.match(/<script id="__NEXT_DATA__"[^>]*>(.*?)<\/script>/s)[1]).props.pageProps;
  };
  const all = (await P('/en-GB/leagues/47/fixtures/premier-league')).fixtures.allMatches;
  const done = all.filter(f => f.status.finished);
  const names = {};
  all.forEach(f => { names[f.home.id] = f.home.name; names[f.away.id] = f.away.name; });
  const teams = {}, players = {}, bad = [];
  const T = id => teams[id] || (teams[id] = {team: names[id], gp: 0, shots: 0, long: 0, longGoals: 0, longXg: 0, inShots: 0, inGoals: 0, inXg: 0, fkLong: 0, fkLongGoals: 0});
  const q = [...done];
  let last = '';
  async function worker() {
    while (q.length) {
      const f = q.shift();
      // /en-GB/match/<id> always gives this match; the slug path can give the return fixture
      const pp = await P('/en-GB/match/' + f.id);
      if (String(pp.general.matchId) !== String(f.id)) { bad.push(f.id); continue; }
      if (f.status.utcTime > last) last = f.status.utcTime;
      T(+f.home.id).gp++; T(+f.away.id).gp++;
      for (const s of pp.content.shotmap.shots) {
        if (s.isOwnGoal) continue;
        const t = T(s.teamId), goal = s.eventType === 'Goal' ? 1 : 0, xg = s.expectedGoals || 0;
        t.shots++;
        if (s.isFromInsideBox) { t.inShots++; t.inGoals += goal; t.inXg += xg; continue; }
        t.long++; t.longGoals += goal; t.longXg += xg;
        if (s.situation === 'FreeKick') { t.fkLong++; t.fkLongGoals += goal; }
        const k = s.playerId + '';
        const p = players[k] || (players[k] = {n: s.playerName, team: names[s.teamId], long: 0, goals: 0, xg: 0});
        p.long++; p.goals += goal; p.xg += xg;
      }
    }
  }
  await Promise.all([worker(), worker(), worker(), worker()]);
  const r2 = v => Math.round(v * 100) / 100;
  Object.values(teams).forEach(t => { t.longXg = r2(t.longXg); t.inXg = r2(t.inXg); });
  const top = Object.values(players).sort((a, b) => b.long - a.long || b.goals - a.goals).slice(0, 30).map(p => ({...p, xg: r2(p.xg)}));
  return JSON.stringify({pulled: new Date().toISOString(), matches: done.length, lastMatch: last, round: Math.max(...done.map(f => +f.round)), bad, teams: Object.values(teams), topShooters: top});
})();
