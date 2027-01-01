"""Rebuilds feed.xml, sitemap.xml, the homepage, posts.html, matches.html and the site menu from the post pages.

Run automatically by .github/workflows/update-site.yml on every push.
A page counts as a post if it has <meta property="og:type" content="article">.
Each post should also carry these tags in its <head>:
  <meta property="og:title" content="The question the post answers">
  <meta property="og:description" content="Longer description for feeds and sharing">
  <meta property="article:published_time" content="2026-11-25">
  <meta name="pmp:series" content="Series name">   (optional)
  <meta name="pmp:part" content="1">                (optional, order within the series)
  <meta name="pmp:series-order" content="newest">  (optional, list the series newest part first)
  <meta name="pmp:summary" content="One-line answer for the homepage list">
  <meta name="pmp:topic" content="players">         (optional, one of the keys in TOPICS below)

Without pmp:topic the topic is worked out: Match in one chart -> matches, Chart crimes -> chart-crimes,
pages whose top line starts "Transfers" -> transfers, anything else -> united.
Pictures on the cards are the chart half of social/<page>.png. Match tiles draw their xG race from the
PMP.xgrace data in the match page, and take the score and date from its top line.
Every page also gets the same menu, and a link onwards at the bottom (match pages: the games either side).

Guides (reference pages like "What is xG?") carry <meta name="pmp:kind" content="guide"> and
<meta property="article:modified_time" content="2026-11-27">, plus optional <meta name="pmp:part" content="1"> for their order. They aren't posts: they stay out of the
feed and the post list, go in the sitemap, and are listed between <!-- guides:start --> and
<!-- guides:end --> on the homepage.
"""
import html
import json
import pathlib
import re
from datetime import datetime, timezone
from email.utils import format_datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = "https://postmatchplots.github.io/"
TOPICS = {  # key: (name, "All posts ..." link text)
    "matches": ("Matches", "All matches"),
    "players": ("Players", "All the player posts"),
    "transfers": ("Transfers", "All the transfer posts"),
    "united": ("How United play", "All posts on how United play"),
    "league": ("Around the league", "All posts from around the league"),
    "chart-crimes": ("Chart crimes", "All the chart crimes"),
}


def meta(text, key):
    m = re.search(r'<meta\s+(?:property|name)="' + re.escape(key) + r'"\s+content="([^"]*)"', text)
    return html.unescape(m.group(1)) if m else ""


def top_line(text):
    """The small line above the title, split at its slashes."""
    m = re.search(r'<section class="band pitchband">.*?<p class="small"[^>]*>(.*?)</p>', text, re.S)
    plain = html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).replace("\xa0", " ") if m else ""
    return [s.strip() for s in plain.split(" / ")]


def topic_of(text):
    topic, series = meta(text, "pmp:topic"), meta(text, "pmp:series")
    if topic:
        if topic not in TOPICS:
            raise SystemExit(f"Unknown pmp:topic {topic!r}. Use one of: {', '.join(TOPICS)}")
        return topic
    if series == "Match in one chart":
        return "matches"
    if series == "Chart crimes":
        return "chart-crimes"
    return "transfers" if top_line(text)[0] == "Transfers" else "united"


def load_match(name, text):
    """Score, date, xG and shots for a match tile, or None if the page isn't a match post."""
    if meta(text, "pmp:series") != "Match in one chart":
        return None
    line = top_line(text)
    score = re.fullmatch(r"(.+?) (\d+)-(\d+) (.+)", line[1]) if len(line) > 2 else None
    race = re.search(r"PMP\.xgrace\(document\.getElementById\('race'\), (\{.*\})\);", text)
    xg = re.search(r'>([\d.]+)-([\d.]+)</div><div class="lab">expected goals', text)
    if not (score and race and xg):
        print(f"{name}: couldn't read the score, xG or race, so it has no match tile")
        return None
    home, hg, ag, away = score.groups()
    return {"home": home, "away": away, "hg": int(hg), "ag": int(ag), "xg": xg.groups(),
            "day": datetime.strptime(line[2], "%d %B %Y"), "race": json.loads(race.group(1))}


def load_posts():
    posts = []
    for path in sorted(ROOT.glob("*.html")):
        text = path.read_text(encoding="utf-8")
        if meta(text, "og:type") != "article" or meta(text, "pmp:kind") == "guide":
            continue
        date = meta(text, "article:published_time") or "1970-01-01"
        posts.append({
            "file": path.name,
            "title": meta(text, "og:title"),
            "desc": meta(text, "og:description"),
            "summary": meta(text, "pmp:summary") or meta(text, "og:description"),
            "series": meta(text, "pmp:series"),
            "part": int(meta(text, "pmp:part") or 0),
            "topic": topic_of(text),
            "match": load_match(path.name, text),
            "date": datetime.strptime(date[:10], "%Y-%m-%d").replace(hour=12, tzinfo=timezone.utc),
        })
    # Newest first; within a day, later parts first
    posts.sort(key=lambda p: (p["date"], p["part"]), reverse=True)
    return posts


def load_guides():
    guides = []
    for path in sorted(ROOT.glob("*.html")):
        text = path.read_text(encoding="utf-8")
        if meta(text, "pmp:kind") != "guide":
            continue
        guides.append({
            "file": path.name,
            "title": meta(text, "og:title"),
            "summary": meta(text, "pmp:summary") or meta(text, "og:description"),
            "updated": (meta(text, "article:modified_time") or "")[:10],
            "part": int(meta(text, "pmp:part") or 99),
        })
    return sorted(guides, key=lambda g: (g["part"], g["title"]))


def write_feed(posts):
    e = html.escape
    items = "".join(f"""
  <item>
    <title>{e(p['title'])}</title>
    <link>{BASE}{p['file']}</link>
    <guid isPermaLink="true">{BASE}{p['file']}</guid>
    <pubDate>{format_datetime(p['date'])}</pubDate>
    <description>{e(p['desc'])}</description>
  </item>""" for p in posts)
    built = format_datetime(posts[0]["date"]) if posts else format_datetime(datetime.now(timezone.utc))
    (ROOT / "feed.xml").write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
<channel>
  <title>Post-Match Plots</title>
  <link>{BASE}</link>
  <atom:link href="{BASE}feed.xml" rel="self" type="application/rss+xml"/>
  <description>Football, drawn with data. One question at a time, answered with charts.</description>
  <language>en-gb</language>
  <lastBuildDate>{built}</lastBuildDate>{items}
</channel>
</rss>
""", encoding="utf-8")


def write_sitemap(posts, guides=()):
    newest = posts[0]["date"].strftime("%Y-%m-%d") if posts else ""
    urls = [(BASE, newest), (BASE + "matches.html", newest), (BASE + "posts.html", newest)] + [(BASE + p["file"], p["date"].strftime("%Y-%m-%d")) for p in posts]
    urls += [(BASE + g["file"], g["updated"]) for g in guides]
    body = "".join(f"  <url><loc>{u}</loc>" + (f"<lastmod>{d}</lastmod>" if d else "") + "</url>\n" for u, d in urls)
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + body + "</urlset>\n", encoding="utf-8")


def write_guides(guides):
    e = html.escape
    rows = "".join(
        f'\n    <li><a href="{g["file"]}"><span class="q">{e(g["title"])}</span>'
        f'<span class="a">{e(g["summary"])}</span></a></li>' for g in guides)
    generated = ("<!-- guides:start (generated by scripts/update_site.py, edits here are overwritten) -->\n"
                 f'  <ol class="list">{rows}\n  </ol>\n  <!-- guides:end -->')
    index = ROOT / "index.html"
    text = index.read_text(encoding="utf-8")
    if "<!-- guides:start" not in text:
        return
    index.write_text(re.sub(r"<!-- guides:start.*?<!-- guides:end -->", lambda m: generated, text, flags=re.S), encoding="utf-8")


def day(d, year=True):
    return f"{d.day} {d:%b}" + (f" {d.year}" if year else "")


def card(p, level="h3", eager=False):
    e = html.escape
    extra = f"{p['series']}, part {p['part']}" if p["topic"] == "united" and p["series"] else TOPICS[p["topic"]][0]
    return (f'<a class="pc" href="{p["file"]}" data-topic="{p["topic"]}">'
            f'<span class="shot"><img src="social/{p["file"][:-5]}.png" alt="" width="1200" height="630"{"" if eager else " loading=\"lazy\""}></span>'
            f'<span class="meta">{e(extra)}, {day(p["date"])}</span><{level}>{e(p["title"])}</{level}>'
            f'<span class="a">{e(p["summary"])}</span></a>')


def race_svg(race, top):
    """A small xG race. Every tile shares one scale (top), so the lines can be compared between games."""
    W, H, end = 300, 96, max(race["end"], 90)
    x, y = (lambda m: round(m / end * (W - 12) + 2, 1)), (lambda v: round(H - 6 - v / top * (H - 16), 1))
    out = f'<path class="base" d="M0 {H - 6}H{W}"/><path class="base ht" d="M{x(45)} 4V{H - 6}"/>'
    for t in sorted(race["teams"], key=lambda t: t["u"]):  # United drawn last, on top
        d, v, dots = f"M{x(0)} {y(0)}", 0, ""
        for s in t["shots"]:
            v += s["xg"]
            d += f"H{x(s['m'])}V{y(v)}"
            if s["goal"]:
                dots += f'<circle cx="{x(s["m"])}" cy="{y(v)}" r="4.5"/>'
        out += f'<g class="{"u" if t["u"] else "o"}"><path d="{d}H{x(end)}"/>{dots}</g>'
    return f'<svg class="race" viewBox="0 0 {W} {H}" aria-hidden="true">{out}</svg>'


def tile(p, top, note=""):
    e, m = html.escape, p["match"]
    at_home = m["home"] == "United"
    us, them = (m["hg"], m["ag"]) if at_home else (m["ag"], m["hg"])
    result = "win" if us > them else "defeat" if us < them else "draw"
    rows = "".join(f'<span class="side{" lost" if g < o else ""}"><b>{e(n)}</b><b>{g}</b></span>'
                   for n, g, o in ((m["home"], m["hg"], m["ag"]), (m["away"], m["ag"], m["hg"])))
    label = f'<span class="meta">{note}{day(m["day"], False)}, {"home" if at_home else "away"} {result}</span>'
    return (f'<a class="mt" href="{p["file"]}">{label}{rows}{race_svg(m["race"], top)}'
            f'<span class="xg">xG {m["xg"][0]} to {m["xg"][1]}</span><span class="q">{e(p["title"])}</span></a>')


def fill(text, name, body):
    """Replace what's between <!-- name:start --> and <!-- name:end -->."""
    new, n = re.subn(rf"<!-- {name}:start.*?<!-- {name}:end -->", lambda m:
                     f"<!-- {name}:start (generated by scripts/update_site.py, edits here are overwritten) -->\n{body}\n<!-- {name}:end -->",
                     text, flags=re.S)
    if not n:
        raise SystemExit(f"Missing <!-- {name}:start --> ... <!-- {name}:end --> markers")
    return new


def matches_of(posts):
    ms = sorted((p for p in posts if p["match"]), key=lambda p: p["match"]["day"], reverse=True)
    top = max([sum(s["xg"] for s in t["shots"]) for p in ms for t in p["match"]["race"]["teams"]] + [1])
    return ms, top


def write_homepage(posts):
    path = ROOT / "index.html"
    text = path.read_text(encoding="utf-8")
    ms, top = matches_of(posts)
    text = fill(text, "lead", card(posts[0], "h2", eager=True))
    text = fill(text, "posts", "\n".join(card(p) for p in [p for p in posts[1:] if not p["match"]][:3]))
    text = fill(text, "matches", "\n".join(tile(p, top) for p in ms[:4]))
    blocks = []
    for key, (name, _) in TOPICS.items():
        items = [p for p in posts if p["topic"] == key]
        if items:
            url = "matches.html" if key == "matches" else f"posts.html#{key}"
            blocks.append(f'<a href="{url}"><h3>{name}</h3><span class="n">{len(items)} post{"s" * (len(items) != 1)}</span>'
                          f'<span class="a">Latest: {html.escape(items[0]["title"])}</span></a>')
    path.write_text(fill(text, "topics", "\n".join(blocks)), encoding="utf-8")


def write_lists(posts):
    path = ROOT / "posts.html"
    text = path.read_text(encoding="utf-8")
    used = [k for k in TOPICS if any(p["topic"] == k for p in posts)]
    chips = '<a href="#all" aria-current="true">All</a>' + "".join(f'<a href="#{k}">{TOPICS[k][0]}</a>' for k in used)
    text = fill(text, "chips", chips)
    path.write_text(fill(text, "cards", "\n".join(card(p) for p in posts)), encoding="utf-8")

    path = ROOT / "matches.html"
    ms, top = matches_of(posts)
    months = {}
    for p in ms:
        months.setdefault(f'{p["match"]["day"]:%B %Y}', []).append(p)
    body = "\n".join(f'<h2>{m}</h2>\n<div class="mts">\n' + "\n".join(tile(p, top) for p in items) + "\n</div>"
                     for m, items in months.items())
    path.write_text(fill(path.read_text(encoding="utf-8"), "games", body), encoding="utf-8")


def write_menus(posts):
    """Same menu on every page, and a way onwards at the bottom of every post."""
    by_file = {p["file"]: p for p in posts}
    ms, top = matches_of(posts)
    for path in sorted(ROOT.glob("*.html")):
        old = text = path.read_text(encoding="utf-8")
        root = "/" if path.name == "404.html" else ""
        post = by_file.get(path.name)
        here = ("matches.html" if path.name == "matches.html" or (post and post["match"]) else
                "posts.html" if path.name == "posts.html" or post else
                "index.html#guides" if meta(text, "pmp:kind") == "guide" else "")
        links = [("matches.html", "Matches"), ("posts.html", "Posts"), ("index.html#guides", "Guides"),
                 ("index.html#about", "About"), ("feed.xml", "RSS")]
        menu = "".join(f'<a href="{root}{u}"{" aria-current=" + chr(34) + "true" + chr(34) if u == here else ""}>{n}</a>' for u, n in links)
        text = re.sub(r"<nav>.*?</nav>", lambda m: f"<nav>{menu}</nav>", text, count=1, flags=re.S)
        if post:
            topic = post["topic"]
            url = "matches.html" if topic == "matches" else f"posts.html#{topic}"
            name = "Match in one chart" if topic == "matches" else TOPICS[topic][0]
            if topic in ("matches", "transfers", "chart-crimes"):  # top line starts with the topic: make it a link
                text = re.sub(rf'(<section class="band pitchband">.*?<p class="small"[^>]*>)({name}[^<&]*?)( ?&nbsp;/)',
                              rf'\1<a href="{url}">\2</a>\3', text, count=1, flags=re.S)
            more = f'<p class="onward"><a href="{url}">{TOPICS[topic][1]}</a></p>'
            if post["match"]:
                i = ms.index(post)
                near = [tile(ms[i + 1], top, "Earlier, ")] if i + 1 < len(ms) else []
                near += [tile(ms[i - 1], top, "Later, ")] if i else []
                more = f'<h2>More matches</h2>\n<div class="mts">{"".join(near)}</div>\n{more}'
                text = re.sub(r'<h2>More from Post-Match Plots</h2>\s*<p>.*?</p>',
                              "<!-- onward:start --><!-- onward:end -->", text, count=1, flags=re.S)
            if "<!-- onward:start" not in text:  # end of the last band before </main>
                text = re.sub(r"(\n</div></section>\s*</main>)", r"\n<!-- onward:start --><!-- onward:end -->\1", text, count=1)
            text = fill(text, "onward", more)
        if text != old:
            path.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    posts = load_posts()
    guides = load_guides()
    write_feed(posts)
    write_sitemap(posts, guides)
    write_homepage(posts)
    write_guides(guides)
    write_lists(posts)
    write_menus(posts)
    print(f"Updated the site with {len(posts)} posts and {len(guides)} guides")
