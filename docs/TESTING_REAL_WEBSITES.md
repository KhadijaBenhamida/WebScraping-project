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
- A site whose terms of use forbid robots. The tool reads `robots.txt` for you but **cannot read the terms**.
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
Then skim the site's terms of use for the words "robot", "scrape", "automated".

## 4. Run the tool

Always start **without** the browser (cheap, quick):

```powershell
python -m finder "https://books.toscrape.com/" --needle "£51.77"
```
If the verdict says "not in the raw HTML ... Run again with --browser", then:

```powershell
python -m finder "http://quotes.toscrape.com/scroll" --needle "process of our thinking" --browser
```
Add `--show` to watch the browser, `--json` for machine-readable output, `--browser-name edge` or `chrome` to choose.
The first browser run may download the browser driver (needs internet once, about 30 s).

Or use the visual page: `python -m demo.ui`, type the URL and the needle, tick or untick "Use the browser".

## 5. Read the verdict and know what to do next

| Verdict | Meaning | What you do next |
|---|---|---|
| **L1** raw HTML | The value is in the HTML (visible text or an attribute like `data-price`) | `requests` + BeautifulSoup. The report shows the tag, for example `p.price_color` -> `soup.select_one("p.price_color")` |
| **L2** embedded data | The value is in a JSON block (the JSON path is shown), or in a script variable (`var data = ...`) | Parse that JSON with `json.loads`, or extract the script variable with a regular expression. No browser |
| **api_direct** | The URL you gave is itself a JSON API | `requests.get(url).json()` |
| **L3** hidden API | The page loads the value from a background API; the endpoint and the minimal headers are shown | `requests.get(endpoint, headers={...})`, no browser. This is the best result |
| **L4** browser needed | The value only exists after JavaScript runs and no API returned it | Selenium (heavy). Or the API needs cookies/tokens: then it is not for you to bypass |
| **api_forbidden** | A hidden API exists but its own robots.txt forbids it | Do not call it |
| **refused** | robots.txt forbids the page (or a redirect led to a forbidden page) | Stop. Choose another page |
| **not_found** | The needle is not anywhere, even on screen | Check what you typed; the page may differ by country or language |
| **error** | Download failed, 403 or 429, or the browser could not start | Read the message. A 403/429 is a signal to **stop**, wait several minutes, never bypass |
| **L3_L4** (no browser used) | Not in the HTML or embedded data | Run again with `--browser` |

## 6. Always verify the result by hand (this is what makes it trustworthy)

- **L1:** open the page, press `Ctrl+U` (view source), search for the value. It must be there.
- **L2:** in view source, search for the value inside a `<script>` tag.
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

### Large live campaign (75 URLs, `python -m benchmark.live_test`)

The full list is in `benchmark/live_sites.csv`, the table of the last run in `benchmark/live_results.md`.
Two rounds, ~3 s pause between sites, robots.txt gate on every one, about 5 minutes in total.

What the campaign taught (each point was checked by hand against the real site):

1. **Real tool flaw, fixed**: example.com draws its heading with JavaScript; the words only exist in `<title>`.
   L1 ignored `<title>` and said "browser needed". L1 now reads `<title>`.
2. **Tool correct, my expectation wrong** (3 times): api.open-meteo.com has `Disallow: /` (refused is right);
   `restcountries.com` redirects to a host whose robots.txt answers 403 (refused is the safe default);
   httpbin `/encoding/utf8` does not contain the Greek word I guessed.
3. **Needles are VALUES, not keys**: on httpbin.org/gzip the JSON is `{"gzipped": true}`; searching `gzipped`
   finds nothing because it is a key. Search for something shown as a value (e.g. `ApiFinder`).
4. **Known limits confirmed on real sites**: a page that needs a click (scrapethissite ajax-javascript) gives
   `not_found`; httpbin refuses redirects to other domains, so that case is only covered by local tests.
5. **About 20 sites refuse automatically** (Google, Facebook, LinkedIn, Reddit, Instagram, GitHub search, IMDb,
   Amazon cart, webscraper.io, HN Firebase, Open Library search...): the tool made only 1 request (robots.txt).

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
