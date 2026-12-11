# Audits: what was tested, what was found, what was fixed

After building the tool I tried to break it, several times, on the local shop and on real pages. This is the record. Each item is a real flaw that was found and fixed (see also [CHANGELOG.md](../CHANGELOG.md)).

## 1. Self-audit: what I tested and what I fixed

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

## 2. Second audit (real pages)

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

## 3. Version 0.2: from a course project to a tool someone could really use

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

## 4. Version 0.3: the old limits, solved the legal way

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

## 5. Version 0.4: "the site said no" is not the end

Question you may get: *"NYTimes shows a captcha. Why doesn't your tool just get through?"*

Answer: a captcha is the owner saying "not robots here". Getting through (solving it, disguising the tool, proxies) would
defeat a protection on purpose, and the course rules forbid it. So the tool stops, and then does the intelligent legal thing:
it looks for the door the publisher opens for programs. The New York Times publishes an RSS feed and its robots.txt allows
it. The tool reads that feed, finds the headline, and prints a script. lobste.rs shows the other side: its feed is forbidden
too, so the tool refuses it as well.

**Demo flow (10 minutes; this was the guided tour, removed in 0.4.4: the same cases are now example buttons):**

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

Finish with the numbers: runs, answers, stops, requests. After each run the *compliance receipt* shows the six rules
that held (robots.txt first, honest User-Agent, no login, no captcha solved, no POST, paused requests).
