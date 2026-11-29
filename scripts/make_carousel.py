"""Turns a post page into an Instagram carousel: 1080x1350 (4:5) PNG slides in carousel/<page>/.

Usage:  python scripts/make_carousel.py bruno-fernandes-decline.html [more.html ...]
Needs Python with playwright (pip install playwright && playwright install chromium).

Everything comes from the post itself (no extra writing). Built to what the carousel research says works:
  - 8 to 10 slides is the sweet spot; never more than 10 (engagement falls off after that).
  - Slide 1 is the hook: the question, big, with "Swipe for the answer".
  - Slide 2 is often the first thing people see (Instagram re-shows carousels from slide 2),
    so it's the strongest visual: the big-numbers grid if the post has one, else the first chart.
  - People drop off around slide 3, so slide 3 is a chart too when the post has one.
  - The answer comes near the end, as the payoff for swiping; then "link in bio" plus a follow line.
  - Text slides stay short; a section of bold one-liners becomes a numbered list.
  - Short, wide charts are re-drawn narrower so they fill the slide instead of sitting in a thin strip.

Order: cover, big visual, the post's sections in order (first chart pulled up to slide 3 if needed),
the short answer only if it's needed to reach 8, the answer, link in bio. If there are more than 10,
text slides are dropped (charts never are). It prints a note if a post can't reach 8 without padding.

Also writes caption.txt: question as the first line, short answer, a comment prompt, link-in-bio line,
credit, and at most 5 hashtags (Instagram's cap). carousel/ is gitignored, so it never goes on the site.
"""
import asyncio, html, json, pathlib, sys
from playwright.async_api import async_playwright

R = pathlib.Path(__file__).resolve().parent.parent
W, H = 1080, 1350
TAGS = "#manutd #mufc #premierleague #footballdata #dataviz"   # always lower case (Georgia, 29 Nov 2026)

# Pulls the pieces out of a post page, in reading order.
EXTRACT = r"""() => {
  const t = el => el ? el.textContent.replace(/\s+/g,' ').trim() : '';
  const out = {question: t(document.querySelector('h1')),
               kicker: t(document.querySelector('.pitchband .small')).split(' / ')[0],
               stand: t(document.querySelector('.stand')),
               summary: (document.querySelector('meta[name="pmp:summary"]') || {}).content || '',
               figs: [...document.querySelectorAll('.figs .fg')].map(f => ({num: t(f.querySelector('.num')),
                       lab: t(f.querySelector('.lab')), red: f.querySelector('.num.red') !== null})),
               sections: []};
  const article = document.querySelector('article .wrap');
  let cur = null, n = 0;
  const capText = cap => {                         // drop links and hover/tap hints: they mean nothing on a slide
    if (!cap) return '';
    const c = cap.cloneNode(true); c.querySelectorAll('a').forEach(a => a.remove());
    return t(c).split(/(?<=[.!?])\s+/).map(x => x.trim())
      .filter(x => x.replace(/[.!?\s]/g,'') && !/\b(hover|tap|click)\b/i.test(x)).join(' ');
  };
  const mark = el => { el.id = el.id || ('pmpchart' + (n++)); return el.id; };
  for (const el of article.children) {
    if (el.matches('.sec')) {
      const h = el.querySelector('h2'); if (!h) continue;          // skips "How this was made" etc. (h3)
      // a chart inside the section itself: anything with role=img, or a chart container the page draws into
      const fig = el.querySelector('[role=img], .rows[id], .fig, svg[id]');
      // screenshot its card, or the block it sits in when that block has the chart's own small heading
      const box = !fig ? null : (fig.closest('.card') ||
        (fig.parentElement !== el && fig.parentElement.querySelector(':scope > h3') ? fig.parentElement : fig));
      const paras = [...el.querySelectorAll('p')].filter(p => !(box && box.contains(p)) && !p.closest('.card') && !p.matches('.cap, .small'));
      const lead = p => p.firstElementChild && p.firstElementChild.tagName === 'STRONG'
                        && t(p).startsWith(t(p.firstElementChild));
      cur = {title: t(h), paras: paras.map(t), chart: null, cap: '',
             list: paras.length > 1 && paras.every(lead) ? paras.map(p => t(p.firstElementChild)) : null};
      if (box) { cur.chart = mark(box); cur.cap = capText(el.querySelector('.cap')); }
      out.sections.push(cur);
    } else if (el.matches('.chart') && cur && !cur.chart) {
      cur.chart = mark(el); cur.cap = capText(el.querySelector('.cap'));
    }
  }
  return out;
}"""

def page(body, bg="var(--bg)"):
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><link rel="stylesheet" href="file://{R}/site.css">
<style>
body{{margin:0;width:{W}px;height:{H}px;overflow:hidden;background:{bg}}}
.s{{box-sizing:border-box;width:{W}px;height:{H}px;padding:76px 80px 64px;display:flex;flex-direction:column}}
.top{{display:flex;align-items:center;gap:14px;font-family:'Barlow Condensed';font-weight:700;font-size:34px;color:var(--ink)}}
.foot{{display:flex;justify-content:space-between;font-size:24px;color:var(--mute);margin-top:auto;padding-top:28px}}
.kick{{font-size:30px;color:#c9d4cd}}
.big{{font-family:'Barlow Condensed';font-weight:700;line-height:1.0;color:var(--ink);text-wrap:balance;letter-spacing:-.01em}}
.lbl{{font-family:'Barlow Condensed';font-weight:700;font-size:32px;color:var(--red);letter-spacing:.04em;text-transform:uppercase}}
.txt{{font-size:40px;line-height:1.38;color:#d6ddd8;text-wrap:pretty}}
.cap2{{font-size:24px;line-height:1.4;color:var(--mute)}}
</style></head><body>{body}</body></html>"""

def top(): return f'<div class="top"><img src="file://{R}/logo.svg" width="52" height="52">Post-Match Plots</div>'

def foot(i, n, credit=True):
    left = "Data: FotMob / Opta" if credit else ""
    return f'<div class="foot"><span>{left}</span><span>{i} / {n}</span></div>'

def fit(text, sizes):
    """Pick a font size for a block of text by length."""
    for limit, size in sizes:
        if len(text) <= limit: return size
    return sizes[-1][1]

def build(post, charts):
    e = html.escape
    pitch = "repeating-linear-gradient(90deg,var(--pitch) 0 90px,var(--pitch2) 90px 180px)"
    q = post["question"]
    cover = ("cover", page(f"""<div class="s">{top()}
      <div style="margin-top:auto"><div class="kick" style="margin-bottom:22px">{e(post["kicker"])}</div>
      <div class="big" style="font-size:{fit(q,[(40,128),(70,108),(999,92)])}px">{e(q)}</div></div>
      <div class="foot" style="margin-top:56px"><span>Swipe for the answer</span><span style="color:var(--ink);font-size:44px;line-height:.6">&rarr;</span></div></div>""", pitch))
    # the short answer is the post's one-line verdict (pmp:summary), big; falls back to the stand-first's first sentence
    st = post.get("summary") or post["stand"].split(". ")[0].rstrip(".") + "."
    short = ("answer", f"""<div class="s">{top()}
      <div style="margin:auto 0"><div class="lbl" style="margin-bottom:32px">The short answer</div>
      <div class="big" style="font-size:{fit(st,[(40,120),(70,100),(999,84)])}px">{e(st)}</div></div>{{foot}}</div>""")
    numbers = None
    if post["figs"]:
        cells = "".join(f"""<div style="background:var(--bg);padding:34px 32px">
          <div class="big" style="font-size:96px;color:{'var(--red)' if f['red'] else 'var(--ink)'}">{e(f['num'])}</div>
          <div style="font-size:30px;line-height:1.3;color:var(--mute);margin-top:14px">{e(f['lab'])}</div></div>""" for f in post["figs"][:4])
        numbers = ("numbers", f"""<div class="s">{top()}
          <div style="margin:auto 0"><div class="lbl" style="margin-bottom:28px">In numbers</div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:2px;background:var(--rule);border:2px solid var(--rule)">{cells}</div></div>{{foot}}</div>""")
    body, final = [], None          # body: (kind, name, html); final: the post's own "The answer" section
    for i, s in enumerate(post["sections"]):
        if s["title"].lower() == "the answer":
            txt = " ".join(s["paras"])
            final = ("final", f"""<div class="s">{top()}
              <div style="margin:auto 0"><div class="lbl" style="margin-bottom:22px">The answer</div>
              <div class="txt" style="font-size:{fit(txt,[(260,50),(420,44),(600,38),(999,34)])}px;color:var(--ink)">{e(txt)}</div></div>{{foot}}</div>""")
        elif s["chart"]:
            body.append(("chart", f"chart{i}", f"""<div class="s">{top()}
              <div class="big" style="font-size:72px;margin:44px 0 20px">{e(s["title"])}</div>
              <div style="flex:1;min-height:0;display:flex;align-items:center;justify-content:center;background:var(--bg)">
                <img src="file://{charts[s['chart']]}" style="max-width:100%;max-height:100%;object-fit:contain"></div>
              <div class="cap2" style="margin-top:24px">{e(s["cap"])}</div>{{foot}}</div>"""))
        elif s.get("list"):
            items = "".join(f'<li style="margin-bottom:30px;padding-left:44px;position:relative"><span style="position:absolute;left:0;top:0;color:var(--red);font-family:\'Barlow Condensed\';font-weight:700">{k}</span>{e(x)}</li>' for k, x in enumerate(s["list"], 1))
            body.append(("list", f"list{i}", f"""<div class="s">{top()}
              <div style="margin:auto 0"><div class="big" style="font-size:76px;margin-bottom:44px">{e(s["title"])}</div>
              <ol class="txt" style="list-style:none;margin:0;padding:0;font-size:48px;color:var(--ink)">{items}</ol></div>{{foot}}</div>"""))
        else:
            txt = " ".join(s["paras"])
            body.append(("text", f"text{i}", f"""<div class="s">{top()}
              <div style="margin:auto 0"><div class="big" style="font-size:76px;margin-bottom:34px">{e(s["title"])}</div>
              <div class="txt" style="font-size:{fit(txt,[(260,46),(420,40),(600,36),(999,32)])}px">{e(txt)}</div></div>{{foot}}</div>"""))
    end = ("end", f"""<div class="s" style="align-items:center;justify-content:center;text-align:center">
      <img src="file://{R}/logo.svg" width="150" height="150">
      <div class="big" style="font-size:96px;margin-top:44px">Full post: link in bio</div>
      <div class="txt" style="margin-top:26px;color:var(--mute)">Every chart, the method, and the rest of the series</div>
      <div style="font-family:'Barlow Condensed';font-weight:700;font-size:40px;margin-top:70px;color:var(--ink)">Follow for a new chart every Monday and Thursday</div>
      <div style="font-size:28px;color:var(--mute);margin-top:10px">Post-Match Plots &middot; Football, drawn with data.</div></div>""")

    # slide 2: the strongest visual. Numbers grid if there is one, else the first chart.
    charts_ = [b for b in body if b[0] == "chart"]
    lead = []
    if numbers: lead.append(numbers)
    elif charts_: lead.append(charts_[0][1:]); body.remove(charts_[0])
    # slide 3: keep it visual (people drop off here), so pull the first chart up if the next slide is text.
    if body and body[0][0] != "chart":
        firstc = next((b for b in body if b[0] == "chart"), None)
        if firstc: body.remove(firstc); body.insert(0, firstc)
    mid = [b[1:] for b in body]
    closing = [final] if final else [short]
    # never more than 10: drop text slides (last first), never charts
    def total(): return 1 + len(lead) + len(mid) + len(closing) + 1
    while total() > 10:
        drop = next((m for m in reversed(body) if m[0] in ("text", "list")), None)
        if not drop: break
        body.remove(drop); mid = [b[1:] for b in body]
    # aim for at least 8: the short answer is the one honest extra, placed just before the answer
    if total() < 8 and final: closing = [short, final]
    slides = [cover] + lead + mid + closing + [end]
    note = None if 8 <= len(slides) <= 10 else f"{len(slides)} slides, outside the 8-10 sweet spot" + (
        " (the post doesn't have enough charts or sections to fill more without padding)" if len(slides) < 8 else "")
    out = []
    for i, (name, doc) in enumerate(slides, 1):
        if not doc.startswith("<!DOCTYPE"): doc = page(doc.replace("{foot}", foot(i, len(slides), name != "end")))
        out.append((f"{i:02d}-{name}", doc))
    return out, note

async def run(fname):
    slug = fname.removesuffix(".html")
    dest = R / "carousel" / slug; dest.mkdir(parents=True, exist_ok=True)
    for old in dest.glob("*.png"): old.unlink()
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 560, "height": 1400}, device_scale_factor=3)
        await pg.goto(f"file://{R}/{fname}"); await pg.wait_for_timeout(1200)
        await pg.add_style_tag(content=".grow{animation:none!important}.cap{display:none}")
        post = await pg.evaluate(EXTRACT)
        charts = {}
        for s in post["sections"]:
            if s["chart"]:
                path = f"/tmp/carousel_{slug}_{s['chart']}.png"
                el = await pg.query_selector("#" + s["chart"])
                box = await el.bounding_box()
                if box and box["height"] / box["width"] < 0.45:     # short, wide chart: draw its bars and text bigger so it fills the slide
                    cid = s["chart"]
                    tag = await pg.add_style_tag(content=f"#{cid} .bar, #{cid} .row > div[style*=height]{{height:60px!important}} #{cid} .row{{font-size:22px!important;margin:22px 0!important}}")
                    await pg.wait_for_timeout(300)
                    await el.screenshot(path=path)
                    await tag.evaluate("t => t.remove()")
                else:
                    await el.screenshot(path=path)
                charts[s["chart"]] = path
        slide = await b.new_page(viewport={"width": W, "height": H})
        slides, note = build(post, charts)
        for name, doc in slides:
            tmp = pathlib.Path(f"/tmp/carousel_{slug}_{name}.html"); tmp.write_text(doc)
            await slide.goto(f"file://{tmp}"); await slide.wait_for_timeout(400)
            await slide.screenshot(path=str(dest / f"{name}.png"))
        await b.close()
    url = f"https://postmatchplots.github.io/{fname}"
    tags = " ".join(TAGS.lower().split()[:5])              # Instagram allows 5 hashtags; lower case always
    (dest / "caption.txt").write_text(f"{post['question']}\n\n{post['stand']}\n\nAgree, or have I got this wrong? Tell me in the comments.\n\nFull post with every chart: link in bio.\n\nData: FotMob / Opta\n\n{tags}\n")
    print(f"{fname}: {len(list(dest.glob('*.png')))} slides in carousel/{slug}/  (post: {url})" + (f"\n  note: {note}" if note else ""))

if __name__ == "__main__":
    if len(sys.argv) < 2: sys.exit(__doc__)
    for f in sys.argv[1:]: asyncio.run(run(f))
