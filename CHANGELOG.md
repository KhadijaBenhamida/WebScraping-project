# Changelog

## 0.4.5 - watch the browser

- Two new examples, "Watch the browser work", tick **Show the browser window** for you (and open Options so you see it): L3 on the infinite-scroll page, and L4 on the local test page. Before, no example could show the window, the checkbox was hidden and every example reset it.
- The server now knows whether a window can open (`window_possible`, also in `/version`). In Docker there is no screen: the run goes on invisibly and the result carries a warning, instead of Chrome failing to start.

## 0.4.4 - one screen

- The interface is now only the Lab: the guided tour and the scoreboard are removed (nothing else changed). The demo uses the example buttons: infinite scroll (hidden API), a year button (safe click), NYTimes, Google.
  The video in `docs/video` was recorded before this and still shows the tour.

## 0.4.3 - what the scraped data says

- `python -m benchmark.analyse` analyses the live campaign (184 URLs, no new request): how the web delivers its data
  and how often sites refuse robots. It writes `benchmark/analysis.md` and the chart `benchmark/analysis.svg`.
  Findings: 67% of the URLs gave the value with no browser, 29% of real sites and APIs said no, 36 of the 38
  robots.txt refusals cost a single request. Slide 6 of the deck shows it. 4 new tests.
- The Lab keeps one local example, L4 (only a browser can get the value), with a link to its test page; Docker
  publishes the demo shop on 127.0.0.1:8800 so that link opens.

## 0.4.2 - script variables are read as JSON

- Layer 2 now also reads `var`/`let`/`const NAME = {...}` or `[...]` when the value is valid JSON (real example:
  quotes.toscrape.com/js/). The result gets a JSON path (`[0].text`) and a generated script, still without a browser.
  JavaScript-only syntax (unquoted keys) keeps the raw-text search and its regular-expression advice. 5 new tests.

## 0.4.1 - fix, Docker, walkthrough

- **Fix:** the terms reader (`finder/terms.py`) had five invisible backspace characters where the regex word boundary `\b` was meant, so a sentence whose only keyword was scrape, robot or bot was missed. Fixed, with a regression test.
- Calmer interface, `Dockerfile` and `docker-compose.yml` (checked by a CI job), a 7-minute deck, and a line-by-line code walkthrough in `docs/CODE_WALKTHROUGH.md` and `docs/walkthrough/`.

## 0.4.0 - when a site says no, use the door it opens on purpose

- **Official doors** (`--doors`, a checkbox in the interface). After a stop (robots.txt or a bot wall) the tool does NOT
  touch the wall again. It looks for what the publisher offers to programs: its own RSS/Atom feed (a small table of
  known publishers plus conventional addresses), official API pages (listed as "needs a key of yours": the tool never
  registers, never uses a key it was not given) and the sitemaps from robots.txt. Every feed gets its own robots.txt
  check, at most 3 feeds are read, with the usual pause. If the value is in the feed the verdict is `official_feed`
  with a ready-to-run script. Real example: nytimes.com answers robots with a captcha page; its RSS feed is allowed and
  contains the headline. lobste.rs: its feed is forbidden by robots.txt too, so the tool refuses it as well.
- **New interface** (`demo/page.html`): a guided tour of ten scenes for a presentation (arrow keys, one button per scene), a
  lab with every option and example, a scoreboard, a six-step animated ladder, a compliance receipt after every run
  (robots.txt first, honest User-Agent, no login, no captcha solved, no POST), an explanation of WHY the tool stopped
  and copy buttons on the code.
- Clearer message for HTTP 202 (some sites answer it to unknown robots while a bot check runs).

## 0.3.0 - the old limits, solved the legal way

Each former limit now has a conservative, tested answer (and an honest remaining boundary).

| Former limit | Now |
|---|---|
| A value that needs a click is out of reach | `--click SELECTOR` (max 3): the tool clicks what YOU name, read-only. It refuses submit buttons, form fields, links to other pages, and anything that looks like buy / cart / sign in / delete / subscribe (English and French). Tested with a real browser: the buy button is never clicked, nothing is POSTed |
| A value behind a login is out of reach | New `login_wall` verdict (401, redirect to a sign-in page, or a password form instead of the value). The tool NEVER logs in, never takes cookies or passwords |
| Keys are not searched | `--match key`: the needle is a field name (`tag_name`, `tagName` and `Tag Name` are the same key). In value mode the tool now tells you when the word is a field name |
| Prices in cents do not match | A decimal needle (24.90) is also found as whole cents (2490) in APIs, embedded data and hidden APIs, with an explicit warning to check the site really stores cents. Exact matches always win |
| The terms of use are not read | `--check-terms`: finds the terms page, reads it only if robots.txt allows, and quotes the sentences about robots / scraping / automated access (English and French), flagging the ones that forbid it. Not legal advice. A loud warning when the terms appear to forbid automated collection |
| Tested with Edge only | CI now runs the real-browser tests with Chrome on Linux and with Chrome and Edge on Windows. `APIFINDER_BROWSER=chrome\|edge` forces a browser |
| Evidence was mostly sandboxes | The live campaign now reports sandboxes and production sites separately and includes ~50 more real production sites (shops, news, government, universities) |

Also: a value split by inline tags (`$<b>24</b>.<small>90</small>`) is found in L1 (table cells are never glued);
the web interface was rebuilt around all options with example buttons; two servers can no longer bind the same port
on Windows; the interface picks the next free port when an old copy still runs.

## 0.2.0 - from a course project to a usable tool

Added
- Ready-to-run Python script for every useful verdict (L1, L2, API), plus a `curl` line for APIs. The scripts are
  executed in the test-suite and in the live campaign, not only generated.
- L1 gives a CSS selector that was checked against the page (and says how many elements it selects).
- `blocked` verdict: a Cloudflare / captcha / Akamai-style page is recognised (HTTP answer or rendered page) and the
  run stops. The browser is not opened against a wall.
- `L3_post`: a hidden POST API is reported with its script but never sent.
- Paging parameters of an API address, feeds (RSS/Atom/JSON) and robots.txt sitemaps as free hints.
- Batch mode (`--batch file.csv --out results.json|csv|md`).
- Command `apifinder` (pip-installable), `--version`, `--contact`, `--delay`, `--timeout`, `--max-requests`.
- robots.txt is read once per site per session; one polite retry after a timeout / 502 / 503 / 504 (`Retry-After`
  honoured, max 30 s).
- Browser step: eager page load, one scroll to the bottom for lazy lists.
- MIT licence.

Changed
- The User-Agent now carries the version and a contact (`+project URL`, or yours).
- `<title>` counts as page text in L1 (example.com writes its heading with JavaScript).

## 0.1.0
First version: legal gate, L1, L2, L3, L4, benchmark, local demo shop, visual page, CI.
