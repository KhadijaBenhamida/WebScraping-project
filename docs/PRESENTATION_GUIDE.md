# Presentation guide: Hidden API Finder

Written for someone who has never done web scraping. Read parts 1 to 3 to understand, part 4 to present,
part 5 to answer questions.

---

## 1. Web scraping from zero

**Web scraping** = a program that collects data from websites (prices, titles, quotes) instead of a human copying it.

When you open a page, three things happen:

1. Your browser asks a **server** for the page. The server answers with **HTML** (the page's text and structure).
2. The HTML may contain **JavaScript**, a small program the browser runs.
3. That JavaScript often asks the server for more data in the background (an **API call**, answered in **JSON**, a
   simple data format like `{"price": 1499}`) and then draws it on the page.

So the number you see on screen can come from four different places. A scraper must find which one:

| Where the value really is | How easy | What you use |
|---|---|---|
| **L1** Written in the HTML | easiest, fastest | `requests` + BeautifulSoup |
| **L2** Hidden JSON inside the HTML (JSON-LD, `__NEXT_DATA__`) | easy | read that JSON |
| **L3** A background API call made by JavaScript ("hidden API") | easy once found, fast | call that API directly |
| **L4** Only created by JavaScript in the browser | hard, slow, heavy | a real browser (Selenium) |

**The course rule: always try the cheapest first; a browser is the last resort.** A beginner jumps straight to the
browser (slow, breaks easily, heavy for the website). A good scraper checks L1 to L3 first.

### Vocabulary
- **robots.txt**: a file every site publishes (`site.com/robots.txt`) saying which pages robots may visit. It is a
  request, not a lock, but we obey it.
- **User-Agent**: the name a program gives itself. Ours is honest ("ApiFinder, educational use"), never a fake browser.
- **requests**: the Python library that downloads pages (no browser).
- **BeautifulSoup**: the Python library that reads HTML.
- **Selenium**: the Python library that drives a real browser.
- **DevTools / Network tab / CDP**: the browser's built-in spy tool that lists every request a page makes. CDP (Chrome
  DevTools Protocol) lets a program read that same list.
- **XHR / Fetch**: the names of the background API calls.
- **Headers**: extra information sent with a request. Some APIs refuse requests without a particular header.
- **403 / 429**: "forbidden" / "too many requests". Course rule: a block is a signal to **stop**, never to bypass.

---

## 2. The idea of the project

A **triage tool**, like a doctor's first check: given a page, it tells you the **cheapest way to scrape it**.

You give it a **URL** and a **needle**: a value you can see on the page (for example the price `1499`). It looks for the
needle layer by layer and stops at the first layer that finds it:

```
L0  robots.txt allows this URL?          no  -> STOP (page never downloaded)
L1  needle in the visible HTML?          yes -> "requests + BeautifulSoup is enough"
L2  needle in embedded JSON?             yes -> "read this JSON" (and the JSON path, e.g. offers.price)
L3  needle in a background API answer?   yes -> "call this API directly" (and the minimal headers it needs)
L4  needle only on screen                    -> "a real browser is needed"
```

Why a needle? The tool does not guess which field is "the price". You show it a value and it finds where that value lives.
That makes the search exact, explainable and testable.

The browser (L3/L4) is only opened if L1 and L2 fail, and only with `--browser`.

---

## 3. What each file does

| File | Role |
|---|---|
| `finder/config.py` | Settings: honest User-Agent, 20 s timeout, 2 s pause between requests, max 30 requests, allowlist of reviewed sites |
| `finder/legal.py` (L0) | Our own `robots.txt` parser: wildcards (`/search*`, `/*?sort=`), `$`, Allow/Disallow, longest rule wins, group of our robot name. Refuses if robots.txt cannot be read |
| `finder/needle.py` | The needle: `1499` matches `1,499.00`, `1 499,00 €`, `₹ 1499` but NOT `14.99`, `14999`, `1499.50`. Refuses empty or too-short needles |
| `finder/l1_html.py` (L1) | BeautifulSoup: searches the visible text only (not scripts/styles) |
| `finder/l2_embedded.py` (L2) | BeautifulSoup: finds JSON in `<script>` tags (JSON-LD, `__NEXT_DATA__`, `window.__X__ = {...}`), returns the JSON path |
| `finder/l3_network.py` (L3) | Selenium (Chrome or Edge): opens the page, waits until the needle is on screen, reads the network log, downloads each background answer, keeps the one containing the needle |
| `finder/l4_replay.py` (L4) | `requests`: replays that API without a browser; honest User-Agent first, then the browser's own headers, then removes headers one by one to find the minimal set. Never sends cookies or tokens. Stops on 429 |
| `finder/triage.py` | The conductor: L0, L1, L2, then (with `--browser`) L3 and L4 |
| `finder/report.py`, `cli.py` | Markdown/JSON report and the command line |
| `demo/shop.py` | A tiny local website with one product delivered five ways (one per layer) |
| `demo/run_demo.py`, `demo/ui.py` | Terminal demo and the visual page |
| `benchmark/` | 8 saved pages with the expected layer, including traps; `evaluate.py` computes accuracy |
| `tests/` | 106 offline tests + 6 real-browser tests |
| `.github/workflows/tests.yml` | GitHub runs the tests on every push |

Libraries: **BeautifulSoup** (L1, L2), **Selenium** (L3), **requests** (robots.txt, page download, L4).

---

## 4. How to present (about 8 minutes)

**Minute 1: the problem.** "When you want data from a site, there are four ways. Beginners use a browser every time:
slow and heavy. Good scrapers check the cheap ways first. My tool automates that decision."

**Minute 2: the design.** Show the L0 to L4 ladder (section 2). Say: "I give it a value I can see, the needle,
and it finds where that value lives."

**Minutes 3 to 5: live demo.**

```powershell
python -m demo.ui
```
Open http://127.0.0.1:8900 and click the five buttons in this order:
1. *Price in the HTML*: L1 lights up. "Cheapest case."
2. *Price in embedded JSON*: L2. "The price is not visible on the page, it is in hidden JSON."
3. *Price from a hidden API*: L3 (takes about 15 s: the tool deliberately pauses 2 s before each request to stay polite).
   Point at: the hidden API address, the single header it needs, the browser-vs-direct-call bars.
4. *Price made by JavaScript*: L4. "No API exists, a browser really is needed. The tool says so honestly."
5. *Page forbidden by robots.txt*: red stop. "It never downloaded the page."

**Minute 6: real websites.** In a terminal, run the tool on two public practice sites made for scraping:
```powershell
python -m finder http://books.toscrape.com/ --needle 51.77
python -m finder http://quotes.toscrape.com/scroll --needle "process of our thinking" --browser
```
First: L1. Second: it found a real hidden API (`/api/quotes?page=1`) behind an infinite-scroll page.

**Minute 7: quality.** "106 unit tests, 6 real-browser tests, an 8-page benchmark, and GitHub Actions running the tests."
Then say what you audited (section 5): this shows maturity.

**Minute 8: limits and next steps** (section 6).

---

## 5. Self-audit: what I tested and what I fixed

I tried to break my own tool. Four real flaws were found and fixed:

1. **robots.txt wildcards were ignored.** Python's built-in parser does not understand `Disallow: /search*`, so a forbidden
   page would have been allowed. Fixed with our own parser (wildcards, `$`, longest match, Allow wins ties), 8 new tests.
2. **The hidden API was never checked against robots.txt.** The API can be on another host or path with its own rules.
   Now it is checked before being called; if forbidden the verdict is `api_forbidden` and it is never called.
3. **The replay could carry cookies** (a `requests.Session` remembers them). Now cookies are cleared before every replay call.
4. **The local visual page accepted requests from other websites.** Now it rejects foreign `Origin`/`Host` headers and
   non-JSON requests, so a malicious web page cannot make your computer fetch URLs through it.

Real-site check (public practice sites): books.toscrape.com gave **L1**; quotes.toscrape.com/scroll gave **L3** with the
hidden API found, 38x faster than the browser in the last run (8x in an earlier run: the number varies).

---

## 5b. Second audit (real pages)

I tested on real public pages and found more flaws, all fixed and covered by tests:

1. **Encoding:** `requests` decodes pages with no declared charset as ISO-8859-1, so `£` became `Â£` and needles with
   currency symbols or accents silently missed. Now UTF-8 is tried first.
2. **Redirects:** they were followed silently, so a page could redirect to somewhere robots.txt forbids. Now each redirect
   is followed by hand (max 5) and checked against that address's robots.txt.
3. **False "browser needed":** data inside a script variable (`var data = [...]`, real example: quotes.toscrape.com/js/) was
   missed. Now the page's script text is searched too, and the verdict is L2.
4. **Attributes:** shops often put prices in `data-price="..."` or `<meta content="...">`. Now searched (links and ids skipped).
5. **API URLs:** a URL that is itself JSON gets a direct answer (`api_direct`).
6. Smaller: replay never follows redirects, a pause before the browser, the visual page returns an error instead of hanging,
   console printing never crashes on non-ASCII, unused `pydantic` removed.

Real-page results and the full procedure to test any site: [TESTING_REAL_WEBSITES.md](TESTING_REAL_WEBSITES.md).

## 5c. Version 0.2: from a course project to a tool someone could really use

The first version answered "which layer?". A real user also needs the code, safety against walls, and many pages at
once. What was added, and WHY (say the why, it is what shows judgement):

| Added | Why a real user needs it |
|---|---|
| **Ready-to-run Python script** for every verdict (L1 selector checked against the page, L2 JSON path, API call with the minimal headers, plus a `curl` line) | Knowing "it is in an API" is half the job; the user wants the call. Every generated script is **executed** in the tests and in the live campaign |
| **`blocked` verdict** (Cloudflare / captcha / Akamai pages) | Without it, a challenge page looked like "value not found, open a browser": the tool would push the user into fighting a protection. Now it stops, and does not even open the browser |
| **`L3_post`** | Many hidden APIs are POST. The tool reports and writes the script but never sends a POST (it can change data) |
| **Retry once + robots.txt cache + `Retry-After`** | One slow answer (we saw Open Library time out) must not become a false "refused", and ten pages of one site must not read robots.txt ten times |
| **Batch mode** (`--batch pages.csv --out results.json/csv/md`) | Real work is a list of pages, not one |
| **Paging parameters, feeds, sitemaps** | Free hints: `?page=2&limit=10` tells how to get the next results; an RSS feed is often better than scraping |
| **Files and huge answers rejected** | A PDF or a 200 MB answer is not a product page |
| **`--contact`, `--delay`, `--timeout`**, a delay floor of 1 s | A good citizen lets site owners reach it, and cannot be configured to hammer a site |
| `pip install -e .` gives the command `apifinder`, `--version`, MIT licence, CHANGELOG | Installable and shareable like a normal tool |

What the 124-site live campaign taught (115 rows scored, 29 refused, 2 blocked, 81 generated scripts executed and
all printed the value; where I did not know the answer in advance I checked it by hand and wrote the expectation
afterwards, so read "115/115" as "no unexplained difference", not as a blind exam):

- The **gate is the most useful part on real sites**: 29 of the 124 URLs (23%) were refused by the gate (robots
  `Disallow: /`, a `Disallow` on `/api`, or robots.txt answering 403 to unknown robots). lobste.rs allows only named
  search bots; the tool read that correctly.
- Real hidden APIs found: Souled Store pricing, scrapingcourse (`/ajax/products/json`), quotes.toscrape scroll.
  One of them answers with an **HTML fragment**, not JSON: the generated script first assumed JSON and failed in the
  live run, so now it parses the fragment with BeautifulSoup (found by running the generated code on the real site).
- NYTimes answers 403 with a captcha page and the Cloudflare test page answers 403: both end as `blocked`.
- A value inside HTML written by a script (the-internet `dynamic_loading`) is reported with a **warning** that it may
  only appear after a click.
- The three misses of this round (a key name, a value behind a click, a price in cents) became features in 0.3, see 5d.

## 5d. Version 0.3: the old limits, solved the legal way

| Limit you may be asked about | What the tool does now | The legal line it will not cross |
|---|---|---|
| Value needs a click | `--click ".year-link"` (max 3) | never clicks buy / cart / sign in / delete / submit / links to other pages |
| Value needs a login | verdict `login_wall`, stops | never logs in, never uses cookies or passwords |
| Field name, not value | `--match key` | n/a |
| Price in cents | decimal needle also tried as whole cents, with a warning | n/a |
| Terms of use | `--check-terms` finds and quotes the sentences | reads the page only if robots.txt allows; not legal advice |
| Edge only | CI matrix: Chrome (Linux, Windows) and Edge (Windows) | n/a |
| Mostly sandboxes | live report splits sandboxes vs production sites | refused sites are reported as refused |

Demo order (3 minutes): local shop button "Needs a click" (without, then with click), "Cents trap", "Login wall",
"Terms (prohibits)"; then one real site: scrapethissite ajax-javascript with `.year-link`.

## 5e. Version 0.4: "the site said no" is not the end

Question you may get: *"NYTimes shows a captcha. Why doesn't your tool just get through?"*

Answer: a captcha is the owner saying "not robots here". Getting through (solving it, disguising the tool, proxies) would
defeat a protection on purpose, and the course rules forbid it. So the tool stops, and then does the intelligent legal thing:
it looks for the door the publisher opens for programs. The New York Times publishes an RSS feed and its robots.txt allows
it. The tool reads that feed, finds the headline, and prints a script. lobste.rs shows the other side: its feed is forbidden
too, so the tool refuses it as well.

**Demo flow (10 minutes, interface "Guided tour", press Run on each scene, arrow keys to move):**

| Scene | What to say |
|---|---|
| 1-3 | The ladder: HTML, then embedded JSON, then a hidden API (browser used only to watch, then replaced by a direct call) |
| 4 | Safe clicks: Buy is refused, "Show price" is clicked |
| 5 | robots.txt says no: nothing downloaded; a stop is a correct result |
| 6 | A local bot wall: wall left alone, the shop's own feed has the value (`official_feed`) |
| 7 | The real New York Times: same story with a real captcha and a real feed |
| 8 | Google: refused; the official API needs a key of your own, the tool never registers |
| 9 | Terms of use that forbid robots: amber warning, not legal advice |
| 10 | A real page that welcomes polite robots |

Finish on the **Scoreboard** tab: runs, answers, stops, requests. After each run the *compliance receipt* shows the six rules
that held (robots.txt first, honest User-Agent, no login, no captcha solved, no POST, paused requests).

## 6. Honest limits (say them yourself)

- Real-site evidence is small: two practice sites plus my own local shop. The 8-page benchmark is made of my own pages.
- The speed-up depends on the run (8x to 38x on the real site; hundreds on the local shop where there is no network time).
- Only GET calls are replayed. APIs needing cookies, tokens or a POST body are reported as "browser needed".
- Prices stored in cents (2490 for 24.90) are found automatically, but only as a flagged guess (WHOLE CENTS warning).
- A needle can match something unrelated (for example "1499" in an order number): the tool reports how many matches.
- Terms of use: `--check-terms` quotes the relevant sentences, but a human decides. It is not legal advice.
- Official doors only help when the publisher offers one: a feed lists recent items only, an API needs a key of your own, and
  many publishers license feeds for personal, non-commercial use (the tool warns). Unknown sites: only 3 guessed feed addresses.
- Clicks are limited to the (max 3) read-only elements the user names. Logins are never done: `login_wall` is reported.
- Browsers: tested locally with Edge; CI runs the real-browser tests with Chrome and Edge. Firefox is not supported.

**Next steps:** evaluate on more real, reviewed sites; generate a starter extractor script from a verdict; retries with
backoff and a log file; support POST replay.

---

## 7. Questions the professor may ask

- **Why not just use Selenium?** Slow and heavy for the site. Selenium only runs when the cheap layers fail. On the real
  practice site the direct call was 8x to 38x faster.
- **Why a needle?** Guessing the "price field" is unreliable; a known visible value makes the search exact.
- **Why check robots.txt first, and why your own parser?** It is the owner's published rule and the course requires it.
  Python's built-in parser ignores wildcards, which real sites use, so it could allow forbidden pages.
- **Is it legal?** robots.txt is only one part. With `--check-terms` the tool quotes what the terms say about automated
  access and warns when they forbid it, but a human decides. No personal data is collected, no login, no CAPTCHA bypass.
- **What if the site blocks you (403/429)?** Stop. We never bypass: no stealth, no CAPTCHA solving, no proxies.
- **How do you avoid false matches?** Strict number patterns (`1499` does not match `14.99`, `14999`, `1499.50`), minimum
  needle length, and a benchmark with traps.
- **How did you test without internet?** Fake servers and saved pages; real-browser tests only on a local server.
- **What would you improve?** See section 6.
- **Does your tool replay logins or cookies?** No: cookies are cleared before replay and tokens are never copied.
