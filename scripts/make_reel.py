"""Turns one chart from a post into an Instagram Reel: a 1080x1920 MP4 where the chart builds itself.

Usage:  python scripts/make_reel.py kobbie-mainoo.html --chart both
        python scripts/make_reel.py kobbie-mainoo.html --chart pct --payoff "Elite at almost everything"
Options:
  --chart ID     id of the chart on the page (the .fig, .rows or svg element). Required.
  --hook TEXT    the opening line. Default: the post's question (its h1).
  --payoff TEXT  the line the reel lands on. Default: the heading of the section the chart belongs to.
  --sub TEXT     a smaller line under the payoff, e.g. one sentence from the post. Optional.
Needs playwright (same as make_carousel.py) and ffmpeg.

How it works: it opens the real post page, lifts the chosen chart onto a 9:16 stage, lets charts.js redraw it at
that size, then steps a timeline frame by frame (30 fps) and pipes the screenshots into ffmpeg. Frame by frame
means every reel is identical and smooth, however slow the machine is.

The shape of every reel (around 14 seconds, short enough that people rewatch it):
  0s     the question and the empty axes, so the very first frame already says what this is
  2s     the chart builds: scatter dots drop in left to right, bars grow top to bottom
  ~6s    scatters pause on "Where's <player>?" so people guess, then the red dot lands with a pulse
  ~9.5s  the payoff line, then "Full post: link in bio" for the last two seconds
Kept inside Instagram's safe zone: nothing important in the bottom fifth (caption) or behind the right-hand buttons,
and the key content sits in the middle 4:5 so the profile-grid crop still reads.

Writes reel/<post>-<chart>/reel.mp4, cover.png (the finished chart, for the Reel cover) and caption.txt.
reel/ is gitignored, so none of it goes on the site. Add music in Instagram itself, quietly.
"""
import argparse, asyncio, html, pathlib, subprocess
from playwright.async_api import async_playwright

R = pathlib.Path(__file__).resolve().parent.parent
W, H, SCALE, FPS = 540, 960, 2, 30          # drawn at 540x960 CSS px, saved at 1080x1920
TAGS = "#manutd #mufc #premierleague #footballdata #dataviz"   # always lower case, max 5

STAGE_CSS = """
#reel{position:fixed;inset:0;z-index:99999;background:var(--bg);overflow:hidden}
#reel .top{position:absolute;left:24px;top:66px;display:flex;align-items:center;gap:8px;
  font-family:'Barlow Condensed';font-weight:700;font-size:20px;color:var(--ink)}
#reel .hook{position:absolute;left:24px;right:64px;top:110px;font-family:'Barlow Condensed';font-weight:700;
  line-height:1.02;color:var(--ink);text-wrap:balance;letter-spacing:-.01em}
#reel .box{position:absolute;left:8px;width:480px;top:232px;height:470px}
#reel svg text{font-size:16px}
#reel svg .tick{font-size:14px}
#reel .box .row{font-size:inherit}
#reel .box .rows{font-size:17px}
#reel .box .fig{min-height:0;height:100%}
#reel .box .rows{padding:0 6px}
#reel .rk{position:absolute;left:24px;right:64px;top:204px;margin:0;font-size:13px;gap:12px}
#reel .credit{position:absolute;left:24px;top:708px;font-size:12px;color:var(--mute)}
#reel .say{position:absolute;left:24px;right:64px;top:730px;opacity:0}
#reel .say .p{font-family:'Barlow Condensed';font-weight:700;font-size:36px;line-height:1.02;color:var(--ink);text-wrap:balance}
#reel .say .p.red{color:var(--red)}
#reel .say .s{font-size:17px;line-height:1.35;color:#c9d4cd;margin-top:8px;text-wrap:pretty}
#reel .end{position:absolute;inset:0;background:rgba(11,15,13,.93);opacity:0;display:flex;flex-direction:column;
  justify-content:center;padding:0 40px 120px;gap:14px}
#reel .end .p{font-family:'Barlow Condensed';font-weight:700;font-size:52px;line-height:1;color:var(--ink)}
#reel .end .s{font-size:19px;color:#c9d4cd;line-height:1.4}
.grow{animation:none!important}
"""

# Builds the stage, moves the chart onto it and installs window.reelAt(t), which draws the frame at t seconds.
SETUP = r"""async ([cid, hook, payoff, sub, logo, CSS]) => {
  const st = document.createElement('style'); st.textContent = CSS; document.head.appendChild(st);
  const el = document.getElementById(cid);
  if (!el) throw new Error('No chart with id ' + cid);
  const chart = el.tagName.toLowerCase() === 'svg' ? el.parentElement : el;
  const q = document.querySelector('h1').textContent.replace(/\s+/g, ' ').trim();
  // the section this chart belongs to: the .sec it sits in, else the nearest .sec before its block
  let sec = chart.closest('.sec'), blk = chart.closest('.chart') || chart;
  if (!sec) { let p = blk.previousElementSibling; while (p && !p.matches('.sec')) p = p.previousElementSibling; sec = p; }
  const h2 = sec && sec.querySelector('h2') ? sec.querySelector('h2').textContent.trim() : '';
  const esc = s => s.replace(/[&<>]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
  hook = hook || q; payoff = payoff || h2;
  const stage = document.createElement('div'); stage.id = 'reel';
  const hs = hook.length <= 34 ? 50 : hook.length <= 60 ? 42 : 36;
  stage.innerHTML = `<div class="top"><img src="${logo}" width="30" height="30">Post-Match Plots</div>
    <div class="hook" style="font-size:${hs}px">${esc(hook)}</div><div class="box"></div>
    <div class="credit">Data: FotMob / Opta</div>
    <div class="say" id="ask"><div class="p red"></div></div>
    <div class="say" id="pay"><div class="p">${esc(payoff)}</div>${sub ? `<div class="s">${esc(sub)}</div>` : ''}</div>
    <div class="end"><div class="p">Full post:<br>link in bio</div>
      <div class="s">Follow @postmatchplots for a new chart every Monday and Thursday</div></div>`;
  document.body.appendChild(stage);
  // dumbbells: the chart's own key goes just under the hook, so viewers know which dot is which season
  const key = !chart.querySelector('.row.db') ? null : blk.querySelector('.key') || (blk.previousElementSibling && blk.previousElementSibling.matches('.key') ? blk.previousElementSibling : null);
  if (key) { const k = key.cloneNode(true); k.removeAttribute('style'); k.className = 'key rk'; stage.appendChild(k); }
  stage.querySelector('.box').appendChild(chart);
  const rk = stage.querySelector('.rk'), hk = stage.querySelector('.hook');
  if (rk) {   // tuck the key under the hook, and nudge the chart down if it needs the room
    const bx = stage.querySelector('.box');
    rk.style.top = (hk.getBoundingClientRect().bottom + 6) + 'px';
    const over = rk.getBoundingClientRect().bottom + 8 - bx.getBoundingClientRect().top;
    if (over > 0) { bx.style.top = (bx.offsetTop + over) + 'px'; bx.style.height = (bx.clientHeight - over) + 'px'; }
  }
  await new Promise(r => setTimeout(r, 700));             // charts.js redraws on resize; let it settle
  window.scrollTo(0, 0);

  const ease = p => 1 - Math.pow(1 - Math.min(Math.max(p, 0), 1), 3);
  const back = p => { p = Math.min(Math.max(p, 0), 1); const c = 1.9; return 1 + (c + 1) * Math.pow(p - 1, 3) + c * Math.pow(p - 1, 2); };
  const fade = (node, t, a, d = .35) => { node.style.opacity = ease((t - a) / d); };
  const ask = stage.querySelector('#ask'), pay = stage.querySelector('#pay'), end = stage.querySelector('.end');
  const svg = chart.querySelector('svg');
  const dots = svg ? [...svg.querySelectorAll('circle')] : [];
  let draw, T;

  if (dots.length > 3) {                                    // ---- scatter
    const RED = '#e3343a';
    const hi = dots.filter(c => c.getAttribute('fill') === RED);
    const rest = dots.filter(c => !hi.includes(c));
    const kids = [...svg.children], last = kids.indexOf(dots[dots.length - 1]);
    const labels = kids.slice(last + 1).filter(n => n.tagName === 'text');
    const hiLab = labels.filter(n => /font-weight:600/.test(n.getAttribute('style') || ''));
    const otherLab = labels.filter(n => !hiLab.includes(n));
    const avg = svg.querySelector('line[stroke-dasharray]');
    const avgLab = avg && avg.nextElementSibling && avg.nextElementSibling.tagName === 'text' ? avg.nextElementSibling : null;
    const name = hiLab.length ? hiLab[0].textContent : '';
    ask.querySelector('.p').textContent = name ? `Where's ${name}?` : 'Spot the outlier';
    const base = c => ({c, cx: +c.getAttribute('cx'), cy: +c.getAttribute('cy'), r: +c.getAttribute('r')});
    const R0 = rest.map(base), H0 = hi.map(base);
    const xs = R0.map(d => d.cx).sort((a, b) => a - b), xmin = xs[0], xmax = xs[xs.length - 1] || xmin + 1;
    R0.forEach((d, i) => { d.at = 1.9 + (d.cx - xmin) / (xmax - xmin) * 3.0 + ((i * 7919) % 13) / 13 * 0.35; });
    const ring = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
    ring.setAttribute('fill', 'none'); ring.setAttribute('stroke', RED); ring.setAttribute('stroke-width', '3');
    svg.appendChild(ring);
    const ax1 = avg ? +avg.getAttribute('x1') : 0, ax2 = avg ? +avg.getAttribute('x2') : 0;
    const tLand = 7.6;
    T = 14.5;
    draw = t => {
      R0.forEach(d => { const p = (t - d.at) / .45; d.c.setAttribute('r', Math.max(0, d.r * back(p)));
        d.c.setAttribute('cy', d.cy - 30 * (1 - ease(p))); d.c.style.opacity = p > 0 ? 1 : 0; });
      if (avg) { avg.setAttribute('x2', ax1 + (ax2 - ax1) * ease((t - 5.4) / .7)); avg.style.opacity = t > 5.4 ? 1 : 0; }
      if (avgLab) fade(avgLab, t, 5.9);
      H0.forEach(d => { const p = (t - tLand) / .5; d.c.setAttribute('r', Math.max(0, d.r * 1.25 * back(p)));
        d.c.setAttribute('cy', d.cy - 70 * (1 - ease(p))); d.c.style.opacity = p > 0 ? 1 : 0; });
      const rp = (t - tLand - .35) / .9, h = H0[0];
      if (h && rp > 0 && rp < 1) { ring.setAttribute('cx', h.cx); ring.setAttribute('cy', h.cy);
        ring.setAttribute('r', h.r + 34 * ease(rp)); ring.style.opacity = 1 - rp; } else ring.style.opacity = 0;
      hiLab.forEach(n => fade(n, t, tLand + .4));
      otherLab.forEach((n, i) => fade(n, t, 8.7 + i * .18));
      ask.style.opacity = ease((t - 6.1) / .3) * (1 - ease((t - 9.3) / .3));
      pay.style.opacity = ease((t - 9.6) / .4);
      end.style.opacity = ease((t - 12.6) / .4);
    };
  } else {                                                  // ---- bar rows (rows, diverge, dumbbell)
    const rows = [...chart.querySelectorAll('.row')].filter(r => !r.matches('.axis'));
    const bars = rows.map(r => [...r.querySelectorAll('.bar, .seg')].map(b => ({b, w: b.style.width})));
    const vals = rows.map(r => r.querySelector('.v'));
    // dumbbells: last season's hollow dot shows from the start; this season's dot slides out from it
    const dbs = rows.map(r => { const ia = r.querySelector('i.a'), ib = r.querySelector('i.b'), seg = r.querySelector('.seg');
      return r.matches('.db') && ia && ib && seg ? {ib, seg, from: parseFloat(ia.style.left), to: parseFloat(ib.style.left)} : null; });
    if (rows.length > 10) chart.style.fontSize = '15px';   // long lists: smaller rows, then shrink to fit the box
    const boxH = stage.querySelector('.box').clientHeight;
    if (chart.scrollHeight > boxH) chart.style.zoom = boxH / chart.scrollHeight;
    const step = Math.min(.22, 3.6 / Math.max(rows.length, 1));
    T = 14.0;
    draw = t => {
      rows.forEach((r, i) => { const a = 1.8 + i * step, p = ease((t - a) / .6);
        if (dbs[i]) { const {ib, seg, from, to} = dbs[i], x = from + (to - from) * p;
          ib.style.left = x + '%'; ib.style.opacity = p > 0 ? 1 : 0;
          seg.style.left = Math.min(from, x) + '%'; seg.style.width = Math.abs(x - from) + '%'; }
        else bars[i].forEach(({b, w}) => { b.style.width = `calc(${w} * ${p})`; });
        if (vals[i]) vals[i].style.opacity = ease((t - a - .3) / .3); });
      ask.style.opacity = 0;
      pay.style.opacity = ease((t - Math.max(6.5, 2.6 + rows.length * step)) / .4);
      end.style.opacity = ease((t - 12.1) / .4);
    };
  }
  window.reelAt = draw;
  return {T, hook, payoff, question: q, summary: (document.querySelector('meta[name="pmp:summary"]') || {}).content || ''};
}"""

async def run(a):
    slug = a.post.removesuffix(".html")
    dest = R / "reel" / f"{slug}-{a.chart}"; dest.mkdir(parents=True, exist_ok=True)
    out = dest / "reel.mp4"
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": W, "height": H}, device_scale_factor=SCALE)
        await pg.goto(f"file://{R}/{a.post}"); await pg.wait_for_timeout(800)
        info = await pg.evaluate(SETUP, [a.chart, a.hook or "", a.payoff or "", a.sub or "", f"file://{R}/logo.svg", STAGE_CSS])
        await pg.evaluate("document.fonts.ready")
        frames = round(info["T"] * FPS)
        ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-i", "-",
                               "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                               "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
        for f in range(frames):
            await pg.evaluate(f"window.reelAt({f / FPS})")
            ff.stdin.write(await pg.screenshot(type="png"))
        ff.stdin.close(); ff.wait()
        await pg.evaluate("window.reelAt(11.8)")          # cover: the finished chart with its payoff, before the end card
        await pg.screenshot(path=str(dest / "cover.png"))
        await b.close()
    lines = [info["question"], "", info["payoff"] + (("" if info["payoff"].rstrip()[-1:] in ".?!" else ".") + f" {a.sub}" if a.sub else ""),
             "", "Agree, or have I got this wrong? Tell me in the comments.", "",
             "Full post with every chart: link in bio.", "", "Data: FotMob / Opta", "", " ".join(TAGS.lower().split()[:5])]
    (dest / "caption.txt").write_text("\n".join(lines) + "\n")
    print(f"{a.post} #{a.chart}: {info['T']:.1f}s reel in reel/{dest.name}/ (reel.mp4, cover.png, caption.txt)")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("post"); ap.add_argument("--chart", required=True)
    ap.add_argument("--hook"); ap.add_argument("--payoff"); ap.add_argument("--sub")
    asyncio.run(run(ap.parse_args()))
