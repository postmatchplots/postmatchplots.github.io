"""Builds united-when-losing.html, "Are United different when they're losing?", from two JSON
files kept OUTSIDE the repo (raw data never goes on the site):

    python scripts/build_losing.py teamtable.json united.json [--date 2026-12-24]

teamtable.json: every team's minutes, shots, non-penalty xG for and against, split by game
state (winning / drawing / losing), once for all minutes and once for 11 v 11 only.
united.json: United's matches, the score segments of each game and every shot in them.
Both come from FotMob match pages (shot maps + goal and card events); the method is under
"How this was made" in the page. Every number in the words comes from these files, so a
refresh is: pull again, run this, read the CHECK lines, look at the page. CHECK flags anything
that would make the words wrong (United no longer 2nd for time behind, and so on).
Then run scripts/make_social_cards.py united-when-losing for the share card.
"""
import json, sys, datetime, html
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SLUG = 'united-when-losing'
UTD = 'Manchester United'
SHORT = {'Manchester United': 'Man Utd', 'Manchester City': 'Man City', 'Brighton & Hove Albion': 'Brighton',
         'Nottingham Forest': "Nott'm Forest", 'Tottenham Hotspur': 'Tottenham', 'Newcastle United': 'Newcastle',
         'AFC Bournemouth': 'Bournemouth', 'Leeds United': 'Leeds', 'Ipswich Town': 'Ipswich', 'Hull City': 'Hull',
         'Coventry City': 'Coventry', 'West Ham United': 'West Ham', 'Wolverhampton Wanderers': 'Wolves'}
WORD = {0: 'none', 1: 'one', 2: 'two', 3: 'three', 4: 'four', 5: 'five', 6: 'six', 7: 'seven', 8: 'eight', 9: 'nine', 10: 'ten',
        11: 'eleven', 12: 'twelve', 13: 'thirteen', 14: 'fourteen', 15: 'fifteen', 16: 'sixteen', 17: 'seventeen', 18: 'eighteen'}
MIN_LOSING = 250   # minutes behind needed to be in the attack and defence charts
checks = []


def check(ok, msg):
    checks.append(('ok   ' if ok else 'CHECK') + ' ' + msg)


def sn(t):
    return SHORT.get(t, t)


def nth(n):
    return {1: 'first', 2: 'second', 3: 'third', 4: 'fourth', 5: 'fifth'}.get(n, ordinal(n))


def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def rate(z):
    """z = [min, games, shots, npShots, npxg, outsideBox, inBox, shotsAg, npxgAg, goalsFor, goalsAg]"""
    m = z[0]
    return {'min': m, 'shots': z[2] / m * 90, 'xg': z[4] / m * 90, 'per': z[4] / max(z[3], 1), 'out': z[5] / max(z[2], 1),
            'xga': z[8] / m * 90, 'gf': z[9], 'ga': z[10]}


def league(T, k):
    return rate([sum(v[k][i] for v in T.values()) for i in range(11)])


def main():
    args = sys.argv[1:]
    date = '2026-12-24'
    if '--date' in args:
        i = args.index('--date'); date = args[i + 1]; del args[i:i + 2]
    tt = json.load(open(args[0]))
    ud = json.load(open(args[1]))
    T, T11 = tt['all'], tt['11v11']
    pub = datetime.date.fromisoformat(date)
    pubtxt = f'{pub.day} {pub.strftime("%B %Y")}'

    # ---- time in each state
    tot = {n: sum(v[k][0] for k in 'WDL') for n, v in T.items()}
    share = {n: {k: v[k][0] / tot[n] for k in 'WDL'} for n, v in T.items()}
    by_l = sorted(T, key=lambda n: -share[n]['L'])
    u_rank_l = by_l.index(UTD) + 1
    check(u_rank_l == 2, f'United {ordinal(u_rank_l)} for share of minutes behind (words say second, after {sn(by_l[0])})')
    first = by_l[0]
    uL, uD, uW = (T[UTD][k][0] for k in 'LDW')
    games = len(ud['matches'])
    segs = ud['segs']
    trailed = sorted({s[0] for s in segs if s[3] == 'L'})
    conceded_first = 0
    for m in ud['matches']:
        ms = [s for s in segs if s[0] == m['id']]
        nz = [s for s in ms if s[4] != '0-0']
        if nz and nz[0][4].startswith('0-'):
            conceded_first += 1
    pts = lambda sc: 3 if int(sc.split('-')[0]) > int(sc.split('-')[1]) else 1 if sc.split('-')[0] == sc.split('-')[1] else 0
    tr_matches = [m for m in ud['matches'] if m['id'] in trailed]
    comeback = [m for m in tr_matches if pts(m['score']) > 0]
    comeback_pts = sum(pts(m['score']) for m in comeback)
    all_pts = sum(pts(m['score']) for m in ud['matches'])
    check(all_pts == 11, f'United points from the {games} games = {all_pts} (table says 11 after round 16)')

    # ---- attack and defence while behind
    q = [n for n in T if T[n]['L'][0] >= MIN_LOSING]
    R = {n: {k: rate(T[n][k]) for k in 'WDL'} for n in T}
    R11 = {n: {k: rate(T11[n][k]) for k in 'WDL'} for n in T11}
    lg = {k: league(T, k) for k in 'WDL'}
    lg11 = {k: league(T11, k) for k in 'WDL'}
    u, u11 = R[UTD], R11[UTD]
    lift = {n: R[n]['L']['xg'] - R[n]['D']['xg'] for n in q}
    by_att = sorted(q, key=lambda n: -R[n]['L']['xg'])
    by_lift = sorted(q, key=lambda n: -lift[n])
    by_def = sorted(q, key=lambda n: -R[n]['L']['xga'])
    att_rank, lift_rank, def_rank = by_att.index(UTD) + 1, by_lift.index(UTD) + 1, by_def.index(UTD) + 1
    q11 = [n for n in T11 if T11[n]['L'][0] >= MIN_LOSING]
    att11_rank = sorted(q11, key=lambda n: -R11[n]['L']['xg']).index(UTD) + 1
    shots_rank = sorted(q, key=lambda n: -R[n]['L']['shots']).index(UTD) + 1
    check(att_rank <= 3, f'United {ordinal(att_rank)} of {len(q)} for npxG per 90 when behind (words: "{ordinal(att_rank)}")')
    check(def_rank == 2, f'United {ordinal(def_rank)} worst of {len(q)} for npxG against per 90 when behind, worst {sn(by_def[0])} (words say only {sn(by_def[0])} worse)')
    check(u['L']['xg'] > u['D']['xg'] and u['L']['xga'] > u['D']['xga'], 'United better in attack and worse in defence when behind than when level')
    check(abs(u['L']['out'] - u['D']['out']) < 0.05, f"United's long-shot share barely moves: {u['D']['out']:.0%} level, {u['L']['out']:.0%} behind")
    check(u11['L']['xg'] > u['L']['xg'], '11 v 11 makes the attacking lift bigger, not smaller (words say so)')
    check(u11['L']['xga'] < u['L']['xga'], '11 v 11 makes the defending smaller (words say so)')
    check(u['L']['per'] > u['D']['per'], 'xG per shot higher behind than level (words say the shots get a bit better)')
    uLx = T[UTD]['L']
    small_hi = [n for n in T if n not in q and T[n]['L'][0] > 0 and R[n]['L']['xg'] > u['L']['xg']]
    small_note = ''.join(f" ({sn(n)} have been even better, {R[n]['L']['xg']:.2f}, but they've only been behind for {T[n]['L'][0]} minutes all season.)" for n in small_hi)
    check(len(small_hi) <= 1, f'teams under {MIN_LOSING} losing minutes who out-create United when behind: {[sn(n) for n in small_hi]} (named in the words)')
    n_down = sum(1 for n in q if lift[n] < 0)
    check(n_down >= 5, f'{n_down} of {len(q)} sides create less when losing than level (words say so)')
    chances_per_game = uL / 90

    title = "Are United different when they're losing?"
    summary = "Yes. Better going forward, leakier at the back, and they're behind almost half the time."
    desc = (f"United have spent {share[UTD]['L']:.0%} of their league minutes behind, more than anyone but {sn(first)}. "
            f"Going behind lifts their attack more than most sides' ({u['D']['xg']:.2f} to {u['L']['xg']:.2f} xG per 90) and opens them up at the back.")

    fig = lambda num, lab, red=False: f'<div class="fg"><div class="num{" red" if red else ""}">{num}</div><div class="lab">{lab}</div></div>'
    figs_html = (fig(f"{share[UTD]['L']:.0%}", f"of United's league minutes spent losing, second only to {sn(first)}", True) +
                 fig(f"{u['L']['xg']:.2f}", f"xG per 90 when behind, up from {u['D']['xg']:.2f} when level") +
                 fig(f"+{u['L']['xg'] - u['D']['xg']:.2f}", f"extra xG per 90 United create once behind. The average side: +{lg['L']['xg'] - lg['D']['xg']:.2f}") +
                 fig(f"{u['L']['xga']:.2f}", f"xG conceded per 90 when behind, {nth(def_rank)} worst in the league", True))

    names = lambda ms: ', '.join(f"{m['opp'] if m['opp'] not in SHORT else sn(m['opp'])} {m['score']}" for m in ms)
    secs = f'''<div class="sec read">
  <h2>Behind for almost half the game</h2>
  <p>United have played {uL + uD + uW:,} minutes of league football this season, stoppage time included. They've been losing for {uL} of them, {share[UTD]['L']:.0%}. Level for {uD}, winning for just {uW}. Only {sn(first)} have spent more of their season behind ({share[first]['L']:.0%}).</p>
  <p>It starts early. United conceded the first goal in {WORD[conceded_first]} of their {WORD[games]} games, and only {WORD[games - len(trailed)]} times did they get through a match without trailing at all.</p>
</div>
<div class="chart">
  <h3>Share of league minutes spent losing, drawing and winning</h3>
  <div class="rows" id="time"></div>
  <p class="cap">All 20 PL teams, sorted by time spent behind. Red: losing. Grey: level. Light: winning. Right: share of minutes behind. Minutes include stoppage time.</p>
</div>

<div class="sec read">
  <h2>Going behind switches something on</h2>
  <p>You'd expect any team to attack more once they're behind, with the side in front happy to sit back. On average it's barely a nudge. Across the league, teams create {lg['D']['xg']:.2f} xG per 90 minutes when level and {lg['L']['xg']:.2f} when losing, and {WORD[n_down]} of the {len(q)} sides here actually create less once they go behind.</p>
  <p>United jump from {u['D']['xg']:.2f} to {u['L']['xg']:.2f}. Of the {len(q)} sides who've spent {MIN_LOSING} minutes or more behind, only {' and '.join(sn(n) for n in by_att[:att_rank - 1])} create more.{small_note} They take more shots ({u['D']['shots']:.1f} per 90 level, {u['L']['shots']:.1f} behind) and slightly better ones ({u['D']['per']:.2f} xG a shot, up to {u['L']['per']:.2f}). Oddly, the long-range habit doesn't change: {u['D']['out']:.0%} of their shots come from outside the box when level, {u['L']['out']:.0%} when behind.</p>
</div>
<div class="chart">
  <h3>Chances created when level and when losing</h3>
  <div class="rows" id="att"></div>
  <p class="cap">Non-penalty xG per 90 minutes. Hollow: when level. Filled: when losing. Teams with {MIN_LOSING}+ minutes behind ({len(q)} of 20), sorted by the losing figure.</p>
</div>

<div class="sec read">
  <h2>And the back door swings open</h2>
  <p>Here's the catch. While United are behind, they also concede {u['L']['xga']:.2f} xG per 90, against {u['D']['xga']:.2f} when level. A team that's losing usually concedes {lg['L']['xga']:.2f}. Only {sn(by_def[0])} leak more when they're behind.</p>
  <p>Put both together and United's games turn into basketball once they go a goal down: chances at both ends. They've scored {uLx[9]} goals while losing and conceded {uLx[10]}.</p>
</div>
<div class="chart">
  <h3>When losing: chances created against chances conceded</h3>
  <div class="fig tall" id="both"><svg role="img" aria-label="Scatter of xG created against xG conceded per 90 minutes while losing, for {len(q)} Premier League teams. United sit top right: {u['L']['xg']:.2f} created and {u['L']['xga']:.2f} conceded."></svg></div>
  <p class="cap">Non-penalty xG per 90 minutes while behind. Teams with {MIN_LOSING}+ minutes behind. Dashed lines: the league's losing sides on average. Top right = open games.</p>
</div>

<div class="sec read">
  <p class="callout">That version of United has been worth something. Of their {all_pts} points, {comeback_pts} came from games they were losing at some stage: {names(comeback)}.</p>
  <p>Red cards muddy this a bit. United have had two players sent off, both in defeats (Yoro after 8 minutes at Liverpool, Martínez at Chelsea), and played against ten men at Old Trafford twice. Count only the minutes before any red card and the attack gets better still ({u11['L']['xg']:.2f} xG per 90 when behind, still {nth(att11_rank)} of those sides), while the defending looks less wild ({u11['L']['xga']:.2f}). Same story, slightly different volume.</p>
</div>

<div class="sec read">
  <h2>The answer</h2>
  <p>Yes. A goal down, United are one of the most dangerous sides in the league, and one of the easiest to score against. The worrying part is how often they need that version of themselves: they've been behind for {share[UTD]['L']:.0%} of the season. The team that turns up at 0-1 is the one fans want to see from the first whistle. The trick is getting it without the open door at the back.</p>
</div>
<div class="sec read">
  <h3>How this was made</h3>
  <p class="small">Data from FotMob (Opta), Premier League 2026/27, every league match up to {ud.get('upto', '20 December 2026')} ({tt.get('matches', 159)} games). For every shot, the score at that moment comes from the goal times; the minutes in each state run from goal to goal, stoppage time included. xG figures leave out penalties (a penalty is the same chance whatever the score). Own goals are left out of the shots. "11 v 11" stops each match at its first red card. Small samples: United's {uL} minutes behind are about {chances_per_game:.0f} games' worth, so read the figures as a direction, not a verdict. New to xG? <a href="what-is-xg.html">What is xG?</a></p>
</div>'''

    time_rows = [[sn(n), round(share[n]['L'] * 100, 1), round(share[n]['D'] * 100, 1), round(share[n]['W'] * 100, 1), T[n]['L'][0]] for n in by_l]
    att_rows = [[sn(n), round(R[n]['D']['xg'], 2), round(R[n]['L']['xg'], 2), round(R[n]['L']['shots'], 1)] for n in by_att]
    both_pts = [[sn(n), round(R[n]['L']['xg'], 2), round(R[n]['L']['xga'], 2), T[n]['L'][0]] for n in q]
    lab = [sn(n) for n in {by_att[0], by_att[1], by_def[0], by_def[-1], sorted(q, key=lambda n: R[n]['L']['xg'])[0]} if n != UTD]
    xs, ys = [p[1] for p in both_pts], [p[2] for p in both_pts]
    xr = [max(0, round(min(xs) - 0.25, 1)), round(max(xs) + 0.25, 1)]
    yr = [max(0, round(min(ys) - 0.25, 1)), round(max(ys) + 0.25, 1)]
    check(max(xs) < 2.5 and max(ys) < 2.5, 'scatter fits the 0.5-step ticks')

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
<title>{html.escape(title)} | Post-Match Plots</title>
<meta name="description" content="{head_desc}">
<link rel="canonical" href="https://postmatchplots.github.io/{SLUG}.html">
<link rel="icon" type="image/svg+xml" href="logo.svg">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<link rel="alternate" type="application/rss+xml" title="Post-Match Plots" href="feed.xml">
<meta property="og:type" content="article">
<meta property="article:published_time" content="{date}">
<meta name="pmp:summary" content="{html.escape(summary)}">
<meta property="og:site_name" content="Post-Match Plots">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{head_desc}">
<meta property="og:url" content="https://postmatchplots.github.io/{SLUG}.html">
<meta property="og:image" content="https://postmatchplots.github.io/social/{SLUG}.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{html.escape(title)}">
<meta name="twitter:description" content="{head_desc}">
<meta name="twitter:image" content="https://postmatchplots.github.io/social/{SLUG}.png">
<script type="application/ld+json">{jsonld}</script>
<link rel="stylesheet" href="site.css">
<style>#time .row{{grid-template-columns:8.5em minmax(0,1fr) 3.4em}}#att .row{{grid-template-columns:8.5em minmax(0,1fr) 6.6em}}#att .v{{white-space:nowrap}}@media(max-width:600px){{#time .row{{grid-template-columns:7em minmax(0,1fr) 3em}}#att .row{{grid-template-columns:6.6em minmax(0,1fr) 6.2em}}}}</style>
</head>
<body>
<header class="top"><div class="wrap">
  <a class="brand" href="index.html"><img src="logo.svg" alt="" width="40" height="40">Post-Match Plots</a>
  <nav><a href="index.html#posts">Posts</a><a href="index.html#guides">Guides</a><a href="index.html#about">About</a><a href="feed.xml">RSS</a></nav>
</div></header>

<main>
<section class="band pitchband"><div class="wrap">
  <p class="small" style="color:#c9d4cd;margin-bottom:10px">Game state &nbsp;/&nbsp; {pubtxt}</p>
  <h1 style="max-width:900px">{html.escape(title)}</h1>
  <p class="stand">Yes, and it's not all bad news. Go a goal down and United become one of the most dangerous attacks in the league. They also become one of the easiest teams to score against. And they spend a lot of time finding that out.</p>
</div></section>

<section class="band" style="padding-top:0"><div class="wrap">
  <div class="figs">{figs_html}</div>
</div></section>

<article class="band" style="padding-top:8px"><div class="wrap">
{secs}
</div></article>

<section class="band" style="background:var(--panel)"><div class="wrap">
  <h2>Read next</h2>
  <div class="series"><a class="card" href="match-arsenal-united-2026-12-20.html"><div class="meta">Match in one chart &nbsp;/&nbsp; Arsenal 3-2 United</div><h3 style="font-size:19px;margin:0">Did United deserve to lose at Arsenal?</h3></a><a class="card" href="united-chances-conceded.html"><div class="meta">United at 11 games &nbsp;/&nbsp; Defending</div><h3 style="font-size:19px;margin:0">Why do United concede so many goals from so few shots?</h3></a><a class="card" href="what-is-xg.html"><div class="meta">Guide</div><h3 style="font-size:19px;margin:0">What is xG?</h3></a></div>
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
  const TM = {json.dumps(time_rows, ensure_ascii=False)};
  PMP.stack(document.getElementById('time'), {{max: 100, parts: [{{n: 'Losing', col: '#e3343a'}}, {{n: 'Drawing', col: '#8a978f'}}, {{n: 'Winning', col: '#c9d4cd'}}],
    rows: TM.map(r => ({{n: r[0], u: U(r[0]), vals: [r[1], r[2], r[3]]}})), f: v => Math.round(v) + '%'}});
  document.querySelectorAll('#time .row').forEach((el, i) => {{ el.querySelector('.v').textContent = Math.round(TM[i][1]) + '%'; el.title = `${{TM[i][0]}}: losing for ${{TM[i][4]}} minutes`; }});
  const AT = {json.dumps(att_rows, ensure_ascii=False)};
  PMP.dumbbell(document.getElementById('att'), {{rows: AT.map(r => ({{n: r[0], a: r[1], b: r[2], u: U(r[0])}})), max: 2.5, hi: true, ticks: [0, 1, 2], fmt: v => v.toFixed(2)}});
  document.querySelectorAll('#att .row:not(.axis)').forEach((el, i) => el.title = `${{AT[i][0]}}: ${{AT[i][1].toFixed(2)}} xG per 90 when level, ${{AT[i][2].toFixed(2)}} when losing (${{AT[i][3]}} shots per 90)`);
  const B = {json.dumps(both_pts, ensure_ascii=False)};
  PMP.scatter(document.getElementById('both'), {{pts: B.map(r => ({{n: r[0], x: r[1], y: r[2], u: U(r[0]), tip: `${{r[1].toFixed(2)}} xG for, ${{r[2].toFixed(2)}} against per 90 when losing (${{r[3]}} minutes)`}})),
    xr: {json.dumps(xr)}, yr: {json.dumps(yr)}, xt: [0.5, 1, 1.5, 2, 2.5].filter(t => t >= {xr[0]} && t <= {xr[1]}), yt: [0.5, 1, 1.5, 2, 2.5].filter(t => t >= {yr[0]} && t <= {yr[1]}),
    xf: v => v.toFixed(1), yf: v => v.toFixed(1), xl: 'xG created per 90 when losing', yl: 'xG conceded per 90',
    avg: {lg['L']['xga']:.2f}, avgLabel: 'average losing side', xavg: {lg['L']['xg']:.2f}, label: {json.dumps(lab, ensure_ascii=False)}}});
}}
</script>
</body>
</html>
'''
    (ROOT / f'{SLUG}.html').write_text(page)
    print(f'wrote {SLUG}.html (publish date {date})')
    for c in checks:
        print(c)


if __name__ == '__main__':
    main()
