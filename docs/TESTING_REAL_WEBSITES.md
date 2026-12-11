# How to test the tool on real websites

Follow this every time. It keeps you inside the course rules and gives results you can explain.

## 0. Setup (once)

```powershell
cd "C:\Users\khadi\Webscraping prjct\WebScraping-project"
git pull
.\.venv\Scripts\Activate.ps1
```
You should see `(.venv)` at the start of the line. If PowerShell refuses to activate, run
`Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned` first. Then `python -m finder ...` works.

## 1. Choose a page (this decides whether you stay legal)

**Good choices**
- Practice sites built for scraping: `books.toscrape.com`, `quotes.toscrape.com`.
- Sites your course cleared for the labs (robots.txt and terms were checked by the course, November 2026): Coolblue
  product pages, LDLC pages, the IKEA search API, The Souled Store. Re-read their `robots.txt` yourself anyway.

**Never**
- Pages behind a login, anything with personal data (profiles, emails), pages a site forbids to robots.
- A site whose terms of use forbid robots. The tool reads `robots.txt` for you; add `--check-terms` to get the
  sentences about robots quoted (a person still decides).
- Loops over many pages. One URL at a time, a few runs per site.

## 2. Pick the needle (the most important step)

Open the page in your normal browser and copy **a value you can see**: a price, or a distinctive title or sentence.

| Do | Don't |
|---|---|
| `51.77`, `1499`, `19.99` (a price, 3+ digits or a decimal) | `19`, `5` (too short, refused on purpose) |
| `process of our thinking` (a distinctive phrase) | `the`, `price` (matches everywhere) |
| the value exactly as shown: `£51.77`, `1 499,00 €` both work | a price you computed or rounded |

If the needle appears in several places (a price in the title and in a table), the tool reports how many matches; that
is fine, but a needle like `2024` can match a year instead of a price.

## 3. Check `robots.txt` yourself (30 seconds)

In your browser open `https://THE-SITE/robots.txt` and look for `Disallow:` lines that cover your page. The tool
does the same check automatically (including wildcards like `/search*`) and refuses, but you should know why.
Then run with `--check-terms` (or tick "Read the terms of use" in the interface): it quotes the terms sentences about
robots, scraping and automated access. If it says it prohibits them, stop.

## 4. Run the tool

Always start **without** the browser (cheap, quick). After `pip install -e .` the command is `apifinder`
(`python -m finder` works too):

```powershell
apifinder "https://books.toscrape.com/" --needle "£51.77"
```
If the verdict says "not in the raw HTML ... Run again with --browser", then:

```powershell
apifinder "http://quotes.toscrape.com/scroll" --needle "process of our thinking" --browser
```
Value hidden behind a button or tab? Name it: `--click ".year-link"` (max 3 clicks, read-only; buy / sign in / submit
are refused). A field name instead of a value? `--needle tag_name --match key`. A login wall? The tool stops: use the
site's official API with your own key.

A site refuses (robots.txt) or shows a captcha? Add `--doors`: the tool leaves the wall alone and reads the site's own
RSS feed if robots.txt allows it (try `https://www.nytimes.com/` with needle `Trump`).

Add `--show` to watch the browser, `--json` for machine-readable output, `--browser-name edge` or `chrome` to choose.
The first browser run may download the browser driver (needs internet once, about 30 s).

Many pages at once: put them in a CSV (`url,needle,browser`) and run
`apifinder --batch pages.csv --out results.json` (also `.csv` or `.md`). Add `--contact you@example.org` so a site
owner can reach you.

Or use the visual page: `python -m demo.ui`, type the URL and the needle, tick or untick "Use the browser".

## 5. Read the verdict and know what to do next

| Verdict | Meaning | What you do next |
|---|---|---|
| **L1** raw HTML | The value is in the HTML (visible text or an attribute like `data-price`) | Copy the **ready-to-run script** from the report. It contains a CSS selector that was checked against the page (and says how many elements it selects: a list gives several) |
| **L2** embedded data | The value is in a JSON block or a script variable such as `var data = [...]` (the JSON path is shown), or in JavaScript that is not JSON | Use the generated script (it parses that JSON); for JavaScript that is not JSON, extract the value with a regular expression. No browser |
| **api_direct** | The URL you gave is itself a JSON API | `requests.get(url).json()` |
| **L3** hidden API | The page loads the value from a background API; the endpoint and the minimal headers are shown | Copy the script (or the `curl` line), no browser. This is the best result. Paging parameters (`page`, `offset`...) are listed |
| **L3_post** | The hidden API is a POST call | The tool never sends POST: the script is the call the browser made, check it yourself |
| **blocked** | A bot-protection page (Cloudflare, captcha...) answered | **Stop.** The tool never bypasses it. Look for an official API or ask the owner |
| **L4** browser needed | The value only exists after JavaScript runs and no API returned it | Selenium (heavy). Or the API needs cookies/tokens: then it is not for you to bypass |
| **api_forbidden** | A hidden API exists but its own robots.txt forbids it | Do not call it |
| **refused** | robots.txt forbids the page (or a redirect led to a forbidden page) | Stop. Choose another page |
| **not_found** | The needle is not anywhere, even on screen | Check what you typed; the page may differ by country or language |
| **error** | Download failed, 403 or 429, or the browser could not start | Read the message. A 403/429 is a signal to **stop**, wait several minutes, never bypass |
| **L3_L4** (no browser used) | Not in the HTML or embedded data | Run again with `--browser` |

## 6. Always verify the result by hand (this is what makes it trustworthy)

- **L1:** open the page, press `Ctrl+U` (view source), search for the value. It must be there.
- **L2:** in view source, search for the value inside a `<script>` tag.
- **Generated script:** run it. The live campaign runs every generated script and checks that it prints the needle.
- **L3:** in your browser press `F12`, open the **Network** tab, filter **Fetch/XHR**, reload the page, click the call the
  tool named, and check that its **Response** contains the value. Then open the endpoint URL in a new tab to see the JSON.

If the tool and your own eyes disagree, trust your eyes and note it as a failure case: that is good material for your
report.

## 7. Results I got on real pages (for reference)

| Page | Needle | Verdict | Right? |
|---|---|---|---|
| books.toscrape.com | `£51.77` | L1 | yes (pound sign used to break matching) |
| quotes.toscrape.com | `process of our thinking` | L1 | yes |
| quotes.toscrape.com/js/ | same | L2 (script text) | yes (used to say "browser needed") |
| quotes.toscrape.com/api/quotes?page=1 | same | api_direct | yes |
| quotes.toscrape.com/scroll | same, with `--browser` | L3: `/api/quotes?page=1`, no header needed, 8x to 38x faster | yes |
| en.wikipedia.org search page | `Einstein` | refused by robots.txt, page never downloaded | yes |
| quotes.toscrape.com | `zzzqqqxxx` | nothing found | yes |
| Coolblue product page (course-cleared) | `Apple iPhone 13 128GB` | L1 | yes |
| thesouledstore.com product (course lab shop), `--browser` | `1499` | L3: hidden pricing API found, API robots checked, replayed | yes |
| sik.search.blue.cdtapps.com (IKEA hidden API) | `Chaise` | api_direct | yes |
| ikea.com search page | `chaise` | refused (`Disallow: */search/?q=*`) | yes |
| api.open-meteo.com, world.openfoodfacts.org/api, en.wikipedia.org/api, npmjs.com | various | refused (robots `Disallow: /`, `/api`, `/api/`, robots answers 403) | yes, checked by hand |

### Large live campaign (124 URLs, `python -m benchmark.live_test`)

The full list is in `benchmark/live_sites.csv`, the tables of the last runs in `benchmark/live_results.md` (rows 1-124) and `benchmark/live_results_v0.3.md` (rows 125-179: clicks, terms, production sites)
(about 20 minutes: 3 s pause between sites, robots.txt gate on every one, one shared session so each site's
robots.txt is read once). Result: **124 URLs, 259 HTTP requests, 29 refused by robots.txt, 2 blocked by a bot wall,
81 generated scripts executed and every one printed the needle, 115 scored rows with no unexplained difference.**
Honest note: where the right answer was unknown I checked the site by hand and wrote the expectation afterwards.

What the campaign taught (each point checked by hand against the real site):

1. **Real flaws found and fixed**
   - example.com draws its heading with JavaScript; the words only exist in `<title>`. L1 now reads `<title>`.
   - A hidden API (scrapingcourse `/ajax/products?offset=0`) answers with an **HTML fragment**; the first version of
     the generated script called `.json()` and crashed. Found only because the live run executes the scripts.
   - A bot wall (NYTimes 403 + captcha, a Cloudflare challenge) looked like "not found, try a browser". Now `blocked`.
   - A slow robots.txt (Open Library timed out once) became a false refusal. Now one polite retry.
   - A value inside HTML written by a script (the-internet `dynamic_loading`) is flagged with a warning.
2. **Tool correct, my expectation wrong**: api.open-meteo.com has `Disallow: /`; restcountries redirects to a host whose
   robots.txt answers 403; httpbin `/encoding/utf8` does not contain the word I guessed; GitHub's repo description is
   not "Python HTTP for Humans"; the scrapingcourse infinite-scroll page already holds its first products in HTML.
3. **Needles are VALUES, not keys**: `gzipped` in `{"gzipped": true}` or `tag_name` in a GitHub release JSON is a key.
4. **Why the gate matters**: lobste.rs allows only named search bots (`User-agent: *` is `Disallow: /`); NYTimes and
   the Guardian block unknown robots; Stack Overflow answers 418 to our robots.txt request; api.agify.io,
   date.nager.at, Open Food Facts `/api`, Wikipedia `/api/` and api-adresse.data.gouv.fr disallow generic robots.
5. **Environment, not tool**: sandbox.oxylabs.io and worldtimeapi.org were unreachable from this network (timeout, SSL
   error); the tool refused safely.
6. **Limits confirmed**: a value that needs a click (scrapethissite ajax-javascript) gives `not_found`; httpbin refuses
   redirects to other domains, so that case is covered by local tests only.

## 8. Troubleshooting

| Problem | Cause and fix |
|---|---|
| `Bad needle: ... too short` | Use 3+ digits, a decimal, or a text of 3+ characters |
| `refused` but you think it is fine | Open `site/robots.txt`; the tool is stricter than a browser. Respect it |
| `error` 403 or 429 | The site blocks or rate-limits you. Stop, wait, do not retry in a loop |
| Browser step fails: "no Chrome or Edge found" | Install Chrome or use Edge; first run needs internet for the driver |
| L4 but you can see a clear API in DevTools | The call may be POST, or need cookies or a token: the tool only replays GET calls without cookies |
| Needle found in the wrong place | Pick a more distinctive value (a full price with decimals, a longer phrase) |
| Result differs between runs | Prices and pages change; speed numbers vary with the network |

## 9. Turn a real page into a benchmark test (for your report)

Only for pages you are allowed to keep a copy of.
1. Save the page HTML into `benchmark/fixtures/yourpage.html` (browser: right-click, "Save as", HTML only).
2. Add a line to `benchmark/truth.csv`: `yourpage.html,<needle>,<expected layer>` (L1, L2 or L3_L4).
3. Run `python -m benchmark.evaluate` and check the accuracy line. Explain any miss in your report.
