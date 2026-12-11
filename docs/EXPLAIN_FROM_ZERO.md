# Hidden API Finder, explained from zero

This page is the written version of the video **docs/video/Hidden_API_Finder_explained.mp4** (24 minutes, English voice with subtitles). Same content, same order. Each step gives the time in the video, what to understand, and the exact code shown on screen.

Read it once with the video, then once alone. The professor questions are at the end.

> **Note (0.4.4):** the guided tour and the scoreboard shown in the video and described below were removed from the interface. The same cases are example buttons in the Lab. The code explained here did not change.

## Contents

- **Introduction**
  - 0:00  Hidden API Finder, explained from zero
  - 0:30  The problem: one value from a web page
- **The idea**
  - 1:11  Four places where a value can hide
  - 1:53  The ladder: cheapest first, stop at the first answer
  - 2:44  Six rules the code enforces
  - 3:33  Map of the project
- **Foundations**
  - 4:16  config.py: settings and the honest name
  - 4:54  robots.txt: the owner's sign
  - 5:34  legal.py: is_allowed()
  - 6:10  legal.py: check(), refuse when in doubt
  - 6:53  fetch.py: polite downloading
  - 7:30  needle.py: what are we looking for?
- **The layers**
  - 8:26  Layer 1: the value is in the HTML
  - 9:04  Layer 1 in the interface
  - 9:29  Layer 2: JSON hidden inside the page
  - 10:09  Layer 3: watch the network once
  - 10:55  capture(): load once, wait for the value
  - 11:31  Layer 3 in the interface
  - 11:53  Safe clicks: never buy, never sign in
  - 12:41  Safe clicks in the interface
  - 13:04  Replay: call the API without the browser
- **Safety**
  - 13:46  blocks.py: recognising a bot wall
- **The brain**
  - 14:26  triage.py: the order of everything (1)
  - 15:05  triage.py: the order of everything (2)
  - 15:46  Browser layers: two more checks before calling the API
- **Official doors**
  - 16:18  After a stop: the door the site opens on purpose
  - 17:04  The New York Times example
  - 17:36  Google: robots.txt says no
- **The interface**
  - 18:04  The web interface (demo/ui.py)
  - 18:37  The page you show the professor
- **Quality**
  - 19:00  Tests, CI and the live campaign
  - 19:42  Docker: the same everywhere
- **How it was built**
  - 20:23  How the project was built, in steps
- **Professor questions**
  - 21:09  Questions about the law
  - 21:52  Questions about the technique
  - 22:30  Questions about the project
- **Conclusion**
  - 23:12  A scraper that knows when to stop

## Introduction

### 1. Hidden API Finder, explained from zero  (0:00 in the video)

- A course project in web scraping
- What it does, how the code works, how to present it
- About 18 minutes. Pause whenever you want.

Hello. This video explains the Hidden API Finder project from zero. You do not need to know web scraping before watching. We will see the problem it solves, the idea behind it, the code of every essential part, the tests, Docker, and finally the questions your professor may ask, with the answers. Pause the video whenever you want, and open the file shown on screen in VS Code to follow along.

### 2. The problem: one value from a web page  (0:30 in the video)

- Web scraping = a program reads web pages and takes data from them
- Example: the price 1499 on a product page
- Question 1: where does this value really come from?
- Question 2: am I allowed to take it?

Web scraping means writing a program that reads web pages and takes data out of them. Imagine you want one value, for example the price 1499 on a product page, and you want to follow it every day. Before writing any code, two questions matter. First: where does this value really come from? It is not always in the page you see. Second: am I allowed to take it? Most scraping projects skip both questions. This tool answers both, automatically, and then writes the code for you.

## The idea

### 3. Four places where a value can hide  (1:11 in the video)

- 1. In the HTML text the server sends (easy)
- 2. In JSON data written inside the page
- 3. In a hidden API the page calls after loading
- 4. Only after JavaScript runs in a real browser (heavy)

A value on a web page can live in four places. One: directly in the HTML, the text the server sends. Two: inside a block of JSON data, hidden in a script tag of the page. JSON is just a text format for data, with names and values. Three: in a hidden API. The page loads first, then its JavaScript asks another address for the data, and fills in the price. Four: only a real browser can produce it. Each place needs a different technique, and they go from very cheap to very heavy.

### 4. The ladder: cheapest first, stop at the first answer  (1:53 in the video)

- L0 robots.txt: may I?
- L1 HTML   L2 embedded JSON
- L3 hidden API (browser once, then plain requests)
- L4 browser only   Door: the official feed after a stop

So the tool climbs a ladder. Step zero: read robots dot T X T, the file where the site owner says what robots may visit. If the answer is no, the tool stops and downloads nothing. Step one: look in the HTML. Step two: look in the JSON inside the page. Step three: open a browser once, watch the network, find the hidden API, then call that API directly without the browser. Step four: the browser is really needed. The tool stops at the first step that works, because every step costs more than the previous one. And if the site says no, it looks for the official door: the site's own news feed.

### 5. Six rules the code enforces  (2:44 in the video)

- 1 Read robots.txt before any page
- 2 Honest User-Agent with the project address
- 3 No login, no cookies copied
- 4 A captcha is a no: never solved
- 5 Read only: GET requests, safe clicks
- 6 Pauses and a request budget

The project has six rules, and each one is written in the code, not only promised. One: robots dot T X T is read before any page. Two: the tool says who it is, with an honest user agent that contains the project address. Three: it never logs in and never copies cookies. Four: a captcha means no. It is detected, never solved. Five: it only reads. It sends GET requests, never POST, and only clicks safe buttons. Six: it waits between requests and has a budget, so it never floods a website. Remember these six rules: they are the heart of your presentation.

### 6. Map of the project  (3:33 in the video)

- finder/  the tool (one file per job)
- demo/  local shop + web interface
- tests/  230 automated tests
- benchmark/  184 real URLs tested
- Dockerfile  the whole thing in a container

Here is the map of the project. The finder folder is the tool itself, with one file per job: settings, the legal gate, downloading, the needle, one file per layer, the triage that runs everything, and the official doors. The demo folder contains a small fake shop that runs on your own computer, so we can test without harming anyone, and the web interface. The tests folder has 230 automated tests. The benchmark folder has a campaign on 184 real addresses. And the Dockerfile packs everything in a container.

## Foundations

### 7. config.py: settings and the honest name  (4:16 in the video)

- TIMEOUT, DELAY_SECONDS, MAX_REQUESTS
- USER_AGENT says who we are, with a link
- configure() refuses an impolite delay

Let us read the code, starting with config dot py, the settings. Timeout is how long we wait for a server. Delay seconds is the pause between two requests: two seconds. Min delay is a floor: the configure function raises an error if someone asks for less than one second. Look at user agent. Every request carries this name, which contains the project address on GitHub. A website owner who sees our robot in the logs can find who we are. We never pretend to be a normal browser.

Code: `finder/config.py` lines 7-16, 26-29

```python
TIMEOUT = 20            # seconds, on every request
DELAY_SECONDS = 2       # pause between two requests to the same site (never below MIN_DELAY)
MIN_DELAY = 1.0         # politeness floor: configure() refuses anything faster
MAX_REQUESTS = 30       # hard safety limit for one run
RETRY_PAUSE = 3         # seconds before the single retry after a timeout / 502 / 503 / 504

# An honest name with a way to reach us. Never a copied browser User-Agent (the browser must use this one too).
# Set your own contact (a URL or an address) with --contact or the APIFINDER_CONTACT variable.
CONTACT = os.environ.get("APIFINDER_CONTACT") or f"+{PROJECT_URL}"
USER_AGENT = f"Mozilla/5.0 (compatible; ApiFinder/{VERSION}; {CONTACT})"
# ...
    if delay is not None:
        if delay < MIN_DELAY:
            raise ValueError(f"the delay between requests cannot be below {MIN_DELAY} second(s)")
        DELAY_SECONDS = delay
```

### 8. robots.txt: the owner's sign  (4:54 in the video)

- A text file at the root of every site
- User-agent: who the rules are for
- Disallow: paths robots may not visit
- Longest matching rule wins

Before the code of the legal gate, let us see what robots dot T X T looks like. It is a public text file at the root of every website. It says, for each kind of robot, which paths are forbidden with Disallow, and which are allowed with Allow. A star means any robot. Here, the search page is forbidden for every robot. When two rules match an address, the standard says the longest rule wins. This file is not a law by itself, but respecting it is the first sign of good faith, and courts look at it.

### 9. legal.py: is_allowed()  (5:34 in the video)

- Every rule is tested against the path
- The longest matching pattern wins
- Allow wins a tie
- No matching rule: allowed

This is the function that applies those rules. The helper underscore matches turns a pattern such as slash search star into a regular expression, a small pattern-matching language. Then is allowed takes the path of the address, and loops over every rule. If a rule matches, and it is longer than the best one so far, it becomes the decision. In a tie, Allow wins. If nothing matches, the address is allowed. These few lines decide whether the tool may continue at all.

Code: `finder/legal.py` lines 86-100

```python
def _matches(pattern: str, path: str) -> bool:
    regex = re.escape(pattern).replace(r"\*", ".*")
    if regex.endswith(r"\$"):
        regex = regex[:-2] + "$"
    return re.match(regex, path) is not None


def is_allowed(rules: Rules, url: str) -> bool:
    parts = urlsplit(url)
    path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
    best_length, allowed = -1, True                      # no matching rule: allowed
    for allow, pattern in rules.rules:
        if _matches(pattern, path) and (len(pattern) > best_length or (len(pattern) == best_length and allow)):
            best_length, allowed = len(pattern), allow
    return allowed
```

### 10. legal.py: check(), refuse when in doubt  (6:10 in the video)

- Not a valid http(s) URL: refused
- robots.txt missing (404): no rules, allowed
- Any other error: refused, to be safe
- Answer cached for one hour per site

The check function is called before every page. If the address is not a normal web address, it is refused. It downloads robots dot T X T. If the file does not exist, error 404, there are no rules, so it is allowed. But if the server answers anything strange, like 403 or 500, the tool refuses, to be safe. That is an important design choice: when in doubt, stop. The answer is remembered for one hour, so many pages of the same site read robots dot T X T only once.

Code: `finder/legal.py` lines 138-158

```python
    if not _valid_url(url):
        return Decision(False, "not a valid http(s) URL")
    user_agent = user_agent or config.USER_AGENT
    reviewed = _terms_reviewed(url)
    session = session or requests.Session()
    key = robots_url(url)
    cache = getattr(session, "_robots_cache", None)
    cached = cache.get(key) if cache is not None else None
    if cached and time.monotonic() - cached[0] < CACHE_SECONDS:
        outcome = cached[1]
    else:
        response, error = _read_robots(url, session, user_agent, sleep)
        if error:
            return Decision(False, error, terms_reviewed=reviewed)       # errors are not cached: try again next time
        if response.status_code == 404:
            outcome = ("none", None)
        elif response.status_code != 200:
            return Decision(False, f"robots.txt answered {response.status_code}: refusing to be safe",
                            terms_reviewed=reviewed)
        else:
            outcome = ("rules", parse_robots(response.text))
```

### 11. fetch.py: polite downloading  (6:53 in the video)

- Redirects followed by hand
- Each new address goes through robots.txt again
- A pause before following
- Too many redirects: stop

Fetch page downloads a page. A detail that matters: when a site redirects to another address, the tool does not follow it blindly. It checks the new address with robots dot T X T again, because the new address can be forbidden. If it is refused, we stop there. Otherwise we pause, then continue. And the helper above makes one polite retry only, if the server is temporarily overloaded, and respects the Retry-After header that tells us how long to wait.

Code: `finder/fetch.py` lines 89-106

```python
def fetch_page(session, url: str, sleep=time.sleep) -> Fetched:
    """GET `url`, following redirects by hand. Raises requests.RequestException on network errors."""
    used, current = 0, url
    for _ in range(MAX_REDIRECTS + 1):
        response, made = _get_with_one_retry(session, current, sleep)
        used += made
        location = (getattr(response, "headers", None) or {}).get("Location")
        if response.status_code in REDIRECT_CODES and location:
            target = urljoin(current, location)
            decision = legal.check(target, session, sleep=sleep)
            used += 1
            if not decision.allowed:
                return Fetched(response, target, used, decision)
            sleep(max(config.DELAY_SECONDS, decision.crawl_delay or 0))
            current = target
            continue
        return Fetched(response, current, used)
    raise requests.TooManyRedirects(f"more than {MAX_REDIRECTS} redirects")
```

### 12. needle.py: what are we looking for?  (7:30 in the video)

- The needle = the value you see on the page
- 1499 matches 1,499 / 1 499.00 / Rs 1499
- but NOT 14.99 or 14999
- Too short (19) is refused: false matches

The value we search for is called the needle, as in a needle in a haystack. The Needle class turns what you type into a regular expression. If you type 1499, it also matches 1,499, 1 499 point 00, or rupees 1499, because sites write numbers in many ways. But it must not match 14 point 99 or 14999, or we would point to the wrong place. A number with fewer than three digits is refused, because 19 appears by accident everywhere. For a price with decimals, it also remembers the value in cents, because some APIs store 24.90 as 2490.

Code: `finder/needle.py` lines 34-51

```python
class Needle:
    def __init__(self, raw: str):
        raw = (raw or "").strip()
        if not raw:
            raise ValueError("the needle is empty")
        self.raw = raw
        self.cents: int | None = None
        cleaned = _CURRENCY.sub("", raw).strip()
        match = _NUMBER.fullmatch(cleaned)
        if match:
            self.kind = "number"
            int_digits = re.sub(r"\D", "", match.group(1))
            if len(int_digits.lstrip("0")) < 3 and not match.group(2):
                raise ValueError("number too short: it would match by accident. Use 3+ digits or a decimal (19.99)")
            self._regex = _number_regex(int_digits, match.group(2))
            # a decimal price (24.90) may be stored as whole cents (2490) by an API: the value in cents, else None
            decimals = (match.group(2) or "").ljust(2, "0")
            self.cents = int(int_digits) * 100 + int(decimals) if match.group(2) and int(match.group(2)) else None
```

## The layers

### 13. Layer 1: the value is in the HTML  (8:26 in the video)

- BeautifulSoup reads the HTML as a tree
- Search text, then split text, then attributes
- Builds a CSS selector to reuse
- One request. The cheapest case.

Layer one. BeautifulSoup is a Python library that reads HTML as a tree of tags. Search HTML tries three things in order: the visible text, then text split by small tags like a bold price, then the attributes of tags. When it finds the needle, it builds a CSS selector, a short address of that tag inside the page, so your script can find it again tomorrow. This is the cheapest case: one request, no browser. Most simple sites stop here.

Code: `finder/l1_html.py` lines 147-159

```python
def search_html(html: str, needle: Needle) -> L1Result:
    soup = BeautifulSoup(html, "lxml")
    refs: list = []
    hits = _text_hits(soup, needle, refs)
    if not hits:
        refs.clear()
        hits = _joined_hits(soup, needle, refs)
    if not hits:
        refs.clear()
        hits = _attribute_hits(soup, needle, refs)
    for hit, tag in list(zip(hits, refs))[:3]:               # selectors for the first matches only (cheap)
        hit.selector, hit.matches = css_selector(tag, soup)
    return L1Result(bool(hits), hits)
```

### 14. Layer 1 in the interface  (9:04 in the video)

- Scene 1 of the guided tour
- Green: found in the raw HTML
- Evidence, CSS selector, Python script

Here is the same thing in the interface, scene one of the guided tour. The result is green: found in the raw HTML. Below, the ladder shows where the tool stopped, and the counters show how many requests were used. Lower down, it gives the evidence, the CSS selector, and a ready-to-run Python script.

On screen: the interface, a real run (see the video at 9:04).

### 15. Layer 2: JSON hidden inside the page  (9:29 in the video)

- Modern sites ship their data in <script> tags
- extract_blobs() finds and parses them
- find_in_json() walks every branch
- Result: a JSON path like product.price

Layer two. Many modern sites send their data as JSON inside a script tag, then JavaScript draws the page. The value is already in what we downloaded, just not in the visible text. Extract blobs finds those blocks and parses them. Then find in JSON walks the whole structure, like exploring folders: for a dictionary it visits every key, for a list every item, and when a value matches the needle, it records the path, for example product dot price. Still one request, still no browser.

Code: `finder/l2_embedded.py` lines 78-97

```python
def find_in_json(data: Any, needle: Needle, source: str = "", mode: str = "value") -> list[JsonHit]:
    """Every JSON path that matches. mode: "value" (default), "cents" (2490 for 24.90) or "key" (a field name)."""
    hits: list[JsonHit] = []

    def walk(node: Any, path: str, depth: int) -> None:
        if len(hits) >= MAX_HITS or depth > MAX_DEPTH:
            return
        if isinstance(node, dict):
            for key, value in node.items():
                child = f"{path}.{key}" if path else str(key)
                if mode == "key" and needle.matches_key(key):
                    hits.append(JsonHit(source, child, _short(value), approx="key"))
                walk(value, child, depth + 1)
        elif isinstance(node, list):
            for index, value in enumerate(node):
                walk(value, f"{path}[{index}]", depth + 1)
        elif mode == "value" and needle.matches_scalar(node):
            hits.append(JsonHit(source, path, node))
        elif mode == "cents" and needle.matches_cents(node):
            hits.append(JsonHit(source, path, node, approx="cents"))
```

### 16. Layer 3: watch the network once  (10:09 in the video)

- Selenium opens Chrome or Edge, invisible (headless)
- The performance log lists every request
- Keep only XHR / Fetch calls (APIs)
- Read each answer, rank: needle first, GET first

Layer three is the most interesting one. Sometimes the value is in neither the HTML nor the embedded JSON. The page loads, then asks a hidden API for the price. To see that, the tool opens a real browser with Selenium, invisible, which is called headless. The browser keeps a performance log: the list of every network request. This function reads that log and keeps only the calls made by JavaScript, called XHR or Fetch. Those are the hidden APIs. Then each answer is read, and the calls are ranked: the one containing the needle first, GET before POST, JSON first.

Code: `finder/l3_network.py` lines 52-75

```python
def parse_performance_log(entries: list[dict]) -> list[Candidate]:
    """Selenium's performance log -> the XHR/Fetch calls that got an answer."""
    requests: dict[str, dict] = {}
    for entry in entries:
        try:
            message = json.loads(entry["message"])["message"]
        except (KeyError, ValueError, TypeError):
            continue
        params = message.get("params", {})
        request_id = params.get("requestId")
        if not request_id:
            continue
        if message.get("method") == "Network.requestWillBeSent":
            request = params.get("request", {})
            requests[request_id] = {"url": request.get("url", ""), "method": request.get("method", "GET"),
                                    "headers": request.get("headers", {}), "post": request.get("postData"),
                                    "type": params.get("type"), "status": None, "mime": ""}
        elif message.get("method") == "Network.responseReceived" and request_id in requests:
            response = params.get("response", {})
            requests[request_id]["status"] = response.get("status")
            requests[request_id]["mime"] = response.get("mimeType", "")
            requests[request_id]["type"] = params.get("type") or requests[request_id]["type"]
    return [Candidate(r["url"], r["method"], int(r["status"]), r["mime"], rid, r["headers"], r["post"])
            for rid, r in requests.items() if r["type"] in API_TYPES and r["status"] is not None]
```

### 17. capture(): load once, wait for the value  (10:55 in the video)

- driver.get(url): one page load
- Wait until the needle is on screen (max 15 s)
- One scroll for lazy lists
- Bot wall seen? stop. Always quit the browser.

Capture is the browser part. It loads the page once. Then it waits, checking the visible text four times a second, until the needle appears, at most fifteen seconds. If not, it scrolls once to the bottom, because some lists load only when you scroll. If the rendered page is a bot wall, it records that and the tool will stop. Then it reads the network log and ranks the calls. And in all cases, the finally block closes the browser.

Code: `finder/l3_network.py` lines 228-250

```python
        driver.get(url)
        if clicks:
            sleep(1.0)                                   # let the page build its buttons first
            _do_clicks(driver, clicks, result, sleep)
        deadline = time.monotonic() + wait_seconds
        scrolled = False
        text = ""
        while True:                                      # explicit wait: until the needle is on screen
            text = driver.execute_script("return document.body ? document.body.innerText : ''") or ""
            if needle.search(text):
                result.needle_in_rendered = True
                break
            if time.monotonic() >= deadline:
                if scrolled:
                    break
                scrolled = True                          # one scroll to the bottom: lazy / infinite lists load there
                driver.execute_script("window.scrollTo(0, document.body ? document.body.scrollHeight : 0)")
                deadline = time.monotonic() + min(4.0, wait_seconds)
                continue
            sleep(0.25)
        if not result.needle_in_rendered and isinstance(text, str):
            result.blocked = blocks.detect_block(200, {}, text)
        candidates = parse_performance_log(driver.get_log("performance"))
```

### 18. Layer 3 in the interface  (11:31 in the video)

- Scene 3: the price is not in the HTML
- The API is found, then called with plain requests
- Faster than the browser, needs no browser

Scene three shows it. The price is not in the HTML. The browser opened once, the tool found the hidden API, then called it again with a simple request, without any browser. The counters show it is many times faster. The generated script calls that API directly.

On screen: the interface, a real run (see the video at 11:31).

### 19. Safe clicks: never buy, never sign in  (11:53 in the video)

- Some values appear only after a click
- You name the button (CSS selector), max 3
- Refused: forms, submit, links to other pages
- Refused: buy, pay, delete, login, subscribe...

Some values appear only after a click, like a Show price button. The tool can click, but only what you name, at most three times, and only if click refusal returns nothing. Look at the checks: an invisible element is refused. A form field or a submit button is refused: the tool never fills or submits forms. A link to another page is refused, because that page needs its own robots check. And any button whose text contains a risky word, buy, pay, delete, login, subscribe, and many more, also in French, is refused. When in doubt, refuse.

Code: `finder/l3_network.py` lines 124-145

```python
def click_refusal(info: dict | None) -> str | None:
    """Why this element must NOT be clicked (None = safe). Conservative on purpose: when in doubt, refuse."""
    import re
    if not info:
        return "no element matches this selector"
    if not info.get("visible"):
        return "the element is not visible (a person could not click it)"
    tag, kind = info.get("tag", ""), info.get("type", "")
    if tag in ("input", "select", "textarea") or kind in ("submit", "password", "file", "image", "reset"):
        return f"a form field or submit control (<{tag} type={kind or '-'}>): the tool never fills or submits forms"
    if tag == "button" and info.get("inForm") and kind != "button":
        return "a button inside a form that submits it: the tool never submits forms"
    if tag not in _SAFE_TAGS and info.get("role") not in ("button", "tab", "link", "menuitem"):
        return f"<{tag}> is not an ordinary clickable element"
    href = (info.get("href") or "").strip().lower()
    if href and not (href.startswith("#") or href.startswith("javascript:")):
        return "a link that navigates to another page: every page needs its own robots.txt check, so give that URL instead"
    words = f" {info.get('text', '')} {info.get('label', '')} ".lower()
    for word in _RISKY_WORDS:
        if re.search(r"(?<![a-z])" + re.escape(word), words):
            return f"it looks like an action with consequences ('{word}'): the tool only opens read-only content"
    return None
```

### 20. Safe clicks in the interface  (12:41 in the video)

- Scene 4: Show price is clicked
- Buy is refused, with the reason

Scene four. The tool was asked to click two buttons. Show price was clicked, and the value appeared. Buy was refused, and the warning says why. This is exactly the behaviour a professor wants to see: the tool can interact with a page, but it cannot do anything with consequences.

On screen: the interface, a real run (see the video at 12:41).

### 21. Replay: call the API without the browser  (13:04 in the video)

- Cookies are cleared before every call
- Try with no extra header first
- Else the browser's headers, minus cookies and tokens
- Then remove headers one by one: keep the minimum

Once the hidden API is found, replay calls it again with the requests library, without a browser. Look at attempt: before every call, the cookie jar is cleared. A replay must never carry a session, so we never use someone's login. Only GET is replayed, never POST, because a POST can change something on the server. First try with no extra header. If that fails, try with the browser's headers, but cookies, tokens and browser internals are never copied. Then headers are removed one by one, to keep only the minimum really needed.

Code: `finder/l4_replay.py` lines 40-56, 72-81

```python
    if candidate.method != "GET":
        return ReplayResult(False, note=f"{candidate.method} calls are not replayed yet (only GET).")

    delay = config.DELAY_SECONDS if delay is None else delay
    used = 0

    def attempt(extra: dict):
        nonlocal used
        sleep(delay)
        used += 1
        jar = getattr(session, "cookies", None)
        if jar is not None:                                    # a requests.Session remembers cookies: forget them,
            jar.clear()                                        # a replay must never carry a session along
        started = time.perf_counter()                          # fine clock: a fast call is a few milliseconds
        response = session.get(candidate.url, timeout=config.TIMEOUT,
                               headers={"User-Agent": config.USER_AGENT, **extra}, allow_redirects=False)
        return response, time.perf_counter() - started                # a redirect is never followed unchecked
# ...
    response, seconds = attempt({})
    if good(response):
        return result(True, response, seconds, {})
    if response.status_code == 429:
        return result(False, response, 0.0, {}, "429 too many requests: stopped. Wait before trying again.")

    full = replayable_headers(candidate.request_headers)
    if not full or used >= max_requests:
        return result(False, response, 0.0, {}, f"Answered {response.status_code} without extra headers.")
    response, seconds = attempt(full)
```

## Safety

### 22. blocks.py: recognising a bot wall  (13:46 in the video)

- Cloudflare, captcha, DataDome, Akamai...
- Looks at status, headers and known markers
- A big normal page is not a wall
- Result: verdict blocked, the tool stops

Some sites protect themselves with a challenge page: Cloudflare, a captcha, prove you are human. Detect block recognises those pages, from a special header, the status code, and known words in a small page. Why does it matter? Without it, the tool would say the value is not in the page, open a browser, and push you to fight the protection. With it, the honest answer is: this site does not want robots here. The tool stops, it asked the wall only once, and it never retries.

Code: `finder/blocks.py` lines 28-42

```python
def detect_block(status: int, headers, text: str) -> str | None:
    """The name of the protection if this response is a bot wall, else None."""
    headers = {str(k).lower(): str(v).lower() for k, v in (headers or {}).items()}
    if headers.get("cf-mitigated") == "challenge":
        return "Cloudflare challenge"
    lowered = text[:_SMALL_PAGE * 2].lower()
    if status not in _BLOCK_STATUS and len(text) > _SMALL_PAGE:
        return None
    for name, markers in _MARKERS:
        if any(marker in lowered for marker in markers):
            weak = name in _WEAK                           # words a normal page can also contain (a login form)
            if weak and status == 200 and len(text) > _WEAK_SMALL_PAGE:
                continue
            return name
    return None
```

## The brain

### 23. triage.py: the order of everything (1)  (14:26 in the video)

- Needle, then robots.txt
- Pause, then download the page
- Redirect forbidden? Login? Wall? stop
- Not 200? stop and explain

Now the brain: triage dot py. The run function is the ladder written as code. It builds the needle. It calls the legal check, and if robots says no, it returns the verdict refused immediately. It pauses, then downloads the page. A redirect to a forbidden address: refused. A redirect to a sign-in page: login wall. Notice that every exit returns a Verdict object with the reason, the evidence and the number of requests used. Nothing fails silently.

Code: `finder/triage.py` lines 267-273, 278-293

```python
    needle = Needle(needle_text)
    decision = legal.check(url, session, sleep=sleep)
    used = 1                                                    # the robots.txt request
    warnings = [] if decision.terms_reviewed else ["Terms of use not reviewed for this site: read them yourself."]
    if not decision.allowed:
        return Verdict(url, needle_text, "refused", f"Stopped: {decision.reason}.", legal_reason=decision.reason,
                       warnings=warnings, requests_used=used)
# ...
    sleep(max(config.DELAY_SECONDS, decision.crawl_delay or 0))   # be polite: pause before the page
    try:
        fetched = fetch.fetch_page(session, url, sleep)
    except requests.RequestException as error:
        return Verdict(url, needle_text, "error", f"The page could not be downloaded ({type(error).__name__}).",
                       legal_reason=decision.reason, warnings=warnings, requests_used=used + 1)
    used += fetched.requests_used
    if fetched.refused:
        return Verdict(url, needle_text, "refused",
                       f"Stopped: the page redirects to {fetched.url}, which is {fetched.refused.reason}.",
                       legal_reason=fetched.refused.reason, warnings=warnings, requests_used=used)
    if fetched.url != url:
        warnings.append(f"Redirected to {fetched.url} (allowed by its robots.txt).")
    if blocks.login_redirect(url, fetched.url):
        return Verdict(url, needle_text, "login_wall", RECOMMENDATION["login_wall"],
                       [f"The page redirects to a sign-in address: {fetched.url}"], warnings, decision.reason, used)
```

### 24. triage.py: the order of everything (2)  (15:05 in the video)

- Layer 1, then layer 2 (also in cents)
- Login form? stop
- No browser allowed: verdict L3_L4
- Else the browser layers

Then the layers, in order. Layer one, search HTML: if found, return L1 with a selector and a script. Else layer two, search embedded, also trying cents. If found, return L2. If the page is a sign-in form, stop with login wall. If you did not allow the browser, the verdict is L3 or L4: the value needs JavaScript, run again with the browser. Otherwise, the browser layers run. You can see the cheapest-first principle directly in the order of these lines.

Code: `finder/triage.py` lines 343-344, 352-358, 373-385

```python
    l1 = search_html(text, needle) if match == "value" else L1Result(False)      # a field name is not on screen
    if l1.found:
# ...
        return Verdict(url, needle_text, "L1", RECOMMENDATION["L1"], evidence, warnings, decision.reason, used,
                       selector=first.selector, python_code=code, **extra)

    l2 = search_embedded(text, needle, match)
    if not l2.found and match == "value":
        l2 = search_embedded(text, needle, "cents")                # 24.90 stored as 2490 inside the page data
    if l2.found:
# ...
    if blocks.login_form(text):
        return Verdict(url, needle_text, "login_wall", RECOMMENDATION["login_wall"],
                       ["The page is a sign-in form (a password field) and the value is not on it."], warnings,
                       decision.reason, used, **extra)
    searched = (f"Searched the HTML (text and attributes), {l2.blobs_scanned} embedded JSON document(s) and the "
                f"script text: no match.")
    use_browser = use_browser or bool(clicks)                    # asking for clicks means asking for the browser
    if not use_browser:
        return Verdict(url, needle_text, "L3_L4", RECOMMENDATION["L3_L4"], [searched], warnings, decision.reason, used,
                       **extra)

    base = dict(url=url, needle=needle_text, warnings=warnings, legal_reason=decision.reason)
    verdict = _browser_layers(base, url, needle, session, sleep, used, capture_fn, replay_fn, match, clicks)
```

### 25. Browser layers: two more checks before calling the API  (15:46 in the video)

- The API has its own robots.txt: checked
- Forbidden: verdict api_forbidden, never called
- POST: listed, never sent
- GET: replayed, speed compared

In the browser layers, two more safety checks. The hidden API may live on another host or another path, so it gets its own robots check. If it is forbidden, the verdict is API forbidden, and the API is never called. If the call is a POST, it is shown to you but never sent. Only a GET is replayed. When the replay works, the verdict is L3, with the speed compared to the browser.

Code: `finder/triage.py` lines 141-148, 150-152, 157-160, 167-169

```python
    sleep(config.DELAY_SECONDS)
    api_decision = legal.check(best.url, session, sleep=sleep)    # the API has its own robots.txt (other host? other path?)
    used += 1
    verdict_base["requests_used"] = used
    if not api_decision.allowed:
        evidence.append(f"The API itself is off limits: {api_decision.reason}. It was NOT called.")
        return Verdict(**verdict_base, layer="api_forbidden", recommendation=RECOMMENDATION["api_forbidden"],
                       evidence=evidence, endpoint=best.url, browser_seconds=capture.seconds)
# ...
    if best.method != "GET":                                      # never send a POST: it may change something
        evidence.append(f"{best.method} call: not replayed (the tool only sends GET).")
        verdict = Verdict(**verdict_base, layer="L3_post", recommendation=RECOMMENDATION["L3_post"], evidence=evidence,
# ...
    replay = (replay_fn or l4_replay.replay)(best, needle, session, sleep, max(1, config.MAX_REQUESTS - used))
    verdict_base["requests_used"] = used + replay.requests_used
    if not replay.ok:
        evidence.append(f"Replay without a browser failed: {replay.note}")
# ...
    verdict = Verdict(**verdict_base, layer="L3", recommendation=RECOMMENDATION["L3"], evidence=evidence,
                      endpoint=best.url, headers=replay.headers, browser_seconds=capture.seconds,
                      replay_seconds=replay.seconds, speedup=speedup)
```

## Official doors

### 26. After a stop: the door the site opens on purpose  (16:18 in the video)

- Never re-touch the wall
- Known publishers' RSS feeds, or /rss.xml /feed /rss
- Each feed gets its own robots.txt check
- Max 3 feeds; API pages only listed (your own key)

Version zero point four added official doors. When a site stops us, with robots or a captcha, many publishers still offer a door for programs: an RSS feed, a list of their latest articles made to be read by software. Look does not touch the wall again. It uses a table of known publishers, or the usual feed addresses. Each feed is checked with its own robots dot T X T, at most three feeds are read, and it stops as soon as the value is found. Official API pages are only listed, because they need your own key. The tool never registers and never uses a key it was not given.

Code: `finder/doors.py` lines 151-163, 168-178

```python
def look(url: str, needle: Needle, session, sleep=time.sleep, sitemaps: list[str] | None = None) -> DoorResult:
    """Find and read the official doors of the site of `url`. Polite: at most MAX_FETCHES feeds."""
    result = DoorResult()
    seen: set[str] = set()
    for kind, door_url, label in known_for(url):
        if door_url not in seen:
            seen.add(door_url)
            result.doors.append(Door(kind, door_url, label))
    if not result.doors:                                             # unknown site: try the usual feed addresses
        parts = urlsplit(url)
        for path in CONVENTIONAL:
            guess = f"{parts.scheme}://{parts.netloc}{path}"
            result.doors.append(Door("feed", guess, "conventional feed address (guess)"))
# ...
    fetches = 0
    for door in result.doors:
        if door.kind == "api":
            door.status = "needs_key"
            door.note = "Needs a key of your own. The tool never registers for you and never uses a key it was not given."
        elif door.kind == "feed" and fetches < MAX_FETCHES:
            fetches += 1
            result.requests_used += _look_at_feed(door, needle, session, sleep)
            if door.status == "found":
                break                                                # the answer is in hand: stop asking
    return result
```

### 27. The New York Times example  (17:04 in the video)

- nytimes.com answers robots with a captcha
- The tool stops: blocked
- Then reads the Times' own RSS feed
- Teal result: found through the official door

This is a real run on the New York Times. The website answers our robot with a captcha page. A normal scraper would try to beat it, with proxies or a fake browser. This tool stops. Then it opens the door the Times publishes on purpose, its RSS feed, which its robots file allows, and finds the headline there, in a few requests. The warning reminds you that the feed has its own terms of use.

On screen: the interface, a real run (see the video at 17:04).

### 28. Google: robots.txt says no  (17:36 in the video)

- Disallow: /search for every robot
- Nothing downloaded except robots.txt
- The official way: Google's search API, with your own key

And Google search. Google's robots file forbids the search page for every robot. So the tool downloads nothing except robots dot T X T, and stops, in red. The official door is listed: Google's programmable search API, which needs your own key. A red result is not a failure. It is the tool doing exactly what it was built to do.

On screen: the interface, a real run (see the video at 17:36).

## The interface

### 29. The web interface (demo/ui.py)  (18:04 in the video)

- A small server on 127.0.0.1 only
- POST /run: only from our own page
- Host and Origin checked: other websites refused
- JSON only

The web interface is a small Python server in demo slash U I dot py. It listens only on your own computer, 127 point 0 point 0 point 1. The page sends a POST to slash run with the address and the needle, and receives the verdict as JSON. Look at the security check: the Host and Origin headers must be our own page. Without it, any website you visit could make your computer fetch addresses through our tool.

Code: `demo/ui.py` lines 108-123

```python

    def do_POST(self):
        if self.path != "/run":
            return self._send(404, "not found", "text/plain")
        # Only our own page may use this: another website must not be able to make your computer fetch URLs.
        port = self.server.server_address[1]
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        origin = self.headers.get("Origin")
        if self.headers.get("Host") not in hosts or (origin and origin not in {f"http://{h}" for h in hosts}):
            return self._send(403, json.dumps({"error": "forbidden origin"}), "application/json")
        if not (self.headers.get("Content-Type") or "").startswith("application/json"):
            return self._send(415, json.dumps({"error": "JSON only"}), "application/json")
        try:
            payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        except ValueError:
            return self._send(400, json.dumps({"error": "bad request"}), "application/json")
```

### 30. The page you show the professor  (18:37 in the video)

- Guided tour: 10 scenes, arrow keys, R to run
- Try it yourself: your own URL and value
- Scoreboard: everything run this session

This is the page you show in class. The guided tour has ten scenes: press the right arrow for the next scene and R to run it. Try it yourself lets you type any address and value, with example buttons that fill everything. The scoreboard counts what you ran. Presentation mode makes the text bigger.

On screen: the interface, a real run (see the video at 18:37).

## Quality

### 31. Tests, CI and the live campaign  (19:00 in the video)

- 230 automated tests (pytest)
- GitHub Actions on every push: Linux + Windows, Chrome + Edge, Docker
- Live campaign: 184 real URLs, results in benchmark/
- Writing the walkthrough found and fixed a bug

How do we know it works? There are 230 automated tests, run with pytest. Most use the local shop, so they need no internet. On every push to GitHub, continuous integration runs them on Linux and Windows, with Chrome and Edge, and builds the Docker image. Then a live campaign tested 184 real addresses, from sites made for practice to big production sites, and the results are saved in the benchmark folder. And while writing the code walkthrough, a bug in the terms reader was found and fixed, with a new test.

### 32. Docker: the same everywhere  (19:42 in the video)

- python:3.12-slim + Chromium + the tool
- Runs as a normal user, not root
- Published on 127.0.0.1 only
- docker compose up --build

Finally Docker. A container is a small isolated computer described by a text file, the Dockerfile. Ours starts from Python 3.12, installs Chromium and its driver for layer three, copies the tool and installs it. It creates a normal user, because a browser should not run as root. Inside the container, Chromium runs with its own sandbox disabled, since the container is the sandbox. To run everything: docker compose up, then open 127.0.0.1 port 8900.

Code: `Dockerfile` lines 1-24

```dockerfile
# Hidden API Finder in a container: the web interface, the demo shop and a headless Chromium for layer 3.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    UI_BIND=0.0.0.0 UI_NO_BROWSER=1 APIFINDER_NO_SANDBOX=1

# Chromium + its driver (layers 3 and 4 need a real browser, the rest does not)
RUN apt-get update \
 && apt-get install -y --no-install-recommends chromium chromium-driver fonts-liberation \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml requirements.txt README.md ./
COPY finder ./finder
COPY demo ./demo
RUN pip install .

# not root: a browser should not run as root, and the tool never needs it
RUN useradd --create-home finder
USER finder

EXPOSE 8900
# The interface (8900) and the demo shop (8800) both start here. Use the CLI with: docker run --rm IMAGE apifinder URL --needle VALUE
CMD ["python", "-m", "demo.ui"]
```

## How it was built

### 33. How the project was built, in steps  (20:23 in the video)

- 1-2  skeleton, robots.txt gate (permission first)
- 3-5  needle, L1, L2, triage, CLI, tests and CI
- 6-9  L3 network log, replay, local shop, interface
- 10-14 audits, 75 then 124 real sites
- 15-17 scripts, bot walls, safe clicks, terms, doors
- 18  interface, Docker, presentation

If the professor asks how you worked, tell the story in steps. First the skeleton, then the legal gate, because permission comes before any download. Then the needle and the two cheap layers, then the triage and the command line, with tests and continuous integration from the start. Then the hard part, layer three with the network log, and the replay. Then the local shop and the interface. Then audits and real websites. Then the old limits solved the legal way: bot walls, safe clicks, terms, official doors. And last, the interface, Docker and the presentation.

## Professor questions

### 34. Questions about the law  (21:09 in the video)

- Is it legal? robots.txt, no login, no bypass, public data, small volume
- robots.txt is not a law: true, it is the owner's stated wish; we respect it
- What about personal data (GDPR)? the tool takes one value, no accounts, no profiles

Now the questions your professor may ask. Is it legal? Answer: the tool only reads public pages that robots dot T X T allows, never logs in, never bypasses a protection, and sends very few requests. It also quotes the terms of use when you ask. A human still decides how the data is reused. Robots dot T X T is not a law? Correct, but it is the owner's public wish, and respecting it shows good faith. Personal data? The tool takes one value per page, no accounts and no profiles.

### 35. Questions about the technique  (21:52 in the video)

- Why not always Selenium? slow and heavy: only when needed
- How do you find the hidden API? Chrome DevTools performance log
- Why remove headers one by one? the minimal set, no cookies
- If the site changes? run again: the evidence shows which layer broke

Technical questions. Why not always use Selenium? Because a browser is slow and heavy: we use it only when the cheaper layers fail. How do you find the hidden API? With the performance log of Chrome DevTools, which lists every network call. Why remove headers one by one? To find the minimum the API needs, and never send cookies or tokens. What if the site changes? Run the tool again: the evidence shows which layer broke, and it generates a new script.

### 36. Questions about the project  (22:30 in the video)

- Which website? a triage tool, tested on 184 URLs
- What data? one value per page plus its evidence
- What for? price monitoring, competitor analytics
- Limits? one value, not whole datasets

Project questions. Which website do you scrape? The tool is a triage, so it is not tied to one site: it was tested on 184 real addresses and on a local shop. What data? One value per page, plus the proof of where it comes from. What for? Price monitoring and competitor analytics: the generated script can run every day and fill a table. Limits? It finds one value per page, not whole datasets, and feed licences and terms are shown to a human, not judged by the tool.

## Conclusion

### 37. A scraper that knows when to stop  (23:12 in the video)

- Ask first. Take the cheapest legal route. Keep the evidence.
- When the answer is no, use the door the site opened itself.
- Next: docs/PRESENTATION_7MIN.md and the deck

To conclude. This project is a scraper that knows when to stop. It asks first, takes the cheapest legal route, keeps the evidence, and when the answer is no, it uses the door the site opened itself. Now open the seven-minute presentation guide and the slides in the docs folder, run the guided tour once on your own network, and you are ready. Good luck with your presentation.

## More questions the professor may ask

Short answers you can say in one breath. Read them aloud once.

**What is web scraping?**  
A program that downloads web pages and extracts data from them, instead of a person copying it by hand.

**What is the difference between scraping and an API?**  
An API is a door made for programs: structured data, documented. Scraping reads pages made for humans. This tool prefers the API whenever one exists, even a hidden one.

**What is a hidden API?**  
An address the page's own JavaScript calls to get its data (usually JSON). It is not documented, but your browser calls it every time you open the page.

**Is calling a hidden API allowed?**  
The tool checks the API address against robots.txt before calling it (verdict api_forbidden if not), uses GET only, never copies cookies or tokens, and pauses between calls. It is the same request your browser makes, at a human pace.

**Why requests + BeautifulSoup and not Scrapy?**  
The tool fetches one page and a few extra requests, not a whole site. Scrapy is made for crawling many pages; here it would add complexity without benefit.

**Why Selenium and not Playwright?**  
Selenium gives access to the Chrome DevTools performance log with Chrome and Edge, which are already installed on most computers. Playwright would also work; the choice was simplicity and availability.

**What is headless?**  
A browser running without a window. Same engine, nothing shown on screen.

**What is the performance log?**  
A log kept by Chrome DevTools with every network event (request sent, response received). The tool reads it to see the calls the page made.

**Why rank GET before POST?**  
A GET only reads. A POST can change something on the server (an order, a form). The tool never sends POST; it only shows it to you.

**Why clear cookies before a replay?**  
A cookie can carry a session (being logged in). Replaying with it would use someone's identity. The project rule is: no login, no cookies.

**What is a User-Agent?**  
A header that says which program makes the request. Ours says ApiFinder with the project address, instead of pretending to be Chrome.

**Why a pause of 2 seconds?**  
To never load a server. A person clicking does not make 10 requests per second, so neither does the tool. configure() refuses less than 1 second.

**What is Crawl-delay?**  
A line in robots.txt where the owner asks for a pause between pages. The tool respects the larger of its own delay and that value.

**What does the tool do with a captcha?**  
It recognises the page (blocks.py), stops with the verdict blocked, and never retries. Solving or bypassing a captcha would defeat a protection the owner chose.

**What is an RSS feed?**  
An XML file listing a site's latest items (title, link, summary), published on purpose so that programs and news readers can follow the site.

**Why only 3 feeds?**  
Politeness: the tool must not turn a refusal into many requests. Three addresses cover the known feed plus the usual guesses.

**Why are API doors only listed?**  
Official APIs need a key tied to a person who accepts their terms. The tool never registers and never uses a key it was not given: that decision belongs to a human.

**What does the terms reader do?**  
It finds the terms of use page (if robots.txt allows it), and quotes the sentences about robots, scraping or automated access. It does not judge the law: it shows the sentences to a human.

**What is the needle exactly?**  
The value you can see on the page, typed by you. The tool searches for it in every layer. Numbers are matched in all usual formats; short values are refused to avoid accidental matches.

**What if the value appears several times?**  
The tool reports how many matches, and the CSS selector says how many elements it selects, so you know if it is a list.

**What is a CSS selector?**  
A short address of an element in the page, like div.price > span. The generated script uses it to find the value again.

**What is JSON?**  
A text format for data: names and values, lists and objects. APIs and embedded page data use it.

**What is a JSON path?**  
The way to a value inside JSON, like product.variants[1].price. The script follows it.

**What is the verdict?**  
The result of a run: which layer worked or why it stopped, with evidence, warnings, the number of requests, and a ready script.

**How many requests does a run use?**  
Usually 2 (robots.txt + page) for L1 or L2. A browser run adds the page load, the API robots check, and a few replay calls. The interface shows the exact count.

**What does the batch mode do?**  
It reads a CSV of many pages and runs the triage on each, reading each site's robots.txt once (it is cached for an hour).

**How are the tests organised?**  
Pure functions are tested offline (robots parsing, needle, JSON walk). The layers are tested against the local shop over real HTTP. Browser tests run when RUN_BROWSER_TESTS=1 and in CI.

**Why a local shop?**  
To test every case (static, embedded, hidden API, click, robots, bot wall, feed) without touching anyone's website, and to make the demo work without internet.

**What is CI?**  
Continuous integration: GitHub runs all tests automatically on every push, on Linux and Windows, with Chrome and Edge, and builds the Docker image.

**Why Docker?**  
One command gives the same Python, the same Chromium and the same tool on any computer. The grader does not need to install anything else.

**Why does the container run Chromium without its sandbox?**  
Chrome's sandbox needs kernel features a container does not give to a normal user. The container itself is the isolation; the variable APIFINDER_NO_SANDBOX is set only in the Dockerfile.

**What did you find hardest?**  
Layer 3: reading the network log, getting response bodies, and making the replay keep only the necessary headers without cookies.

**What would you add next?**  
Scheduling the generated script and storing values over time (a price history), and more known publishers in the doors table.

**What are the limits?**  
One value per page, not whole datasets. POST APIs are shown, not replayed. Terms and feed licences are quoted for a human to decide.

## Where to go next

- [PRESENTATION_7MIN.md](PRESENTATION_7MIN.md) and the deck: the 7-minute talk.
- [CODE_WALKTHROUGH.md](CODE_WALKTHROUGH.md): every file, line by line (four long chapters).
- [BEGINNER_PACK.md](BEGINNER_PACK.md): concepts, setup, tests, glossary.
