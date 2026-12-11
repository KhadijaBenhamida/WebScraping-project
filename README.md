# Hidden API Finder

**Before you scrape a page, find out the cheapest legal way to do it, and get the code.**

Give it a **URL** and a **needle** (a value you can see on the page: a price, a title). It checks that the site
allows automated access, then tries the sources from cheapest to most expensive, stops at the first one that works,
and hands you a **ready-to-run Python script** for it.

```text
$ apifinder https://shop.example/product/42 --needle 1499 --browser

# Triage: Layer 3: hidden API
- Verdict: A hidden API returns the value: call it directly with requests. No browser needed.
- Hidden API: GET https://shop.example/api/product/42
- Headers needed: X-Requested-With
- Speed: browser 5.9 s, direct call 0.01 s (about 1000x faster)

## Ready-to-run Python (requests)
  ... a complete script that prints the price ...
```

## Why it exists

Most scraping projects start a browser (slow, heavy, fragile) for pages that never needed one. The page you see is
often fed by a small JSON API, or the data is already inside the HTML. This tool answers one question in seconds:
*what is the lightest, most polite way to get this value?*

| Layer | Where the value is | What you get |
|---|---|---|
| L0 | Gate: `robots.txt` must allow the URL | stop if refused (nothing is downloaded) |
| L1 | In the raw HTML | `requests` + BeautifulSoup, **with a CSS selector checked against the page** |
| L2 | In embedded data (JSON-LD, `__NEXT_DATA__`, `window.X = {...}`) | the JSON path and a script that reads it |
| `api_direct` | The URL is itself a JSON API | the JSON path, the paging parameters, a script and a `curl` line |
| L3 | In a hidden API the page calls (browser network log) | the endpoint, the **minimal headers**, speed-up, script, `curl` |
| L3_post | Same, but the API is a POST call | the script, **never sent** by the tool (POST can change data) |
| L4 | Only after JavaScript runs | a real browser is needed (the last resort) |
| stop signals | `refused` (robots.txt), `blocked` (bot-protection page), `api_forbidden` | the tool stops, it never bypasses |

## Install

Python 3.11+. Chrome or Edge is needed only for `--browser`.

```powershell
git clone https://github.com/KhadijaBenhamida/WebScraping-project
cd WebScraping-project
python -m venv .venv
.venv\Scripts\activate
pip install -e .
apifinder --version
```

(`python -m finder ...` works too, without installing the command.)

## Use

```powershell
apifinder https://books.toscrape.com/ --needle "A Light in the Attic"      # one page
apifinder https://quotes.toscrape.com/scroll --needle "process of our thinking" --browser
apifinder https://www.scrapethissite.com/pages/ajax-javascript/ --needle Spotlight --click ".year-link"
apifinder https://api.github.com/repos/psf/requests/releases/latest --needle tag_name --match key
apifinder https://en.wikipedia.org/wiki/Python_(programming_language) --needle "Guido van Rossum" --check-terms
apifinder https://www.nytimes.com/ --needle Trump --doors                   # captcha wall -> official RSS feed
apifinder URL --needle 1499 --json                                          # for programs
apifinder --batch pages.csv --out results.json                              # many pages
```

Or use the web interface: `python -m demo.ui` (prints its address): one page with every option, example buttons for real sites and a local
L4 test page, a six-step ladder and a compliance receipt after every run.

`pages.csv` (header required; optional columns: `browser` = 1, `match` = key, `click` = selectors separated by `|`):

```csv
url,needle,browser
https://books.toscrape.com/,A Light in the Attic,
https://quotes.toscrape.com/scroll,process of our thinking,1
```

Output can be `.json` (everything, including the scripts), `.csv` (one line per page, opens in Excel) or `.md`.

Good citizen options: `--contact you@example.org` (or the `APIFINDER_CONTACT` variable) writes your contact into the
User-Agent so a site owner can reach you; `--delay` (never below 1 s), `--timeout`, `--max-requests`.

Exit code: `0` a way was found, `2` stopped on purpose (robots.txt, bot wall, forbidden API), `3` not found or error,
`64` bad arguments.

## What it will never do (by design, not by lack of time)

- Fetch anything before `robots.txt` allows it, on **every** redirect hop and for the hidden API's own host too.
  If `robots.txt` cannot be read, it refuses.
- Solve or bypass a captcha / Cloudflare / bot-protection page. It recognises one and **stops**.
- Copy cookies, tokens or `Authorization` headers into a replay or a script. Only the headers the API was
  *proven* to need are kept.
- Send POST/PUT/DELETE requests, log in, fill or submit a form, or click anything that buys, signs in or deletes.
- Hide behind a browser User-Agent. The User-Agent is honest, in the browser too.
- Hammer a site: pause between requests, `Crawl-delay` honoured, one retry at most after a timeout/503, a request
  budget per page, a limit of 200 pages per batch, `robots.txt` read once per site and per run.

The terms of use are read only on request (`--check-terms`) and quoted, never interpreted: a person decides. Without the flag the tool warns every time that they were not reviewed.

## Limits that were solved (and what is left)

| Limit | How it is solved, legally | What stays out of scope on purpose |
|---|---|---|
| Value behind a click | `--click ".year-link"`: read-only clicks you name, max 3. Buying, signing in, deleting, submitting forms and navigating away are refused | Anything that changes data, fills a form, or needs a series of steps |
| Value behind a login | Recognised as `login_wall` and reported. Use the site's official API with your own key | Logging in. The tool never handles passwords, cookies or sessions |
| Field names, not values | `--match key` | Regular expressions |
| Prices stored in cents | Found automatically for decimal needles (`24.90` finds `2490`), with a warning | Currencies converted for you |
| Terms of use | `--check-terms` reads them (if robots.txt allows) and quotes the sentences about automated access | Legal advice: a person decides |
| Only tested with Edge | CI runs real-browser tests with Chrome (Linux, Windows) and Edge (Windows) | Firefox (no network log through Selenium) |
| A site says no (robots.txt, bot wall) | `--doors`: the wall is left alone; the tool reads the publisher's own RSS feed if robots.txt allows it, and lists official API pages (key of yours needed) | Solving captchas, proxies, disguises, using keys it was not given |
| Mostly sandbox evidence | The live campaign mixes sandboxes with 100+ real production sites and reports both separately | Sites that refuse: the tool stops, that is the point |

Still true: WebSocket / EventSource traffic is not looked at; a value that is the result of a calculation in the
page is `L4`; matching is on text you can see (or a field name you give), not on meaning.

## Develop

```powershell
pip install -e ".[dev]"
python -m pytest                      # offline, fast
$env:RUN_BROWSER_TESTS = "1"; python -m pytest    # also drives a real browser against the local shop
python -m demo.ui                     # visual page at http://127.0.0.1:8900
docker compose up --build             # the same in a container, http://127.0.0.1:8900
python -m benchmark.live_test         # the live campaign on real sites (be polite: read the file first)
python -m benchmark.analyse           # what the campaign says: benchmark/analysis.md and analysis.svg (no request)
```

Documentation: [explained from zero (video + text)](docs/EXPLAIN_FROM_ZERO.md), [code walkthrough](docs/CODE_WALKTHROUGH.md),
[7-minute presentation](docs/PRESENTATION_7MIN.md), [how to test real sites](docs/TESTING_REAL_WEBSITES.md), [audits](docs/AUDITS.md),
[changelog](CHANGELOG.md).

## Layout

| File | Role |
|---|---|
| `finder/legal.py` | robots.txt parser (wildcards, `$`, longest match, Crawl-delay, sitemaps), cache, retry |
| `finder/fetch.py` | safe download: UTF-8 first, redirects followed by hand with a robots check on each hop, one retry |
| `finder/blocks.py` | recognises bot-protection pages |
| `finder/l1_html.py`, `l2_embedded.py` | search the HTML / embedded JSON, selectors and JSON paths |
| `finder/l3_network.py`, `l4_replay.py` | browser network log, replay with `requests` (minimal headers) |
| `finder/triage.py` | the pipeline and the verdict |
| `finder/snippet.py`, `hints.py` | ready-to-run scripts, paging parameters, feeds and sitemaps |
| `finder/batch.py`, `cli.py` | many pages, command line |
| `demo/` | local demo shop and visual page (nothing real is touched) |
| `benchmark/` | offline benchmark and the live campaign |

Licence: MIT (see [LICENSE](LICENSE)). Using the tool on a site does not give you the right to scrape it.
