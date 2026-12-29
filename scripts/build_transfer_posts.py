"""Builds the three January 2027 transfer posts. The words and numbers live in this file (as published, data to
27 December 2026), so a refresh is: run scripts/pull_transfer_scores.js, change every number and any sentence it makes
untrue here, rebuild, then remake the card.

    python scripts/build_transfer_posts.py cb|st|lb
    python scripts/make_social_cards.py <slug>
"""
import json,re,sys,os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
which=sys.argv[1]
fg=lambda n,l,r='':f'<div class="fg"><div class="num{r}">{n}</div><div class="lab">{l}</div></div>'
sec=lambda h,*p:'<div class="sec read">\n'+(f'  <h2>{h}</h2>\n' if h else '')+''.join(f'  <p>{x}</p>\n' for x in p)+'</div>\n'
def rows(id,h,cap): return f'<div class="chart">\n  <h3>{h}</h3>\n  <div class="rows" id="{id}"></div>\n  <p class="cap">{cap}</p>\n</div>\n'
def table(h,heads,body,cap):
    return f'<div class="chart">\n  <h3>{h}</h3>\n  <div style="overflow-x:auto"><table><thead><tr><th></th>'+''.join(f'<th>{x}</th>' for x in heads)+'</tr></thead><tbody>'+''.join(f'<tr><td>{r[0]}<br><span class="small">{r[1]}</span></td>'+''.join(f'<td>{v}</td>' for v in r[2:])+'</tr>' for r in body)+f'</tbody></table></div>\n  <p class="cap">{cap}</p>\n</div>\n'
LG='the Premier League, La Liga, Serie A, the Bundesliga and Ligue 1'
RULE='30 or younger, valued at €50m or less by FotMob, and with 800+ league minutes this season, about nine full games'
PCT='<a href="what-are-percentiles.html">How percentiles work</a>.'
def made(extra): return f'''<div class="sec read">
  <h3>How this was made</h3>
  <p class="small">Data from FotMob (Opta), league games only, up to 27 December 2026 (17 Premier League games each), pulled on 29 December. {extra} Each player is ranked only against players in his own league, because the leagues aren't equally hard. That also means a high score in Serie A or Ligue 1 is no promise of the same in England. Every measure counts equally. Half a season is a small sample, and a player's numbers depend on the team around him. Ages and values are FotMob's. We haven't factored in fees, wages, or whether anyone wants to sell: this is who fits, not who's available.</p>
</div>
'''
TEAMQ={'Man Utd':(29.72,210),'Chelsea':(24.99,204),'Brighton':(21.53,180),'Man City':(20.44,171),'Fulham':(28.79,241),'Ipswich':(32.59,278),'Crystal Palace':(34.69,307),'Bournemouth':(19.98,181),"Nott'm Forest":(21.73,197),'Sunderland':(26.44,248),'Everton':(27.73,266),'Aston Villa':(24.47,247),'Coventry':(28.54,289),'Newcastle':(24.88,260),'Hull':(26.42,278),'Leeds':(19.89,213),'Brentford':(24.57,266),'Liverpool':(20.64,225),'Tottenham':(17.44,203),'Arsenal':(16.82,201)}
SHOT=[['Crystal Palace',.129],['Man City',.128],['Arsenal',.124],['Leeds',.118],['Bournemouth',.117],['Brentford',.116],['Brighton',.111],['Aston Villa',.108],['Fulham',.105],['Liverpool',.103],['Sunderland',.102],['Chelsea',.102],['Ipswich',.1],["Nott'm Forest",.1],['Everton',.098],['Hull',.095],['Newcastle',.092],['Coventry',.09],['Man Utd',.089],['Tottenham',.088]]
STX=[["Man City",13.4],["Leeds",11.3],["Liverpool",10.7],["Everton",10.1],["Crystal Palace",9.8],["Ipswich",8.8],["Nott'm Forest",8.8],["Aston Villa",8.6],["Sunderland",8.5],["Chelsea",8.3],["Coventry",7.9],["Fulham",7.7],["Arsenal",7.3],["Brentford",7.2],["Bournemouth",7.1],["Newcastle",6.5],["Hull",6.3],["Brighton",5.9],["Tottenham",5.9],["Man Utd",1.8]]
cards={'cb':('who-should-united-sign.html','Who should United sign to stay up?',"Transfers"),'st':('which-striker-should-united-sign.html','Which striker should United sign?',"Transfers"),'lb':('which-left-back-should-united-sign.html','Which left-back should United sign?',"Transfers"),'li':('lisandro-martinez.html','Is Lisandro Martínez too small for the Premier League?','Lisandro'),'cc':('united-chances-conceded.html','Why do United concede so many goals from so few shots?','United at 11 games &nbsp;/&nbsp; Defending'),'ls':('long-shot-table.html','Does anyone make long shots pay?','League-wide'),'pc':('what-are-percentiles.html','What are percentiles?','Guide')}
B={}
B['cb']=dict(slug='who-should-united-sign',date='2026-12-31',day='31 December 2026',title='Who should United sign to stay up?',kick='Centre-back scores out of 100, top five leagues',
 desc="United give up the best chances per shot in the Premier League, so they need a centre-back first. We scored 302 of them across Europe's top five leagues on the things United lack. Calvin Bassey came top.",
 summ='A centre-back first. We scored 302 of them, and Calvin Bassey came top.',
 stand="A centre-back first, then a striker. Everyone can see the hole up front, but the one at the back is costing more. So we scored every regular centre-back in Europe's top five leagues on the things United are missing. The best fit of all 302 plays for Fulham.",
 figs=fg('0.14','xG per shot United concede, the highest in the league',' red')+fg('1st','of 302 centre-backs: Calvin Bassey, with a score of 92 out of 100')+fg('275th','of 302: Lisandro Martínez, with a score of 27',' red')+fg('1.8','xG from United strikers all season. Next lowest: 5.9',' red'),
 body=sec('Yes, they need a striker',"United's recognised strikers have played 425 league minutes between them. That's Joshua Zirkzee, mostly, plus 76 minutes of Benjamin Šeško, who's been out since September. Between them they've had chances worth 1.8 xG. Every other club's strikers are on 5.9 or more.")
 +rows('strikers',"xG from each club's strikers",'Total xG this season for players FotMob lists first as a striker. Matheus Cunha, Bryan Mbeumo and Marcus Rashford have filled in up front but count as attacking midfielders or wingers here.')
 +sec('',"And yet the chances keep coming. Leave out penalties and United have created 28.5 xG, fifth most in the league, just from everyone except a striker. They've only scored 19 from it. A proper number nine would help, but this isn't an attack that can't make chances.")
 +sec("But the back is where it's leaking","United have conceded 35 goals. Only Crystal Palace and Coventry have let in more. The odd bit is that they don't face many shots: 210 without penalties, eighth fewest. It's just that the ones they do give up are brilliant. The average shot against United is worth 0.14 xG, the highest in the league, and the next worst, Chelsea, is at 0.12.")
 +rows('quality','How good is the average shot each team concedes?','xG per shot conceded, penalties and own goals left out. Higher means better chances for the opposition. <a href="what-is-xg.html">What is xG?</a>')
 +sec('',"You might reach for a giant to head everything away. United don't need one: headers against them add up to 2.8 xG, the lowest total in the league. They're fine for tacklers in midfield too, fifth for interceptions and sixth for tackles. What they're short of is a defender who doesn't get beaten on the floor. <a href=\"lisandro-martinez.html\">Lisandro Martínez</a> has won 30% of his ground duels, and he and Leny Yoro are both among the six Premier League centre-backs dribbled past most often.","It would be unfair to pin it all on one man, though. United concede about the same with Martínez on the pitch (1.54 xG per 90) as without him (1.62), and most of the damage comes in settled play, not on the break. Some of this is how the team is set up. A new centre-back helps. He won't fix it on his own.")
 +sec('So we scored all of them',f"We took every centre-back with 450+ league minutes in {LG}. That's 302 players. Each one was ranked against his own league on four things: how often he wins his ground duels, how many he wins per 90, how rarely he's dribbled past, and how many passes he plays through the opposition's lines. That last one is there because it's the best thing Martínez does, and United shouldn't lose it. The score is the average of the four.",f"Then we cut it to players United could plausibly go for: {RULE}. That leaves 146.")
 +rows('score','The eight best fits, and the ones United have','Average percentile across the four measures, within each player\'s own league. 50 is about average. Red: United\'s own regulars. Hendriks is out for a few weeks with a foot injury. '+PCT)
 +sec('Bassey beats the lot',"He isn't just the best on the shortlist. He's first of all 302, ahead of Marc Guéhi and Dean Huijsen, both valued at more than twice as much. He's won 67 ground duels, more than any other Premier League centre-back, he's been dribbled past twice all season, and he's seventh in the league for line-breaking passes. He's also left-footed. He's only average in the air, but we've been over that.","Strahinja Pavlović at Milan is the closest thing to him: also left-footed, 72% of his ground duels won, and good on the ball. If price matters, look at Saúl Coco at Torino or Nathaniel Adjei at Lorient. FotMob values them at about €7m and €2m, and both score just under 80.")
 +table('What they do well',['Ground duels won','Dribbled past per 90','Line-breaking passes per 90','Value'],[('Bassey','Fulham','67%','0.13','16.3','€27m'),('Pavlović','Milan','72%','0.16','10.1','€41m'),('Coco','Torino','66%','0.19','9.3','€7m'),('Adjei','Lorient','71%','0.09','10.1','€2m'),('Martínez','Man Utd','30%','0.91','16.3','€31m')],"Different leagues, so the score above is the fairer comparison. For dribbled past, lower is better.")
 +sec('',"One name to keep an eye on is already at United. Ayden Heaven has won 17 of his 23 ground duels, and on this scoring he'd get 78. But that's 354 minutes, which is far too few to hang a season on.")
 +sec('The answer',"A centre-back who wins his duels on the ground, and the numbers say that's Calvin Bassey. Pavlović is the next best, and Coco is the bargain. After that, a striker, and that one deserves a post of its own.").replace('</p>\n</div>\n','</p>\n  <p class="callout">United make enough chances to stay up. They need to stop giving away better ones.</p>\n</div>\n'),
 made=made("We left out two players because they started the season in another league and FotMob shows those numbers first: Sebastián Cáceres (Celta Vigo) and Vanja Drkušić (Espanyol). Team shot figures come from the shot map of all 170 Premier League matches. Ground duels are total duels minus aerial duels. The with and without figures for Martínez leave out penalties and everything after a red card."),
 js=[('strikers',STX,'v.toFixed(1)',None),('quality',[[k,round(a/b,5)] for k,(a,b) in sorted(TEAMQ.items(),key=lambda z:-z[1][0]/z[1][1])],'v.toFixed(3)',None),('score',[['Bassey',92.3],['Pavlović',90.5],['Coco',79.5],['Adjei',79.5],['McKenzie',78],['Hendriks',77],['Muharemović',75.5],['Sarr',75.3],['Yoro',56.8],['Maguire',49.8],['Martínez',27.3]],'Math.round(v)',['Yoro','Maguire','Martínez'])],
 nxt=['li','cc','pc'])
B['st']=dict(slug='which-striker-should-united-sign',date='2027-01-04',day='4 January 2027',title='Which striker should United sign?',kick='Striker scores out of 100, top five leagues',
 desc="United take more shots than anyone in the Premier League and get some of the worst value from them. We scored 159 strikers across Europe's top five leagues on getting good chances in the box. The pick is a 21-year-old in Santander.",
 summ='We scored 159 of them. The pick is a 21-year-old in Santander.',
 stand="United don't need another player who shoots. They need one who shoots from the right place. So we scored every regular striker in Europe's top five leagues on exactly that. The pick is Yassir Zabiri, who's 21, plays for Racing de Santander, and has 13 league goals without a single penalty among them.",
 figs=fg('319','shots by United without penalties, the most in the league')+fg('0.09','xG per shot, second lowest in the league',' red')+fg('91','Yassir Zabiri&#39;s score out of 100, sixth of 159 strikers')+fg('13','league goals for Zabiri in 1,241 minutes, not counting penalties'),
 body=sec('Lots of shots, not many good ones','We said <a href="who-should-united-sign.html">a centre-back should come first</a>, and a striker second. So which striker? Start with what\'s missing. United have had 319 shots without penalties, more than anyone. They\'re worth 0.09 xG each, and only Tottenham\'s are worse. Just 58% come from inside the box, the lowest share in the league.')
 +rows('shots',"How good is each team's average shot?",'xG per shot, penalties and own goals left out. <a href="what-is-xg.html">What is xG?</a>')
 +sec('',"That's what a team without a number nine looks like. The ball gets near the box, nobody's in it, somebody has a go from 25 yards.")
 +sec('So we scored all of them',f"We took every striker with 450+ league minutes in {LG}: 159 of them. Each one was ranked against his own league on three things: xG per 90, shots from inside the box per 90, and how good his average shot is. No penalties in any of it. The score is the average of the three.","Goals aren't in there on purpose. Finishing goes up and down a lot from one half-season to the next. Getting into good positions is the part that tends to last.",f"Then the same cut as before: {RULE}. That leaves 63.")
 +rows('score','The eight best fits','Average percentile across the three measures, within each player\'s own league. 50 is about average. Red: our pick. '+PCT)
 +sec('Two from La Liga',"Orri Óskarsson at Real Sociedad scores highest. He's 22, and only one number is against him: four goals from chances worth 7.1 xG. Usually that evens out. He's also only played 857 minutes, so there's less to go on.","<strong>Zabiri</strong> is a point behind with nearly 400 more minutes, and his 13 goals are close to what his 11.2 xG says he should have. And he's done it for Racing de Santander, not Real Madrid. He gets 2.8 shots a game inside the box, and he's sixth of all 159, one place above Erling Haaland.")
 +table('What they do well',['Minutes','xG per 90','Box shots per 90','Goals','Value'],[('Óskarsson','Real Sociedad',857,'0.71','2.8',4,'€24m'),('Zabiri','Racing de Santander','1,241','0.81','2.8',13,'€24m'),('Schick','Leverkusen',977,'0.80','3.8',11,'€17m'),('Krstović','Atalanta','1,145','0.62','3.4',11,'€33m'),('Ebnoutalib','Frankfurt',925,'0.69','3.2',8,'€21m'),('Barry','Everton','1,428','0.63','3.1',7,'€46m')],'League games this season, penalties left out of everything.')
 +sec('',"<strong>Patrik Schick</strong> is the safe version: 30 years old, 11 goals, and more shots in the box than anyone else on the list. <strong>Thierno Barry</strong> is the best from the Premier League, if you want someone who won't need time to settle. But he's been playing through a shoulder problem that might need an operation, and he's seven goals from 10.0 xG, so bring some patience.")
 +sec('Who just missed the cut',"Donyell Malen of Roma has the best score of all 159, a daft 98, but FotMob has him at €52.5m, just over the line. Jean-Philippe Mateta would have been third. He's only played 493 minutes for Palace, and that's not enough to trust.")
 +sec('The answer',"Yassir Zabiri. He does the one thing United can't: he turns up in the box and gets good shots away. The risk is obvious. He's 21 and he's never played in the Premier League, and a relegation fight is a rough place to learn it. If that's too much of a gamble, Schick is the grown-up choice.").replace('</p>\n</div>\n','</p>\n  <p class="callout">United have plenty of people who\'ll shoot. They need someone worth passing to instead.</p>\n</div>\n'),
 made=made("We left out five strikers because they started the season in another league and FotMob shows those numbers first: Milutin Osmajić (Genoa), Nick Woltemade (Juventus), Conrad Harder (Strasbourg), Ayase Ueda (Lille) and Troy Parrott (Real Betis). Team figures add up every shot in all 170 Premier League matches. Player xG per 90 is FotMob's own non-penalty figure; shots in the box, goals and xG per shot come from each player's shot map."),
 js=[('shots',SHOT,'v.toFixed(3)',None),('score',[['Óskarsson',92],['Zabiri',90.7],['Schick',88],['Krstović',84.7],['Ebnoutalib',84],['Demirović',84],['Barry',84],['Mikautadze',81.7]],'Math.round(v)',['Zabiri'])],
 nxt=['cb','ls','pc'])
B['lb']=dict(slug='which-left-back-should-united-sign',date='2027-01-07',day='7 January 2027',title='Which left-back should United sign?',kick='Left-back scores out of 100, top five leagues',
 desc="Four players have started on the left of United's defence this season. We scored 112 left-backs across Europe's top five leagues on defending and creating. Maximilian Mittelstädt is the pick, Antonino Gallo is the bargain.",
 summ='Maximilian Mittelstädt is the pick. Antonino Gallo is the bargain.',
 stand="Most left-backs are good at one half of the job. We scored every regular in Europe's top five leagues on both halves, to find the few who can do the lot. The pick is Stuttgart's Maximilian Mittelstädt. The bargain is a man you've probably never heard of, at Lecce.",
 figs=fg('4','different players have started on the left of United&#39;s defence in 17 games',' red')+fg('55th','of 112: Luke Shaw, with a score of 49. Almost exactly average')+fg('82','Maximilian Mittelstädt&#39;s score, fourth of the 112')+fg('€3m','FotMob&#39;s value for Antonino Gallo, who scores 80'),
 body=sec("Who's actually been playing there?","Luke Shaw, when he's been fit. He's started eight of United's 17 league games at left-back. Diogo Dalot, who is right-footed, has done five. Patrick Dorgu has done three, one of them as a wing-back. Lisandro Martínez did one, and that was the 4-0 home defeat to Brentford.")
 +rows('starts',"League starts on the left of United's defence",'Left-back in a back four, or left wing-back in a back five (Dorgu at Liverpool).')
 +sec('','Shaw is 31 and his contract is up in the summer, so United need someone by August at the latest. <a href="who-should-united-sign.html">A centre-back</a> and <a href="which-striker-should-united-sign.html">a striker</a> matter more right now, but this one isn\'t going away.')
 +sec('So we scored all of them',f"We took every left-back and left wing-back with 450+ league minutes in {LG}: 112 of them. Each one was ranked against his own league on four things. Two are defending: ground duels won, and how rarely he's dribbled past. Two are creating: chances created, and expected assists. The score is the average of the four, so you can't get a high one by only doing half the job.",f"Then the same cut as the other two posts: {RULE}. That leaves 62.")
 +rows('score','The eight best fits, and the ones United have','Average percentile across the four measures, within each player\'s own league. 50 is about average. Red: United\'s own, measured against Premier League left-backs. Dimarco is out injured until mid January. '+PCT)
 +sec('The ones who do both',"<strong>Ferdi Kadıoğlu</strong> at Brighton just about comes top. He's won 65% of his ground duels and is almost never dribbled past. But he's right-footed, he's valued at €44m, and most of his score comes from defending.","<strong>Maximilian Mittelstädt</strong> is a point behind and far better going forward: 67% of his ground duels won, 2.8 chances created a game, and near the top of the Bundesliga for both. He can be dribbled past, about as often as the average left-back there. He's 29 and valued at €15m.","Then there's <strong>Antonino Gallo</strong>. He plays for Lecce, he's 26, he's won 71% of his ground duels, and FotMob values him at €3m. Köln's <strong>Borna Sosa</strong> is even cheaper at €2m and nearly as good. There's a jump in level for both, but at those prices you can afford to be wrong.")
 +table('What they do well',['Ground duels won','Dribbled past per 90','Chances per 90','Value'],[('Kadıoğlu','Brighton','65%','0.27','1.5','€44m'),('Mittelstädt','Stuttgart','67%','0.76','2.8','€15m'),('Gallo','Lecce','71%','0.36','1.6','€3m'),('Sosa','Köln','69%','0.60','2.0','€2m'),('Shaw','Man Utd','50%','0.51','0.8','€6m')],'League games this season. Chances created include set pieces. For dribbled past, lower is better.')
 +sec('Or just play Dorgu?',"Look at the red bars again. Patrick Dorgu scores 77 against Premier League left-backs, which would put him right among this lot. He's won 44 of 69 ground duels. The catch is that he's only played 537 minutes and fewer than half of them came from starts at left-back. It's still a good enough hint to give him a proper run there first.")
 +sec('The answer',"Maximilian Mittelstädt if United want one who's ready now, Gallo if they've spent the money elsewhere. And if they've spent all of it, Dorgu. That's the order: this is the third most urgent signing, and the only one of the three where United might already have the answer.").replace('</p>\n</div>\n','</p>\n  <p class="callout">The cheapest left-back United can sign this month is the one they\'ve been playing on the wing.</p>\n</div>\n'),
 made=made("We left out two players because they started the season in another league and FotMob shows those numbers first: David Møller Wolfe (Hamburg) and Oso (Strasbourg). Ground duels are total duels minus aerial duels. Dorgu and Dalot aren't in the 112, because FotMob lists them first in other positions; their scores show where they'd rank among the Premier League's 24 regular left-backs."),
 js=[('starts',[['Shaw',8],['Dalot',5],['Dorgu',3],['Martínez',1]],'v',['Shaw','Dalot','Dorgu','Martínez']),('score',[['Kadıoğlu',83.3],['Mittelstädt',81.8],['Gallo',80.3],['Sosa',79.3],['Dorgu',77],['Kouassi',76.8],['Dimarco',72],['Gómez',71.5],['Valera',70.5],['Dalot',61.5],['Shaw',49.3]],'Math.round(v)',['Dorgu','Dalot','Shaw'])],
 nxt=['cb','st','pc'])
b=B[which]; base=open('lisandro-martinez.html').read()
s=base.replace('lisandro-martinez',b['slug']).replace('Is Lisandro Martínez too small for the Premier League?',b['title']).replace('2026-12-10',b['date'])
old=re.search(r'<meta name="description" content="(.*?)">',base).group(1); s=s.replace(old,b['desc'])
s=re.sub(r'(<meta name="pmp:summary" content=").*?"',lambda m:m.group(1)+b['summ']+'"',s)
assert '"' not in b['desc']
head=s[:s.index('<main>')]; foot=s[s.index('<footer'):s.index('<script src="charts.js">')]
main=f'''<main>
<section class="band pitchband"><div class="wrap">
  <p class="small" style="color:#c9d4cd;margin-bottom:10px">Transfers &nbsp;/&nbsp; {b['day']}</p>
  <h1 style="max-width:900px">{b['title']}</h1>
  <p class="stand">{b['stand']}</p>
</div></section>

<section class="band" style="padding-top:0"><div class="wrap">
  <div class="figs">{b['figs']}</div>
</div></section>

<article class="band" style="padding-top:8px"><div class="wrap">
{b['body']}{b['made']}</div></article>

<section class="band" style="background:var(--panel)"><div class="wrap">
  <h2>Read next</h2>
  <div class="series">'''+''.join(f'<a class="card" href="{cards[c][0]}"><div class="meta">{cards[c][2]}</div><h3 style="font-size:19px;margin:0">{cards[c][1]}</h3></a>' for c in b['nxt'])+'''</div>
</div></section>
</main>

'''
js='<script src="charts.js"></script>\n<script>\n{\n'
for id,d,f,hot in b['js']:
    mx=', max: 100' if id=='score' else ''
    js+=f"  PMP.rows(document.getElementById('{id}'), {{rows: {json.dumps(d,ensure_ascii=False)}.map(r => ({{n: r[0], v: r[1], u: {json.dumps(hot or ['Man Utd'],ensure_ascii=False)}.includes(r[0])}})), f: v => {f}{mx}}});\n"
js+='}\n</script>\n</body>\n</html>\n'
out=head+main+foot+js
assert '—' not in out and '–' not in out and 'eportedly' not in out
open(b['slug']+'.html','w').write(out)
c=open('scripts/make_social_cards.py').read()
c=re.sub(r'<<<<<<<.*?\n|=======\n|>>>>>>>.*?\n','',c)
c=re.sub(r'\n\("(?:who-should-united-sign|which-striker-should-united-sign|should-united-sign-a-left-back|which-left-back-should-united-sign)".*?\)(,|\])(?=\n)','',c)
i=c.index('\nasync def main'); h=c[:i].rstrip().rstrip(',').rstrip(']').rstrip()
order=['cb','st','lb'][:['cb','st','lb'].index(which)+1]
for k in order: h+=f',\n("{B[k]["slug"]}","{B[k]["slug"]}.html","#score","{B[k]["title"]}","{B[k]["kick"]}")'
c=h+']'+c[i:]
if '"#score"' not in c.split('w = 680')[1].split('\n')[0]: c=c.replace('"#duels") else','"#duels","#score") else')
open('scripts/make_social_cards.py','w').write(c)
