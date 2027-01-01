# Post-Match Plots

Football, drawn with data. Live at https://postmatchplots.github.io

A static site on GitHub Pages: plain HTML, CSS, a small charts script and self-hosted fonts. No build step, no trackers, no cookies.

## What's here

**Pages**
- `index.html`: the homepage. The parts between `<!-- name:start -->` and `<!-- name:end -->` markers (lead post, latest posts, match tiles, topics, guides) are filled in automatically.
- `matches.html`, `posts.html`: every match as a scoreboard tile, and every post with topic filters and search. Filled in automatically too.
- `united-*.html`, `bruno-fernandes-decline.html`: the "United at 11 games" series. New posts are more HTML files alongside them.
- `404.html`: the "page not found" page.

**Look and feel**
- `site.css`: all the styling, including the font setup.
- `charts.js`: chart helpers (`PMP.pitch`, `PMP.scatter`, `PMP.rows`, `PMP.diverge`, `PMP.dumbbell`, `PMP.xgrace`, `PMP.shotmap`, `PMP.versus`, `PMP.pizza`).
- `logo.svg`: the logo, also the browser-tab icon. `apple-touch-icon.png` is the iPhone home-screen version.
- `barlow-*.woff2`, `OFL.txt`: the fonts and their licence, hosted here so visitors' browsers never contact Google Fonts.
- `social/`: the 1200x630 preview images shown when a page is shared, one per page, named after it.

**Generated automatically (don't edit by hand)**
- `feed.xml`: the RSS feed.
- `sitemap.xml`: the page list for search engines.
- The homepage, `matches.html` and `posts.html`.
- The menu on every page, and the links onwards at the bottom of every post.

`scripts/update_site.py` rebuilds all of these on every push, run by `.github/workflows/update-site.yml`. It reads each post's `<head>` tags, so those tags are what matter.

**Leave alone**
- `google521f82c2bf5ada73.html`: Google Search Console verification. Delete it and Search Console stops working.
- `robots.txt`: points search engines at the sitemap.

**Scripts**
- `scripts/build_united_series.py`: regenerates the six series pages. Their words and data live in this file, so edit there rather than in the HTML.
- `scripts/pull_match.js` and `scripts/build_match_post.py`: the Match in one chart template (see below).
- `scripts/make_social_cards.py`: makes the preview images (name a card to make just that one). Needs Python with playwright (`pip install playwright && playwright install chromium`). Run it on your own machine.

## Adding a post

1. Copy an existing post page and rename it: lowercase, hyphens, ending `.html`.
2. Change the words and the data arrays in the script at the bottom.
3. Update these `<head>` tags:
   - `og:title` and `og:description`
   - `article:published_time`, the date, like `2026-12-02`
   - `pmp:summary`, the one-line answer shown on the homepage
   - `pmp:topic`, which filter it sits under: `players`, `transfers`, `united`, `league`, `chart-crimes` or `matches`. Leave it out for match posts, transfer posts and chart crimes, which sort themselves
   - `pmp:series` and `pmp:part` if it's part of a series (delete both if not)
   - the canonical link, `og:url`, `og:image` and the structured-data block, all pointing at the new file name
4. Add a line for the page to the list at the top of `scripts/make_social_cards.py`, run it, and check the new image in `social/`.
5. Push (or Add file > Upload files). Within a couple of minutes the homepage list, feed and sitemap update themselves. The Actions tab shows a green tick when it's done.

## Match in one chart (every Monday)

An xG race, a shot map and a player chart for United's latest league game, built from a template.

1. Open the match on fotmob.com and copy its address.
2. Paste the address into `URL` at the top of `scripts/pull_match.js`, run the script in the browser console on any fotmob.com page, and save what it returns as a `.json` file **outside this repo** (raw data never goes on the site).
3. Write a short words file next to it (title as a question, one-line summary, description, the answer up front, a paragraph for each chart, "The answer"). The format is at the top of `scripts/build_match_post.py`.
4. Run `python scripts/build_match_post.py match.json words.json`. It writes the page, adds and makes the share image, and prints checks (score, xG and shot counts against FotMob's own numbers). Fix anything it flags.
5. Open the page to check it, then push. The match gets its own tile on `matches.html` and the homepage, drawn from the page's score line and xG race.

The player chart depends on the result. After a win or draw it's the star performer: United's highest-rated outfielder by FotMob match rating (60+ minutes). After a defeat, "best player in a beaten side" says little, so it's the player whose numbers strayed furthest from his own average, either way (60+ minutes in the game and 900+ league minutes this season, so his own average rests on a proper run of games). The heading says which: "Star performer", "Off his usual game" or "Better than his usual". The build script prints every candidate's swing so you can sanity-check the pick.

How the swing works: for each row, the gap between his match number and his own average (scaled to his minutes), capped at plus or minus 100%, then averaged. Goals are left out, and rows where he averages under 1 a game (under 0.3 for xG and xA) count for less, so 0 dribbles against 0.3 can't decide it.

To choose someone yourself, set `STAR` in `pull_match.js` to their name (heading "Player in focus"), or set `PICK` to `'star'` or `'swing'` to override the result. A `star_title` in the words file replaces the heading. His numbers sit beside his own Premier League average per 90 this season, scaled to his minutes if he came off early. If he's played under 270 league minutes, the average for PL players in his position (450+ minutes) is used instead and the caption says so.

## Instagram carousels

`python scripts/make_carousel.py <post>.html` turns a post into 1080x1350 slides in `carousel/<post>/`, plus `caption.txt` to paste in. Everything comes from the post itself, in the order that works best on Instagram: the question as the hook, the big numbers (or first chart) on slide 2, a chart on slide 3, the rest of the sections, the answer near the end, then "Full post: link in bio" with a follow line. It aims for 8 to 10 slides, never pads, and says so if a post comes up short. Needs playwright, same as make_social_cards.py. The `carousel/` folder is gitignored, so slides never end up on the site.

## Instagram reels

`python scripts/make_reel.py <post>.html --chart <id>` turns one chart into a 14-second 1080x1920 Reel in `reel/<post>-<id>/`: `reel.mp4`, `cover.png` (use it as the Reel cover) and `caption.txt`. The question shows first over empty axes, then the chart builds itself: scatter dots drop in left to right, pause on "Where's <player>?", and the red dot lands last; bar charts grow row by row. It ends on the section heading as the payoff, then "Full post: link in bio". Optional `--hook`, `--payoff` and `--sub` override the text. Rendered frame by frame from the real page, so it always matches the site. Needs playwright and ffmpeg. `reel/` is gitignored. Add music in Instagram itself.

## House rules

- Everything here, history included, is public. Deleting a file later doesn't remove it from history.
- No passwords, API keys or raw data exports. Charts only.
- Keep personal details out.
- Credit "Data: FotMob / Opta" on every chart. No club badges or player photos.
- Visitor stats, if ever added, must be cookie-free (GoatCounter or Plausible), so there's no cookie banner.

Data: FotMob / Opta.
