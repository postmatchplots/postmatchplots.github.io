"""Builds long-shot-table.html, "Does anyone make long shots pay?", from the JSON
that scripts/pull_long_shots.js returns.

    python scripts/build_long_shots.py /path/outside/repo/longshots.json [--date 2026-12-17]

Every number in the page comes from the JSON, so a refresh is: run the pull, run this,
read the CHECK lines, look at the page. The CHECK lines flag anything that would make the
words wrong (a different team on top, the luck test no longer saying luck, and so on).
Then run scripts/make_social_cards.py long-shot-table for the share card.
"""
import json, random, statistics, sys, datetime, html
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SLUG = 'long-shot-table'
SHORT = {'Manchester United': 'Man Utd', 'Manchester City': 'Man City', 'Brighton & Hove Albion': 'Brighton',
         'Nottingham Forest': "Nott'm Forest", 'Tottenham Hotspur': 'Tottenham', 'Newcastle United': 'Newcastle',
         'AFC Bournemouth': 'Bournemouth', 'Leeds United': 'Leeds', 'Ipswich Town': 'Ipswich', 'Hull City': 'Hull',
         'Coventry City': 'Coventry', 'West Ham United': 'West Ham', 'Wolverhampton Wanderers': 'Wolves'}
WORD = {1: 'one', 2: 'two', 3: 'three', 4: 'four', 5: 'five', 6: 'six', 7: 'seven', 8: 'eight', 9: 'nine', 10: 'ten'}
checks = []


def check(ok, msg):
    checks.append(('ok   ' if ok else 'CHECK') + ' ' + msg)


def sn(t):
    return SHORT.get(t, t)


def pct(v, d=0):
    return f'{v * 100:.{d}f}%'


def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def luck_test(teams, runs=20000):
    """If every long shot went in at its team's average xG per long shot, how far up would
    the luckiest team be, and how often would someone be at least as far up as the real leader?"""
    rnd = random.Random(1)
    top_obs = max(t['longGoals'] - t['longXg'] for t in teams)
    tops = []
    for _ in range(runs):
        best = -99
        for t in teams:
            p = t['longXg'] / t['long']
            g = sum(rnd.random() < p for _ in range(t['long']))
            best = max(best, g - t['longXg'])
        tops.append(best)
    return statistics.mean(tops), sum(x >= top_obs - 1e-9 for x in tops) / runs


def main():
    args = sys.argv[1:]
    date = '2026-12-17'
    if '--date' in args:
        i = args.index('--date'); date = args[i + 1]; del args[i:i + 2]
    d = json.load(open(args[0]))
    T = d['teams']
    check(not d.get('bad'), f"{d['matches']} matches pulled, {len(d.get('bad', []))} with a mismatched id")
    gp = sorted({t['gp'] for t in T})
    last = datetime.date.fromisoformat(d['lastMatch'][:10])
    upto = f'{last.day} {last:%B %Y}'
    pub = datetime.date.fromisoformat(date)
    pubtxt = f'{pub.day} {pub:%B %Y}'

    S = sum(t['shots'] for t in T); L = sum(t['long'] for t in T)
    G = sum(t['longGoals'] for t in T); X = sum(t['longXg'] for t in T)
    IG = sum(t['inGoals'] for t in T); IS = sum(t['inShots'] for t in T)
    share = lambda t: t['long'] / t['shots']
    by_share = sorted(T, key=share, reverse=True)
    utd = next(t for t in T if t['team'] == 'Manchester United')
    u_rank = by_share.index(utd) + 1
    check(u_rank == 1, f'United {ordinal(u_rank)} for share of shots from distance ({pct(share(utd), 1)}); words say highest')
    lows = by_share[-2:]
    next_long = max((t for t in T if t is not utd), key=lambda t: t['long'])
    check(next_long['long'] < 100 < utd['long'], f"United {utd['long']} long shots, next {sn(next_long['team'])} {next_long['long']}; words say nobody else has had 100")
    most = max(T, key=lambda t: t['shots'])
    check(most is utd, f"most shots: {sn(most['team'])} ({most['shots']}); words say United")
    diff = lambda t: t['longGoals'] - t['longXg']
    by_diff = sorted(T, key=diff, reverse=True)
    top = by_diff[0]; second = by_diff[1]
    luck_mean, luck_p = luck_test(T)
    check(luck_p >= 0.1, f'luck test: luckiest team expected at +{luck_mean:.1f}, real leader {sn(top["team"])} +{diff(top):.1f}, p={luck_p:.2f} (words say "looks like luck" only if p >= 0.1)')
    check(abs(G - X) <= 0.15 * X, f'league long-shot goals {G} v xG {X:.1f}; words say the model is close')
    top_share_goals = top['longGoals'] / (top['longGoals'] + top['inGoals'])
    long_dep = sorted(T, key=lambda t: t['longGoals'] / max(1, t['longGoals'] + t['inGoals']), reverse=True)
    check(long_dep[0] is top, f'{sn(long_dep[0]["team"])} has the highest share of goals from distance; words say {sn(top["team"])}')
    worst = by_diff[-1]
    cut = d['topShooters'][9]['long']
    P = [p for p in d['topShooters'] if p['long'] >= cut]   # top ten, plus anyone tied with tenth
    bruno = next((p for p in d['topShooters'] if p['n'] == 'Bruno Fernandes'), None)
    check(bruno is not None and bruno['goals'] == 0, f'Bruno long shots {bruno and bruno["long"]}, goals {bruno and bruno["goals"]}; words say none have gone in')
    check(P[0]['n'] == 'Julio Enciso', f'most long shots: {P[0]["n"]} ({P[0]["long"]}); words name Enciso')
    one_in = round(L / G)
    best_rate = max(T, key=lambda t: t['longGoals'] / t['long'])
    if best_rate is top:
        hit_note = ''
    elif best_rate is second:
        hit_note = f", and they actually have the best hit rate of anyone: {second['longGoals']} from {second['long']}"
    else:
        hit_note = f". {sn(best_rate['team'])} have the best hit rate, {best_rate['longGoals']} from {best_rate['long']}"
    check(P[0]['xg'] < 1.58, f"{P[0]['n']} long-shot xG {P[0]['xg']}; words say less than two penalties' worth (1.58)")
    mid = sum(0.3 <= share(t) < 0.4 for t in T)
    check(mid >= 12, f'{mid} of 20 teams between 30% and 40% long-shot share; words say the split does not change much')

    title = 'Does anyone make long shots pay?'
    summary = f"Not really. {sn(top['team'])} come closest, and that's what luck looks like."
    desc = (f"{pct(L / S)} of Premier League shots come from outside the box and about one in {one_in} goes in. "
            f"{sn(top['team'])} are furthest ahead of their xG from distance, by about what chance alone would produce.")
    luck_line = ('looks a lot like luck' if luck_p >= 0.1 else 'is more than luck would usually give')

    figs = [
        (f'{L:,}', f'Premier League shots from outside the box this season'),
        (f'1 in {one_in}', f'go in: {G} goals, against {X:.1f} expected'),
        (pct(share(utd)), f'of United\'s shots come from distance, the highest share', 'red'),
        (f'+{diff(top):.1f}', f'{sn(top["team"])}, the most goals above xG from distance. Chance alone would give someone about +{luck_mean:.1f}'),
    ]
    figs_html = ''.join(f'<div class="fg"><div class="num{" " + f[2] if len(f) > 2 else ""}">{html.escape(f[0])}</div><div class="lab">{html.escape(f[1])}</div></div>' for f in figs)

    secs = f'''<div class="sec read">
  <h2>Everyone has a go, United most of all</h2>
  <p>Across {d['matches']} league games this season, {L:,} of the {S:,} shots have come from outside the box. That's {pct(L / S)}, roughly one in three, and the split doesn't change much from team to team: {mid} of the 20 sides sit between 30% and 40%.</p>
  <p>United are top of the pile. They've had more shots than anyone, {utd['shots']}, and {utd['long']} of them, {pct(share(utd))}, have come from distance. No other side has had even 100 long shots; {sn(next_long['team'])} are next with {next_long['long']}. At the other end, {sn(lows[0]['team'])} ({pct(share(lows[0]))}) and {sn(lows[1]['team'])} ({pct(share(lows[1]))}) go long far less often and work the ball into the box instead.</p>
</div>
<div class="chart">
  <h3>Share of shots from outside the box</h3>
  <div class="rows" id="share"></div>
  <p class="cap">All 20 PL teams, own goals left out. League share: {pct(L / S)}.</p>
</div>

<div class="sec read">
  <h2>The xG model has long shots nailed</h2>
  <p>A shot from outside the box goes in about one time in {one_in}. Inside it, penalties included, it's one in {round(IS / IG)}. Add up the expected goals for all {L:,} long shots and you get {X:.1f}. The actual number of goals: {G}. Across the whole league, distance shooting does almost exactly what the model says it will.</p>
  <p>That's the backdrop for the real question. If one team had cracked it, with better technique or shooters picked out for it, they'd be scoring clearly more than their long shots are worth. So here's every team's goals from distance minus their xG from distance.</p>
</div>
<div class="chart">
  <h3>Goals from outside the box, minus expected goals</h3>
  <div class="rows" id="diff"></div>
  <p class="cap">All 20 PL teams. Right of the line: more long-range goals than the shots were worth. Hover a row for the numbers.</p>
</div>

<div class="sec read">
  <h2>{sn(top['team'])} come closest, and that {luck_line}</h2>
  <p>{sn(top['team'])} have scored {top['longGoals']} from {top['long']} long shots, worth {top['longXg']:.1f} xG, so {diff(top):.1f} more than expected. {sn(second['team'])} are next at +{diff(second):.1f}{hit_note}. At the other end, {sn(worst['team'])} have {worst['longGoals']} from {worst['long']} ({diff(worst):+.1f}).</p>
  <p>Is {diff(top):.1f} a lot? Imagine a league where nobody has any special skill from distance, and every long shot goes in exactly as often as its xG says. Play {gp[-1]} games of that 20,000 times, and the luckiest team usually ends up about {luck_mean:.1f} goals ahead. That's a team you'd be calling the best long-range side in the country, purely by chance. In {pct(luck_p)} of those make-believe seasons, someone finishes at least as far ahead as {sn(top['team'])}.</p>
  <p class="callout">{top['longGoals']} of the {top['longGoals'] + top['inGoals']} goals {sn(top['team'])} have scored themselves (own goals aside) have come from outside the box, {pct(top_share_goals)}, the most of any side. Inside it they have {top['inGoals']} from {top['inXg']:.1f} xG.</p>
</div>

<div class="sec read">
  <h2>The specialists aren't special either</h2>
  <p>{P[0]['n']} has taken more shots from distance than anyone, {P[0]['long']}, and scored {WORD.get(P[0]['goals'], P[0]['goals'])}. {P[1]['n']} is next with {P[1]['long']}{', and none have gone in' if P[1]['goals'] == 0 else ' and ' + WORD.get(P[1]['goals'], str(P[1]['goals'])) + ' goals'}. All {P[0]['long']} of {P[0]['n'].split()[-1]}'s efforts add up to {P[0]['xg']:.1f} xG, less than two penalties' worth. Down this list, nobody has more than {WORD.get(max(p['goals'] for p in P))} goals from distance. It's not a plan, it's a lottery ticket.</p>
</div>
<div class="chart">
  <h3>Most shots from outside the box</h3>
  <div class="rows" id="who"></div>
  <p class="cap">Everyone with {cut} or more shots from outside the box. Bar = shots; on the right, goals scored of shots taken. Hover a row for the club and xG.</p>
</div>

<div class="sec read">
  <h2>The answer</h2>
  <p>Not really. Long shots go in about one time in {one_in}, give or take a bit of luck for each team, and the model that says so is very close across the league. {sn(top['team'])} are ahead of it, but by about as much as the luckiest team would be anyway. For United, who shoot from distance more than anyone, that's the point: every 25-yard hit is a one-in-{one_in} chance that was taken instead of looking for a better one.</p>
</div>
<div class="sec read">
  <h3>How this was made</h3>
  <p class="small">Data from FotMob (Opta), Premier League 2026/27, every league match up to {upto} ({d['matches']} games, {gp[-1]} per team). Shots and xG per shot come from each match's shot map; "outside the box" is FotMob's own flag. Own goals are left out. The luck test gives every team its own average xG per long shot, replays its long shots 20,000 times, and records how far ahead the luckiest of the 20 finishes. Small numbers: read every team's figure as a direction, not a verdict. New to xG? <a href="what-is-xg.html">What is xG?</a></p>
</div>'''

    share_rows = [[sn(t['team']), round(share(t) * 100, 1), t['long'], t['shots']] for t in by_share]
    diff_rows = [[sn(t['team']), round(diff(t), 2), t['longGoals'], t['long'], t['longXg']] for t in by_diff]
    who_rows = [[p['n'], sn(p['team']), p['long'], p['goals'], p['xg']] for p in P]

    head_desc = html.escape(desc)
    jsonld = json.dumps({"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc, "datePublished": date, "dateModified": date,
                         "image": f"https://postmatchplots.github.io/social/{SLUG}.png", "mainEntityOfPage": f"https://postmatchplots.github.io/{SLUG}.html",
                         "author": {"@type": "Organization", "name": "Post-Match Plots", "url": "https://postmatchplots.github.io/"},
                         "publisher": {"@type": "Organization", "name": "Post-Match Plots", "logo": {"@type": "ImageObject", "url": "https://postmatchplots.github.io/logo.svg"}}}, ensure_ascii=False)
    page = f'''<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} | Post-Match Plots</title>
<meta name="description" content="{head_desc}">
<link rel="canonical" href="https://postmatchplots.github.io/{SLUG}.html">
<link rel="icon" type="image/svg+xml" href="logo.svg">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<link rel="alternate" type="application/rss+xml" title="Post-Match Plots" href="feed.xml">
<meta property="og:type" content="article">
<meta property="article:published_time" content="{date}">
<meta name="pmp:summary" content="{html.escape(summary)}">
<meta property="og:site_name" content="Post-Match Plots">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{head_desc}">
<meta property="og:url" content="https://postmatchplots.github.io/{SLUG}.html">
<meta property="og:image" content="https://postmatchplots.github.io/social/{SLUG}.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{title}">
<meta name="twitter:description" content="{head_desc}">
<meta name="twitter:image" content="https://postmatchplots.github.io/social/{SLUG}.png">
<script type="application/ld+json">{jsonld}</script>
<link rel="stylesheet" href="site.css">
<style>#who .row{{grid-template-columns:10em minmax(0,1fr) 4.2em}}@media(max-width:600px){{#who .row{{grid-template-columns:8.5em minmax(0,1fr) 3.8em}}}}</style>
</head>
<body>
<header class="top"><div class="wrap">
  <a class="brand" href="index.html"><img src="logo.svg" alt="" width="40" height="40">Post-Match Plots</a>
  <nav><a href="index.html#posts">Posts</a><a href="index.html#guides">Guides</a><a href="index.html#about">About</a><a href="feed.xml">RSS</a></nav>
</div></header>

<main>
<section class="band pitchband"><div class="wrap">
  <p class="small" style="color:#c9d4cd;margin-bottom:10px">The long-shot table &nbsp;/&nbsp; {pubtxt}</p>
  <h1 style="max-width:900px">{title}</h1>
  <p class="stand">On Monday Night Football this week, Jamie Carragher called United's shot count a waste of time once you look at the quality, with the shots from outside the box a big part of it. He's got a point: they've scored {utd['longGoals']} from {utd['long']} out there. But does anyone make long shots pay? Not really. Roughly one long shot in {one_in} goes in, and the team furthest ahead of their xG, {sn(top['team'])}, are ahead by about as much as pure chance would hand one of the 20 by now.</p>
</div></section>

<section class="band" style="padding-top:0"><div class="wrap">
  <div class="figs">{figs_html}</div>
</div></section>

<article class="band" style="padding-top:8px"><div class="wrap">
{secs}
</div></article>

<section class="band" style="background:var(--panel)"><div class="wrap">
  <h2>Read next</h2>
  <div class="series"><a class="card" href="united-shot-quality.html"><div class="meta">United at 11 games &nbsp;/&nbsp; Shot quality</div><h3 style="font-size:19px;margin:0">Why don&#x27;t United&#x27;s 203 shots add up to more?</h3></a><a class="card" href="united-finishing-luck.html"><div class="meta">United at 11 games &nbsp;/&nbsp; Finishing</div><h3 style="font-size:19px;margin:0">Are United unlucky in front of goal?</h3></a><a class="card" href="what-is-xg.html"><div class="meta">Guide</div><h3 style="font-size:19px;margin:0">What is xG?</h3></a></div>
</div></section>
</main>

<footer class="band"><div class="wrap">
  <span>Post-Match Plots. Football, drawn with data.</span>
  <span>Data: FotMob / Opta</span>
</div></footer>

<script src="charts.js"></script>
<script>
{{
  const U = n => n === 'Man Utd';
  const S = {json.dumps(share_rows, ensure_ascii=False)};
  PMP.rows(document.getElementById('share'), {{rows: S.map(r => ({{n: r[0], v: r[1], u: U(r[0])}})), max: 50, f: v => v.toFixed(0) + '%'}});
  const D = {json.dumps(diff_rows, ensure_ascii=False)};
  PMP.diverge(document.getElementById('diff'), {{rows: D.map(r => ({{n: r[0], v: r[1], u: U(r[0])}})), f: v => v.toFixed(1)}});
  document.querySelectorAll('#diff .row').forEach((el, i) => el.title = `${{D[i][2]}} goals from ${{D[i][3]}} long shots, ${{D[i][4].toFixed(1)}} xG`);
  const W = {json.dumps(who_rows, ensure_ascii=False)};
  const wl = Object.fromEntries(W.map(r => [r[0], r]));
  PMP.rows(document.getElementById('who'), {{rows: W.map(r => ({{n: r[0], v: r[2], u: r[1] === 'Man Utd'}})), f: v => v}});
  document.querySelectorAll('#who .row').forEach((el, i) => {{ const r = W[i]; el.querySelector('.v').textContent = `${{r[3]}} of ${{r[2]}}`; el.title = `${{r[1]}}: ${{r[3]}} ${{r[3] === 1 ? 'goal' : 'goals'}} from ${{r[2]}} long shots, ${{r[4].toFixed(1)}} xG`; }});
}}
</script>
</body>
</html>
'''
    (ROOT / f'{SLUG}.html').write_text(page)
    print(f'wrote {SLUG}.html (data to {upto}, {d["matches"]} matches, publish date {date})')
    for c in checks:
        print(c)


if __name__ == '__main__':
    main()
