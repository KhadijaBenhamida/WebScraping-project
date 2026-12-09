# Checkpoint: Hidden API Finder

## The idea in one sentence

Give the tool a URL and a value you can see on the page (the *needle*, e.g. a price). It tells you the **cheapest
way to scrape that value**, trying the layers from cheapest to most expensive and stopping at the first that works.

| Layer | Question | Verdict if yes |
|---|---|---|
| L0 | Does `robots.txt` allow this URL? | otherwise **stop** (the page is never downloaded) |
| L1 | Is the needle in the visible HTML? | `requests` + BeautifulSoup |
| L2 | Is it in embedded JSON (JSON-LD, `__NEXT_DATA__`, `window.__STATE__`)? | parse that JSON (the JSON path is given) |
| L3 | Does a call the page makes (XHR/Fetch) return it? | call that hidden API directly |
| L4 | Only visible after JavaScript runs? | a real browser is the last resort |

The browser is opened **only** when L1 and L2 fail (`--browser`), as the course says: cheapest source first.

## What is done

- **Legal gate (L0):** own `robots.txt` parser (wildcards, `# Checkpoint: Hidden API Finder

## The idea in one sentence

Give the tool a URL and a value you can see on the page (the *needle*, e.g. a price). It tells you the **cheapest
way to scrape that value**, trying the layers from cheapest to most expensive and stopping at the first that works.

| Layer | Question | Verdict if yes |
|---|---|---|
| L0 | Does `robots.txt` allow this URL? | otherwise **stop** (the page is never downloaded) |
| L1 | Is the needle in the visible HTML? | `requests` + BeautifulSoup |
| L2 | Is it in embedded JSON (JSON-LD, `__NEXT_DATA__`, `window.__STATE__`)? | parse that JSON (the JSON path is given) |
| L3 | Does a call the page makes (XHR/Fetch) return it? | call that hidden API directly |
| L4 | Only visible after JavaScript runs? | a real browser is the last resort |

The browser is opened **only** when L1 and L2 fail (`--browser`), as the course says: cheapest source first.

## What is done

, longest rule), also applied to the hidden API itself, refuses when it cannot be read, honest User-Agent, allowlist of reviewed sites.
- **Needle matching:** `1499` matches `1,499.00`, `1 499,00 €`, `₹ 1499` but not `14.99`, `14999` or `1499.50`.
- **L1 and L2:** visible text only (scripts excluded), then embedded JSON with the **JSON path** as evidence.
- **L3:** headless Chrome/Edge, Chrome DevTools Protocol network log, finds the call whose *answer* contains the needle.
- **L4:** replays that call with `requests`, no browser. Finds the **minimal headers** by removing them one at a time.
- **Safety:** never replays cookies or tokens, only GET, pause before each request, request budget, `429` stops at once,
  a 200 without the needle is not a success.
- **Tests:** 87 offline unit tests + 6 real-browser tests, benchmark of 8 saved pages with traps, GitHub Actions.

## Live demo (2 minutes)

Visual version (best for a meeting): `python -m demo.ui` opens a page where you click a button and watch the layers light up.
A full L3 run takes about 15 s because of the polite 2 s pause before every request.


```powershell
python -m demo.run_demo
```

It starts a local shop (nothing real is scraped) with one product shown five ways, and runs the tool on each:

| Page | How the price is delivered | Result |
|---|---|---|
| `/p/static` | written in the HTML | **L1** |
| `/p/embedded` | only in JSON-LD | **L2** |
| `/p/hidden` | JavaScript calls `/api/product/42` | **L3**: endpoint found, needs only `X-Requested-With`, direct call ~200x faster |
| `/p/browseronly` | computed by JavaScript, no API | **L4**: a browser is needed |
| `/private/page` | forbidden by `robots.txt` | **refused**, never downloaded |

On any page: `python -m finder <url> --needle 1499 --browser` (add `--json` for JSON, `--show` to watch the browser).

## Honest limits

- The demo runs on a **local shop I wrote**. The ~200x speed-up compares a browser start (4 s) with a local call (20 ms): on a real site
  the network time shrinks the ratio. It is a demonstration, not a measurement.
- The 8-page benchmark is also made of my own pages, so 8/8 shows the logic works, not how it performs on the real web.
- Replay supports **GET** calls only. APIs that need cookies, tokens or a POST body are reported as "browser needed".
- Prices stored in **cents** (2490 for 24.90) are not matched; the benchmark includes this trap on purpose.
- Tested with **Edge** (Chromium); Chrome uses the same code path but was not available on this machine.

## Audit

I tested my own tool and fixed four flaws (robots wildcards, API robots check, cookies in replay, local page open to other sites).
Real-site checks on two public practice sites: L1 (books.toscrape.com) and L3 (quotes.toscrape.com/scroll).
Details and presentation script: [docs/PRESENTATION_GUIDE.md](docs/PRESENTATION_GUIDE.md).

## Next steps

1. Evaluate on 8-10 saved real pages from sites whose `robots.txt` and terms were reviewed, and analyse the failures.
2. Generate a starter extractor script from the verdict.
3. Retries with backoff, log file, screenshot on failure.
4. Final README, "what could break", demo.

## Ethics (course rules)

Honest User-Agent (also in the browser), no stealth, no CAPTCHA solving, no proxies, `robots.txt` before anything,
timeouts and pauses, images blocked, cookies and tokens treated as passwords. A challenge or block is a signal to stop.

## Update: version 0.2 (real-world tool)

After the checkpoint the tool was extended so a real user could use it: ready-to-run Python script and `curl` line
for every verdict, bot-wall detection (`blocked`), POST APIs reported but never sent (`L3_post`), batch mode,
retry and robots.txt cache, the `apifinder` command, licence and changelog. It was then run on **124 real URLs**
(29 refused by robots.txt, 2 blocked by bot walls, 81 generated scripts executed and all worked). Details:
[CHANGELOG.md](CHANGELOG.md), [docs/TESTING_REAL_WEBSITES.md](docs/TESTING_REAL_WEBSITES.md),
[docs/PRESENTATION_GUIDE.md](docs/PRESENTATION_GUIDE.md) section 5c.

## Update: version 0.3 (limits solved)

Safe user-named clicks (`--click`), login walls detected and never crossed, key matching (`--match key`), prices in
cents found with a warning, terms of use read and quoted on request (`--check-terms`), real-browser CI on Chrome and
Edge, and a live campaign that separates practice sandboxes from real production sites. Details in
[CHANGELOG.md](CHANGELOG.md) and [docs/PRESENTATION_GUIDE.md](docs/PRESENTATION_GUIDE.md) section 5d.

## Update: version 0.4 (doors and presentation interface)

After a stop the tool looks for the publisher's official feed or API page (`--doors`), e.g. the New York Times RSS feed
behind its captcha wall, and the interface became a guided tour plus lab plus scoreboard. See [CHANGELOG.md](CHANGELOG.md)
and [docs/PRESENTATION_GUIDE.md](docs/PRESENTATION_GUIDE.md) section 5e.
