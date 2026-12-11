# Beginner pack: understand, test and present the Hidden API Finder

Written for someone who is new to web scraping. Read part 1 first, then pick what you need.

1. Web scraping in 5 minutes (the words you must know)
2. The project in one sentence, with an analogy
3. What was built, step by step, and why
4. The legal rules of the tool
5. The six old limits and how each was solved
6. The "site says no" idea (NYTimes, Google, lobste.rs)
7. Map of the files
8. How to run it and how to test it (commands + what you should see)
9. How to present it (10-minute script)
10. Questions the professor may ask, with answers
11. Honest limits
12. Glossary

---

## 1. Web scraping in 5 minutes

**Web scraping** = a program reads a web page and copies a piece of information (a price, a title) instead of a human
copying it by hand.

What happens when you open a page:

1. Your browser sends a **request** to a server ("give me this address").
2. The server answers with **HTML**, the text code of the page.
3. Often the page is almost empty and **JavaScript** (code running in your browser) then asks ANOTHER address for the data
   and draws it. That other address is a **hidden API**: it answers with **JSON**, a clean list of data
   (`{"price": 1499}`). It is invisible on the page, but it is the best thing to scrape.

Three ways to get a value, from cheap to expensive:

| Way | Cost | Tools |
|---|---|---|
| Read the HTML you got | 1 request, very light | `requests` + BeautifulSoup |
| Call the hidden API directly | 1 request, very light, clean data | `requests` |
| Run a real browser | slow and heavy (loads everything, runs JavaScript) | Selenium |

**Rules of the web** (these matter as much as the code):

- **robots.txt**: a text file every site can publish (`site.com/robots.txt`). It lists what robots may NOT visit. A polite
  program reads it BEFORE anything else.
- **Terms of use**: the legal text of the site. It can forbid automated collection even if robots.txt allows it.
- **Bot wall / captcha** ("prove you are human"): the site's way of saying "no robots here". You do not bypass it.
- **Login**: content behind an account. A scraper must not log in with passwords or reuse your cookies.
- **RSS feed / official API**: doors the site opens ON PURPOSE for programs. Legal and stable.

---

## 2. The project in one sentence

> **Hidden API Finder** is a *triage* tool: you give it a web page and one value you can see on it (the **needle**, for
> example a price) and it tells you the cheapest LEGAL way to get that value, then writes the code for you.

Analogy: a hospital emergency room. A nurse (the tool) does not operate. She checks quickly and sends you to the right
place: the cheap fix first (a bandage = read the HTML), the heavy treatment last (surgery = a full browser). And if the
patient says "do not touch me", she stops (robots.txt).

**Why the needle?** Guessing which field is "the price" is unreliable. If you give a value you can see, the tool searches for
that exact value everywhere, so the answer is precise.

The tool climbs a **ladder** and stops at the first step that works:

| Step | Name | Question | Cost |
|---|---|---|---|
| L0 | robots.txt gate | Am I allowed to touch this page at all? | 1 small request. If no: STOP |
| L1 | Raw HTML | Is the value in the HTML? | 1 request |
| L2 | Embedded JSON | Is it in JSON hidden inside the page (script blocks)? | same request, no extra |
| L3 | Hidden API | Does the page's JavaScript call an API that returns it? | browser opened once to WATCH the network, then a direct call |
| L4 | Browser needed | Only a real browser gets it. Last resort | heavy |

And one extra step added at the end: **Official door**, used after a stop (see part 6).

---

## 3. What was built, step by step

The work was done in parts, each pushed to GitHub: https://github.com/KhadijaBenhamida/WebScraping-project

**Parts 1-3: foundation.** Project folder, Python environment, tests, a legal module and the **needle** logic.
The needle understands that `1499`, `1,499.00` and `₹ 1 499` are the same price, but that `1499` is NOT `14.99` or `14999`
(a wrong match would send you to the wrong layer).

**Part 4: L0, the robots.txt gate.** I wrote my own robots.txt parser, because Python's built-in one ignores wildcards
(`/search*`) that real sites use, and could wrongly allow a forbidden page. It also handles `Allow` vs `Disallow`
(longest rule wins), `Crawl-delay`, sitemaps, and refuses if robots.txt cannot be read. Honest User-Agent, always:
`ApiFinder/0.4 (+project URL)`.

**Part 5: L1.** Search the needle in the text of the HTML (and in attributes, titles). It also returns a **CSS selector**
(the "address" of the element inside the page) and checks that the selector really selects that element.

**Part 6: L2.** Search inside JSON hidden in the page (JSON-LD, `__NEXT_DATA__`, script variables), without any new request.

**Part 7: L3.** Open Chrome or Edge (Selenium), watch the **network log** (what addresses the page calls), find the call
that contains the needle, then check THAT API's own robots.txt.

**Part 8: L4 replay.** Call the hidden API again WITHOUT the browser, send only the minimal headers it needs, and measure
the speed-up (8x to 38x faster on a real site).

**Part 9: report and code generation.** Every verdict gives a ready-to-run Python script and a `curl` line.
I ran the generated scripts on real sites to prove they work.

**Part 10: local demo shop** (`demo/shop.py`). A small fake shop on your own computer with one page per case. It lets you
demonstrate everything safely, without touching any real website, even without internet.

**Part 11: first interface** (web page) and a benchmark of 8 pages with traps (e.g. a price in cents).

**Parts 12-14: audits and live tests.** I looked for my own mistakes and fixed them (accents decoded wrong, pagination
confusion, redirects checked only once, etc.), then tested on real sites.

**Part 15: version 0.2, "real world".** Detects bot walls (`blocked`), reports POST APIs without sending them (`L3_post`),
batch mode (a CSV of many pages), retries and robots.txt cache, the `apifinder` command, license, changelog.
Tested on **124 real URLs**: 29 refused by robots.txt, 2 blocked by bot walls, 81 generated scripts executed.

**Part 16: version 0.3, the six old limits solved** (part 5 below). 55 more real URLs tested. CI (automatic tests on GitHub)
now runs real browsers: Chrome on Linux and Windows, Edge on Windows.

**Part 17: version 0.4, official doors + presentation interface** (part 6 below and the interface in part 9).

Current numbers: 235 automated tests pass; live campaign list of 184 real/local rows; GitHub tests green.

---

## 4. The legal rules of the tool (say these first in your presentation)

1. **Ask first**: robots.txt is read before any page.
2. **Be honest**: a real User-Agent with the project address, never a disguise.
3. **No login**: never a password, never your cookies, never a token.
4. **No captcha tricks**: a wall is a "no". No solving, no proxies.
5. **Read-only**: only GET requests. A POST API is reported, never sent. Clicks only on what the user names, max 3.
6. **Be gentle**: pause between requests, a request budget, no loops.

The tool also refuses to click anything that buys, signs in, deletes, subscribes or submits a form (English and French words).

---

## 5. The six old limits and how each was solved

| Old limit | Solution in the tool | The line it never crosses |
|---|---|---|
| A value that needs a click | `--click ".year-link"` (max 3 safe clicks) | Buy / cart / sign in / delete / submit / form fields / links to other pages are refused |
| A value behind a login | Verdict `login_wall`: detected, then stop | Never logs in |
| Matches values, not key names | `--match key`: the needle is a field name (`tag_name`) | n/a |
| Prices in cents (24.90 stored as 2490) | A decimal needle is also tried as whole cents, with a warning | n/a |
| Terms of use not read | `--check-terms`: finds the terms page (if robots.txt allows) and QUOTES the sentences about robots/scraping. Warns loudly if they forbid it | Not legal advice: a person decides |
| Only tested with Edge | GitHub runs real-browser tests with Chrome and Edge | Firefox not supported |
| Mostly sandbox sites as evidence | 100+ real production sites tested; report separates sandboxes from production | Refused sites stay refused |

---

## 6. The "site says no" idea (NYTimes)

Question: *"NYTimes shows a captcha. Why doesn't your tool get through?"*

Answer to give:

> A captcha is the owner saying "no robots here". Solving it, disguising the tool or rotating proxies would defeat a
> protection on purpose, and it is outside the course rules, so the tool stops. But a stop is not the end: it then looks
> for the door the publisher opens for programs.

What the tool does (flag `--doors`, a checkbox in the interface):

1. It asks the NYTimes page ONCE and recognises the captcha page. It never retries.
2. It looks at a small table of known publisher doors plus 3 common feed addresses (`/rss.xml`, `/feed`, `/rss`).
3. For EACH door it checks that door's own robots.txt.
4. It reads at most 3 feeds, politely, and searches your needle in titles and descriptions.
5. API pages (needing a key) are only LISTED: "needs a key of your own". The tool never registers and never uses a key.
6. If the value is in the feed the verdict is `official_feed`, with a script for the feed.

Real results:

- **NYTimes**: captcha page left alone, headline found in `rss.nytimes.com` (allowed by its robots.txt).
- **Google search**: refused by robots.txt. Door offered: the official Programmable Search API (needs a key).
- **lobste.rs**: refused, and its own feed is forbidden by its robots.txt too, so the tool refuses that as well. This shows the
  tool is consistent, not just "finding a way".

Caveats: a feed only lists recent items; many publishers license feeds for personal, non-commercial use (the tool warns).

---

## 7. Map of the files

```
finder/            the tool itself
  legal.py         L0: robots.txt parser and gate
  needle.py        what we search (numbers, text, cents, key names)
  fetch.py         downloading pages politely (redirects checked, retries)
  l1_html.py       Layer 1
  l2_embedded.py   Layer 2
  l3_network.py    Layer 3: browser + network log, safe clicks
  l4_replay.py     replay the hidden API without the browser, speed-up
  blocks.py        bot wall and login detection
  terms.py         terms-of-use reader
  doors.py         official doors (feeds, API pages)   <- newest
  snippet.py       writes the Python and curl code
  triage.py        the brain: runs the layers in order
  report.py, cli.py, batch.py   output, command line (apifinder), many pages
demo/
  shop.py          the fake local shop (safe demo)
  ui.py + page.html  the web interface
tests/             235 automated tests
benchmark/         benchmark with traps + live_sites.csv + live results tables
docs/              guides (this file, EXPLAIN_FROM_ZERO, CODE_WALKTHROUGH, AUDITS, TESTING_REAL_WEBSITES)
CHANGELOG.md, README.md, LICENSE
```

---

## 8. How to run it and how to test it

### 8.1 Setup (once, in PowerShell)

```powershell
cd "C:\Users\khadi\Webscraping prjct\WebScraping-project"
git pull
.\.venv\Scripts\Activate.ps1
```

You must see `(.venv)` at the start of the line. If PowerShell refuses:
`Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned`.

### 8.2 Start the interface

```powershell
python -m demo.ui
```

It prints two addresses: the demo shop (8800) and **the interface (8900)**; it opens in your browser. If a port is busy it
uses the next one and prints it. Leave the window open during the presentation. Stop with Ctrl+C.

### 8.3 Run the automatic tests (proof of quality)

```powershell
python -m pytest -q
```
Expected: `218 passed` or more, a few `skipped` (the real-browser tests are optional). For the real-browser tests too:
```powershell
$env:RUN_BROWSER_TESTS = "1"; python -m pytest -q
```
Expected: `225 passed` (without RUN_BROWSER_TESTS) or `235 passed` (with it) (takes about 3 minutes, a browser opens and closes).

### 8.4 Test by hand, in the interface: what you should see

Open the **Guided tour** and press **Run this scene** (or key R). Expected results:

| Scene | Expected |
|---|---|
| 1 HTML | green "Found in the raw HTML (Layer 1)", 2 requests, a Python script with a CSS selector |
| 2 Embedded JSON | green, Layer 2 |
| 3 Hidden API | green, Layer 3, the API address, speed-up number (browser vs direct call) |
| 4 Safe click | green, evidence says the Buy button was refused and "Show price" clicked |
| 5 robots.txt | red "Stopped on purpose: robots.txt says no", nothing downloaded |
| 6 Bot wall + door | teal "Page closed to robots, but the publisher's own feed has it", 6th ladder step "the answer" |
| 7 Real NYTimes | same as 6, real feed, real headlines listed |
| 8 Google | red refused; door card "needs key" |
| 9 Terms | green L1 plus a red/amber box quoting the terms sentences |
| 10 books.toscrape | green, Layer 1 on a real site |

Then open **Scoreboard** to show the totals.

### 8.5 Test by hand in the command line

```powershell
apifinder "http://books.toscrape.com/" --needle "£51.77"
apifinder "http://quotes.toscrape.com/scroll" --needle "process of our thinking" --browser
apifinder "https://www.scrapethissite.com/pages/ajax-javascript/" --needle Spotlight --click ".year-link"
apifinder "https://api.github.com/repos/psf/requests/releases/latest" --needle tag_name --match key
apifinder "https://www.bbc.com/news" --needle "BBC News" --check-terms
apifinder "https://www.nytimes.com/" --needle Trump --doors
apifinder "https://www.google.com/search?q=web+scraping" --needle "web scraping" --doors
```

Exit codes: 0 = a way was found, 2 = stopped on purpose, 3 = not found or error.

### 8.6 How to test your OWN website choice (3 rules)

1. Choose a page that is public, with no login and no personal data. Practice sites (`toscrape.com`, `scrapethissite.com`) are ideal.
2. Copy a value you SEE on the page (a price or a distinctive sentence, 3+ characters; `19` is refused as too short).
3. Run without the browser first. Add `--browser` only if the tool says the value is not in the HTML.
Open the site's `/robots.txt` yourself and look at it once: you should know why the tool refuses or accepts.

---

## 9. How to present it (10 minutes)

**Before you start:** interface open on the Guided tour, internet on (scenes 7, 8, 10 use real sites), terminal ready as a backup.
Press "Presentation mode" for bigger text.

| Minutes | What you do | What you say |
|---|---|---|
| 0-1 | Show the header with the 6 rules | "This tool answers one question: what is the cheapest LEGAL way to get this value? Six rules are always true." |
| 1-2 | Explain the ladder (L0 to L4) | "Like an emergency room: cheap fix first, heavy treatment last, and if the owner says no, it stops." |
| 2-4 | Scenes 1, 2, 3 | "L1: value in the HTML. L2: in JSON inside the page. L3: a hidden API: the browser is opened once to watch, then replaced by a direct call, much faster." |
| 4-5 | Scene 4 | "Old limit: a value behind a click. Safe click only. See: Buy was refused." |
| 5-6 | Scene 5 | "A stop is a correct result. Nothing was downloaded." |
| 6-8 | Scenes 6, 7 | "NYTimes shows a captcha. I do not bypass it. I look for the door they open for programs: their RSS feed. Allowed by their robots.txt. Found." Point at the "why the tool stopped" box and the receipt chips. |
| 8-9 | Scene 8 | "Google: refused. Official API needs a key of your own; the tool never registers for me." |
| 9-9:30 | Scene 9 | "Terms of use: the tool quotes them. It is not legal advice." |
| 9:30-10 | Scoreboard + limits | "235 tests, green on Chrome and Edge, 180+ real URLs tested. Limits: no login, no captcha, feeds show only recent items." |

**Tips:** if a real site is slow, say "this is the real internet" and move on; if internet fails, use the local scenes only (1-6, 9)
which work offline. Do not improvise on sites you have not tested: use the ones in the tour.

---

## 10. Questions the professor may ask

- **Why not just use Selenium for everything?** Slow and heavy for the site. Here Selenium runs only when the cheap layers fail,
  and only once, to watch. After that a direct call is 8x to 38x faster.
- **Why a needle?** Guessing "the price field" is unreliable; a known visible value makes the search exact.
- **Why your own robots.txt parser?** Python's parser ignores wildcards, so it could allow a forbidden page.
- **Is it legal?** robots.txt is one part, terms of use another. The tool reads the terms on request and quotes them, but a human decides.
  No personal data, no login, no captcha bypass.
- **What if the site blocks you?** Stop. We never bypass. We look for an official door.
- **Isn't using the feed a way around the block?** No: the feed is published by the owner for programs, and its own
  robots.txt is checked. It is the same information via the door the owner opened.
- **How do you avoid false matches?** Strict number patterns, a minimum needle length, and a benchmark with traps (cents, 14.99 vs 1499).
- **How did you test without internet?** A local fake shop and saved pages; real-browser tests only on the local server; real sites in a separate live campaign.
- **How do you know the generated code works?** The live campaign executes the generated scripts on real sites; failures were fixed
  (for example a hidden API that returned an HTML fragment, not JSON).
- **What did you learn from the failures?** Examples: a site answers 202 to unknown robots while a check runs; one browser
  quirk on Windows let two servers share a port; both were found by testing and fixed.

---

## 11. Honest limits (say them yourself, it earns trust)

- Official doors only help if the publisher offers one. Feeds list recent items only; APIs need a key of your own.
- A page behind a login is out of reach by design.
- The tool matches visible values or field names, not meaning; a needle like `2024` can match a year.
- WebSocket traffic is not inspected; a value computed by the page ends up as L4.
- Firefox is not supported. Terms reading is quoting, not legal advice.
- The speed-up depends on the site and the day.

---

## 12. Glossary

- **Needle**: the value you can see and want to locate.
- **Request / response**: asking a server / its answer. **GET** reads, **POST** sends data (never sent by the tool).
- **HTML**: the page code. **JSON**: clean data. **API**: an address that answers with data for programs.
- **Hidden API**: an API the page calls itself, not shown to the user.
- **CSS selector**: the address of an element inside the HTML.
- **robots.txt**: the owner's rules for robots. **User-Agent**: the name the program gives itself.
- **Bot wall / captcha**: a protection page against robots. **Login wall**: content behind an account.
- **RSS feed**: a list of recent articles for programs. **Sitemap**: a list of a site's pages.
- **Selenium**: a library that controls a real browser. **Network log**: the list of calls a page makes.
- **CI**: GitHub automatically runs the tests at each push.
- **Verdict values**: `L1`, `L2`, `L3`, `L3_post`, `L4`, `api_direct`, `official_feed` (found); `refused`, `blocked`, `login_wall`,
  `api_forbidden` (stopped on purpose); `not_found`, `L3_L4`, `error`.
