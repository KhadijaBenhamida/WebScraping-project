# Chapter C: the brain (triage), official doors, terms reader, batch and command line

This chapter explains five files, line by line:

| File | Lines | Job in one sentence |
|---|---|---|
| `finder/triage.py` | 393 | The brain. Runs the steps in order, stops at the first answer, returns one `Verdict`. |
| `finder/doors.py` | 201 | After a stop, looks for the doors the site opened for programs (RSS/Atom feeds, official API pages). |
| `finder/terms.py` | 86 | Finds the "terms of use" page and quotes the sentences about robots and scraping. |
| `finder/batch.py` | 98 | Runs the triage on many pages listed in a CSV file. |
| `finder/cli.py` | 111 | The command line: reads your options, calls the brain, prints, returns an exit code. |

Read chapter A first (`legal.py`, `fetch.py`, `blocks.py`, `needle.py`, `report.py`) and chapter B (`l1_html.py`,
`l2_embedded.py`, `l3_network.py`, `l4_replay.py`). This chapter uses them as tools.

## Words you need (one line each)

- **needle**: the value you can see on the page and want to find (for example `1499`, or a title).
- **verdict**: the final answer of the tool. A Python object (`Verdict`) that says which "layer" works, with evidence and advice.
- **ladder / layers**: the ways to get a value, from cheapest to most expensive. L0 robots.txt, L1 raw HTML, L2 JSON embedded in the page, L3 hidden API, L4 real browser. The tool climbs the ladder and stops at the first step that works.
- **robots.txt and the "robots gate"**: robots.txt is a text file at `site/robots.txt` where the owner says which paths robots may not fetch. The "gate" is our check of that file before any page is downloaded (layer L0, `legal.py`).
- **bot wall**: a page like "Just a moment..." (Cloudflare) or a captcha that a site shows to robots instead of the real content.
- **login wall**: the content is only for logged-in people.
- **RSS and Atom**: two XML formats a publisher uses to publish a list of its latest items (title, link, short text) for programs. An RSS list item is `<item>`, an Atom list item is `<entry>`.
- **sitemap**: a file that lists the pages of a site. robots.txt often points to it with a `Sitemap:` line.
- **exit code**: a small number a program gives back to the terminal when it ends. `0` means "OK". Other numbers mean something else. Scripts and CI read it.
- **HTTP status**: the number in a server answer. 200 OK, 401 asks for credentials, 403 forbidden, 404 not found, 429 too many requests, 503 busy.
- **request budget**: a limit on how many requests one run may send.
- **dataclass**: a Python shortcut for a class that only holds named fields.
- **door**: in this project, a way the site itself publishes for programs (a feed, an official API).

## Python tricks used in this chapter

- `a or b`: use `a`, but if `a` is empty or `None` use `b`. Example: `session = session or make_session()`.
- f-string: `f"page {url}"` puts the value of `url` inside the text.
- `[*first, *second]`: build a new list with the items of both lists.
- `Verdict(**base, layer="L4")`: `**base` spreads a dictionary into named arguments, as if you typed `url=..., needle=...`.
- `getattr(obj, "name", default)`: read an attribute, or use the default if it does not exist. The tests give very simple fake objects, so the code asks politely.
- `field(default_factory=list)`: every new object gets its OWN empty list (a plain `= []` would be shared by all objects).
- `lambda s: None`: a tiny function that does nothing. Tests use it as a "sleep" that does not sleep.
- `next((x for x in items if cond), None)`: the first item that satisfies the condition, or `None`.

## History: where these files come from (CHANGELOG.md)

| Version | What it added to these files |
|---|---|
| 0.1.0 | First version: legal gate, L1, L2, L3, L4, benchmark, local demo shop, visual page, CI. The first triage pipeline and command line were built in Part 4 (see `docs/CODE_WALKTHROUGH.md`). |
| 0.2.0 | The `blocked` verdict (bot-wall detection), `L3_post`, ready-to-run scripts and `curl`, paging hints, feeds and sitemaps as hints, **batch mode** (`batch.py`), the `apifinder` command, `--contact --delay --timeout --max-requests`, one retry after 502/503/504. |
| 0.3.0 | `login_wall`, `--match key`, prices in cents, `--click`, **terms reader** (`terms.py`, `--check-terms`). |
| 0.4.0 | **Official doors** (`doors.py`, `--doors`) and the `official_feed` verdict. Real example: nytimes.com shows a captcha page to robots, but its RSS feed is allowed and contains the headline. |

---

# 1. `finder/triage.py` (the decision pipeline)

## What this file is for

This file is the brain. You give it a URL and a needle. It checks robots.txt, downloads the page politely, and tries the
cheapest layer first. It stops at the first layer that finds the needle, or at the first reason to stop, and it returns
one `Verdict` object. It also decides what to do after a stop (look for an official feed) and whether to read the terms of use.

## The big picture (read this before the code)

```
URL + needle
  |
  v
Needle() valid?               no -> ValueError (nothing was sent yet)
  |
L0 robots.txt allows it?      no -> refused
  |
download the page             network error -> error ; redirect to a forbidden address -> refused
  |
redirect to a sign-in page?   -> login_wall
a file or a huge answer?      -> error
a bot-protection page?        -> blocked
status 401?                   -> login_wall
any other status but 200?     -> error
the URL itself is JSON?       -> api_direct  (or not_found)
  |
(--check-terms: read the terms page)
L1 value in the HTML?         -> L1
L2 value in embedded data?    -> L2
a sign-in form, no value?     -> login_wall
no --browser?                 -> L3_L4  ("run again with --browser")
  |
browser step (L3 / L4):       error | blocked | L4 | not_found | api_forbidden | L3_post | L3
  |
(--doors, only after blocked or refused)  -> official_feed, if the publisher's own feed has the value
```

## Walk through the code

### 1.1 The top of the file: imports

```python
import json
import time
from dataclasses import asdict, dataclass, field

import requests

from . import blocks, config, doors as official, fetch, hints, l3_network, l4_replay, legal, snippet, terms
from .l1_html import search_html
from .l1_html import L1Result
from .l2_embedded import _short, find_in_json, search_embedded
from .needle import Needle
```

- `json` reads JSON text. `time` gives `time.sleep` (the pause). `asdict` turns a dataclass into a normal dictionary. `requests` is the HTTP library.
- `from . import ...` means "from this same package (`finder`)". The brain imports almost every other module: it is the glue.
- `doors as official` imports `doors.py` under the name `official`, so the code reads `official.look(...)`.
- `search_html` is layer L1, `search_embedded` and `find_in_json` are layer L2. `_short` shortens a long value for display.
- `Needle` is the class that knows how to match a value like `1499` in many formats (chapter A).

### 1.2 `RECOMMENDATION`: one advice sentence per verdict

```python
RECOMMENDATION = {
    "L1": "The value is in the raw HTML: requests + BeautifulSoup is enough. No browser needed.",
    "L2": "The value is in JSON embedded in the page: parse that JSON. No browser, no HTML selectors.",
    "L2_raw": ("The value is in the page source, inside a <script> that is not clean JSON (for example JavaScript "
               "with unquoted keys): download the page and extract it with a regular expression. No browser needed."),
    "api_direct": "This URL is itself a JSON API: use requests and response.json(). No HTML, no browser.",
```

A dictionary from a verdict name to the sentence a human reads. The code later writes `RECOMMENDATION["L1"]` instead of
repeating the text. `L2_raw` is not a verdict of its own: it is a second text for L2 when the value is in a script that is not clean JSON.
The same dictionary also holds these two (lines 38 to 41):

```python
    "blocked": ("The site answered with a bot-protection page. Stop here: the tool never solves or bypasses these. "
                "Look for an official API, a data export, or ask the owner for permission."),
    "official_feed": ("The page itself is closed to robots and was left alone. But the publisher's OWN feed, which it "
                      "publishes for programs and robots.txt allows, contains your value. Use the feed, not the page."),
```

There is no entry for `refused` and `error`: their sentence contains a variable part (the reason), so the code builds it on the spot with an f-string.

### 1.3 The `Verdict` dataclass (the answer object)

```python
@dataclass
class Verdict:
    url: str
    needle: str
    layer: str                      # official_feed | refused | error | blocked | login_wall | L1 | L2 | api_direct | L3 | L3_post | L4 | api_forbidden | not_found | L3_L4
    recommendation: str
    evidence: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    legal_reason: str = ""
    requests_used: int = 0
    endpoint: str | None = None     # L3: the hidden API
    headers: dict = field(default_factory=dict)    # L3: the minimal headers it needs
    browser_seconds: float | None = None
    replay_seconds: float | None = None
    speedup: float | None = None
    method: str = "GET"                             # the hidden API's HTTP method
```

```python
    post_data: str | None = None                    # L3_post: the body the browser sent
    selector: str = ""                              # L1: CSS selector of the element holding the value
    json_path: str = ""                             # L2 / API: where the value sits inside the JSON
    python_code: str | None = None                  # a ready-to-run script for the layer that was found
    curl: str | None = None                         # the same call for a terminal (API layers)
    params: list[str] = field(default_factory=list)         # paging parameters seen in the API address
    alternatives: list[str] = field(default_factory=list)   # feeds / sitemaps found for free
    terms_url: str | None = None                    # the terms-of-use page the tool read (check_terms=True)
    terms_verdict: str = ""                         # prohibits | mentions | silent | unread | no_link
    terms: list[str] = field(default_factory=list)  # the sentences about automated access, quoted
    doors: list[dict] = field(default_factory=list)  # official feeds / APIs offered by the site after a stop
    stopped_by: str = ""                             # official_feed: why the page itself was not used (refused|blocked)
```

`@dataclass` writes the boring `__init__` for us. Each line is `name: type = default`. Fields without a default (`url`, `needle`, `layer`, `recommendation`) must be given. The rest are optional.

The fields in groups:

| Group | Fields | Meaning |
|---|---|---|
| Identity | `url`, `needle` | What was asked. |
| The answer | `layer`, `recommendation` | The verdict name (one of 14) and the sentence for a human. |
| Proof | `evidence`, `warnings`, `legal_reason` | Lines that prove it; things to be careful about; why robots.txt allowed or refused. |
| Cost | `requests_used` | How many requests the run counted. |
| Hidden API (L3) | `endpoint`, `headers`, `method`, `post_data`, `browser_seconds`, `replay_seconds`, `speedup` | The API found, the minimal headers it needs, GET or POST, and how much faster a direct call is than the browser. |
| Where the value is | `selector` (L1), `json_path` (L2 and API) | A CSS selector, or a path like `offers.price` inside JSON. |
| Ready to use | `python_code`, `curl`, `params` | A script that works, the same call for a terminal, and paging parameters like `page=2`. |
| Free hints | `alternatives` | Feeds and sitemaps found without any extra request. |
| Terms | `terms_url`, `terms_verdict`, `terms` | Result of the terms reader. |
| Doors | `doors`, `stopped_by` | What the site offers for programs after a stop, and which stop (`refused` or `blocked`) it came from. |

Why the ORDER of the first fields matters: later the code builds verdicts WITHOUT field names, for example
`Verdict(url, needle_text, "login_wall", RECOMMENDATION["login_wall"], [..evidence..], warnings, decision.reason, used)`.
Python puts these values in field order: `url, needle, layer, recommendation, evidence, warnings, legal_reason, requests_used`.
If someone moved a field, these lines would silently put values in the wrong place.

### 1.4 The 14 verdicts

| Verdict | Meaning | Created at | Exit code |
|---|---|---|---|
| `refused` | robots.txt forbids the URL, or a redirect led to a forbidden address. Nothing was downloaded from there. | lines 272, 286 | 2 |
| `blocked` | The site answered with a bot-protection page (or the browser rendered one). The tool stops. | lines 305, 126 | 2 |
| `login_wall` | The content is behind a login (redirect to sign-in, HTTP 401, or a password form without the value). | lines 292, 309, 374 | 2 |
| `api_forbidden` | A hidden API has the value, but the API's own robots.txt forbids calling it. Not called. | line 147 | 2 |
| `api_direct` | The URL itself is JSON and the value is in it. | line 329 | 0 |
| `L1` | The value is in the raw HTML. | line 352 | 0 |
| `L2` | The value is in JSON embedded in the page (or in script text). | lines 364, 370 | 0 |
| `L3` | A hidden API returns the value, and a plain `requests` call proved it. | line 167 | 0 |
| `L3_post` | A hidden API returns it, but it is a POST. Never replayed. A script is given, not run. | line 152 | 0 |
| `L4` | Only a real browser can get it (the value shows up after JavaScript, no replayable API). | lines 129 to 132, 161 | 0 |
| `official_feed` | The page was refused or blocked, but the publisher's own feed has the value. | line 221 | 0 |
| `L3_L4` | Not in the HTML or embedded data. It arrives later by JavaScript: run again with `--browser`. | line 381 | 3 |
| `not_found` | The value is nowhere (in a JSON URL, or even in the browser-rendered page). | lines 336, 129 to 132 | 3 |
| `error` | Something failed: download error, a file or a huge answer, a bad status, a browser failure. | lines 120, 282, 298, 316 | 3 |

Exit codes come from the `EXIT` table in `cli.py` (section 5).

### 1.5 `make_session` and `_api_extras`

```python
def make_session() -> requests.Session:
    session = requests.Session()
    session.headers["User-Agent"] = config.USER_AGENT
    return session
```

A `requests.Session` reuses the connection between requests and remembers settings. Here it also carries our honest
`User-Agent` (the name the tool gives itself, with the project address). `config.USER_AGENT` is read when the function runs,
so a `--contact` given on the command line is already included. `legal.check` also stores its robots.txt cache on this session object (chapter A), which is why one session is shared in batch mode.

```python
def _api_extras(verdict: Verdict, path: str) -> Verdict:
    """Attach the paging hints and the ready-to-run code to a verdict that has an API address."""
    address = verdict.endpoint or verdict.url
    verdict.json_path = path
    verdict.params = hints.pagination(address)
    verdict.python_code = snippet.python_code(verdict.layer, verdict.url, endpoint=verdict.endpoint, path=path,
                                              headers=verdict.headers, method=verdict.method,
                                              post_data=verdict.post_data)
    verdict.curl = snippet.curl_command(address, verdict.headers, verdict.method, verdict.post_data)
    return verdict
```

- Used for `api_direct`, `L3` and `L3_post`: the three verdicts that point to an API.
- `address = verdict.endpoint or verdict.url`: a hidden API (L3) has an `endpoint`. For `api_direct` there is no endpoint, because the URL you gave IS the API.
- `hints.pagination(address)` lists paging parameters in the address (`page=2`, `limit=10`).
- `snippet.python_code(...)` writes a script a human can run. `snippet.curl_command(...)` writes the same call for a terminal. Both are in chapter A.
- It edits the verdict in place and returns it, so callers write `return _api_extras(verdict, path)`.

### 1.6 The cents warning

```python
_CENTS_WARNING = ("The value was matched as WHOLE CENTS ({value} for {needle}). That is right only if this site stores "
                  "prices in cents: check it on the page before you rely on it.")
_KEY_NOTE = "The needle was matched as a FIELD NAME (match=key): the evidence shows the value stored under it."


def _approx_warning(approx: str, value, needle) -> list[str]:
    if approx == "cents":
        return [_CENTS_WARNING.format(value=value, needle=needle.raw)]
    if approx == "key":
        return [_KEY_NOTE]
    return []
```

Some sites store 24.90 as the whole number 2490 (cents). The tool can match that way, but it is a guess, so it warns. `approx` says how the match
happened: `""` (exact value), `"cents"`, or `"key"` (the needle was a field name, not a value). The function returns a list of 0 or 1 warning, so callers can write `[*warnings, *_approx_warning(...)]` without an `if`.
`.format(value=..., needle=...)` fills `{value}` and `{needle}` in the text.

### 1.7 `triage()`: the public front door

```python
def triage(url: str, needle_text: str, session=None, sleep=time.sleep, use_browser: bool = False,
           capture_fn=None, replay_fn=None, match: str = "value", clicks: list[str] | None = None,
           check_terms: bool = False, find_doors: bool = False) -> Verdict:
    """Run the layers on `url`. Raises ValueError if the needle is too risky (empty, too short).
```

All arguments after `needle_text` are optional. The important ones:

| Argument | Meaning |
|---|---|
| `session` | The `requests` session. Tests pass a fake one. |
| `sleep` | The function used to pause. Tests pass `lambda s: None` so they run instantly. |
| `use_browser` | Allow layers L3/L4 (opens Chrome or Edge). |
| `capture_fn`, `replay_fn` | Replace the browser step and the replay step. Tests pass fakes, so no real browser is needed. |
| `match` | `"value"` (the needle is a value you see) or `"key"` (the needle is a field name inside JSON). |
| `clicks` | CSS selectors of read-only elements to click first (max 3, risky ones refused). |
| `check_terms` | Also read the terms of use. |
| `find_doors` | After a stop, look for the official feed. |

Passing the dangerous things (`session`, `sleep`, the browser) as arguments is called dependency injection. It is why the whole triage can be tested offline.

```python
    session = session or make_session()
    ctx: dict = {}
    verdict = _run(url, needle_text, session, sleep, use_browser, capture_fn, replay_fn, match, clicks,
                   check_terms, ctx)
    if find_doors and verdict.layer in ("blocked", "refused"):
        _open_doors(verdict, needle_text, session, sleep)
    report = ctx.get("terms")
    if report is not None:
        verdict.terms_url, verdict.terms_verdict, verdict.terms = report.url or None, report.verdict, report.sentences
        verdict.requests_used += ctx.get("terms_requests", 0)
        if report.note:
            verdict.warnings.append(report.note)
        if report.verdict == "prohibits":
            verdict.warnings.insert(0, "THE TERMS OF USE APPEAR TO FORBID AUTOMATED COLLECTION (see the quoted "
                                       "sentences). Do not reuse this data without the owner's permission.")
    return verdict
```

1. `session = session or make_session()`: use the given session, else make a normal one.
2. `ctx = {}` is a small notebook. `_run` can only return one `Verdict`, so it writes the terms report into `ctx` as a side note.
3. `_run(...)` does all the real work and returns the verdict (section 1.8).
4. Doors: only when the user asked (`find_doors`) AND the verdict is `blocked` or `refused`. Those are the two cases where the owner said "no robots here". `_open_doors` may change the verdict into `official_feed`.
5. Terms: if `_run` filled `ctx["terms"]`, copy its fields into the verdict, add the extra requests to `requests_used`, add the note as a warning, and, if the terms appear to forbid scraping, put a loud warning FIRST (`insert(0, ...)`).

### 1.8 `_run()`: the pipeline, step by step

Signature and first steps (lines 263 to 276):

```python
def _run(url, needle_text, session, sleep, use_browser, capture_fn, replay_fn, match, clicks, check_terms,
         ctx) -> Verdict:
    if match not in ("value", "key"):
        raise ValueError("match must be 'value' or 'key'")
    needle = Needle(needle_text)
    decision = legal.check(url, session, sleep=sleep)
    used = 1                                                    # the robots.txt request
    warnings = [] if decision.terms_reviewed else ["Terms of use not reviewed for this site: read them yourself."]
    if not decision.allowed:
        return Verdict(url, needle_text, "refused", f"Stopped: {decision.reason}.", legal_reason=decision.reason,
                       warnings=warnings, requests_used=used)
    if decision.signals:
        warnings.append(f"The site publishes usage preferences in robots.txt (Content-Signal: {decision.signals}). "
                        f"They are not rules for this tool, but respect them if you reuse the data.")
```

- Step 0a: a bad `match` value raises `ValueError` (the test `test_bad_match_mode_is_refused` checks it).
- Step 0b: `Needle(needle_text)` is built BEFORE any request. A needle that is empty or too short (like `19`) raises `ValueError` here, so a bad needle never costs a request. The CLI catches it and exits with 64.
- Step 1 (layer L0, the robots gate): `legal.check` returns a `Decision` with `allowed`, `reason`, `crawl_delay`, `terms_reviewed`, `sitemaps`, `signals`. It already counted as the first request: `used = 1`.
- `warnings`: starts with "Terms of use not reviewed" unless the host is in `config.ALLOWLIST` (only `127.0.0.1` and `localhost`, the local shop). Honest default: for any real site, a human must read the terms.
- If not allowed: return `refused` right now. The page is never downloaded. This is the strongest rule of the project.
- `decision.signals`: some sites write `Content-Signal:` lines (for example `ai-train=no`). They are not rules for this tool, but the tool shows them as a warning.

Download (lines 278 to 293):

```python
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

- Pause: 2 seconds by default (`config.DELAY_SECONDS`), or the site's `Crawl-delay` if it is longer. `decision.crawl_delay or 0` turns `None` into `0`.
- `fetch.fetch_page` downloads the page and follows redirects by hand, running the robots gate on every new address (chapter A). A network error (`requests.RequestException`) becomes an `error` verdict. The class name (`Timeout`, `ConnectionError`) is shown. It counts `used + 1` for the one attempt that failed.
- `used += fetched.requests_used`: the fetch counts its own GETs and redirect checks.
- `fetched.refused`: a redirect led to an address that robots.txt forbids. Verdict `refused`, with the reason of THAT address.
- If the final URL differs, add a warning: you did not get the page you typed.
- `blocks.login_redirect(url, fetched.url)`: if asking for the page ended on a sign-in address (`/login`, `/signin`...), the content is behind an account. Verdict `login_wall`. The tool never logs in.

Is it a page? (lines 294 to 317)

```python
    response = fetched.response
    problem = fetch.not_a_page(response)
    if problem:
        getattr(response, "close", lambda: None)()                 # do not download a file or a monster
        return Verdict(url, needle_text, "error", problem, legal_reason=decision.reason, warnings=warnings,
                       requests_used=used)
    text = fetch.decode(response)
    is_json = "json" in fetch.content_type(response)
    if not is_json:                                              # a protection page is recognised, never fought
        wall = blocks.detect_block(response.status_code, getattr(response, "headers", None), text)
        if wall and not (response.status_code == 200 and _has_needle(text, needle)):
            return Verdict(url, needle_text, "blocked", RECOMMENDATION["blocked"],
                           [f"The answer ({response.status_code}) looks like: {wall}."], warnings,
                           decision.reason, used)
    if response.status_code == 401:
        return Verdict(url, needle_text, "login_wall", RECOMMENDATION["login_wall"],
                       ["The server answered 401: it asks for credentials."], warnings, decision.reason, used)
    if response.status_code != 200:
        note = "A challenge or block is a signal to stop, not to bypass." if response.status_code in (403, 429) else ""
        if response.status_code == 202:
            note = ("202 means accepted but no content: some sites answer it to unknown robots while a bot check runs. "
                    "Stop here; do not retry in a loop.")
        return Verdict(url, needle_text, "error", f"The page answered {response.status_code}. {note}".strip(),
                       legal_reason=decision.reason, warnings=warnings, requests_used=used)
```

- `fetch.not_a_page` says "this is a file (PDF, image, zip) or bigger than 15 MB". Then the tool does not read it. `getattr(response, "close", lambda: None)()` closes the connection if it can (a real response can; a very simple test fake cannot, so the code falls back to a function that does nothing). With a real `requests.Session` the download used `stream=True` (`fetch.py`), so the body was not read yet: closing means a huge file is never downloaded.
- `fetch.decode(response)` turns bytes into text and tries UTF-8 first, so `£` and `€` are not broken.
- `is_json`: does the `Content-Type` header contain `json`? A JSON answer is an API, not a web page.
- Bot wall check (only for non-JSON): `blocks.detect_block(status, headers, text)` returns the name of the protection ("Cloudflare challenge", "captcha"...) or `None`. The condition `wall and not (status == 200 and _has_needle(...))` reads: it is a wall, UNLESS it is a normal 200 answer that really contains our value. A normal page can mention "captcha" in a login form. If the value is there, we answer it. A 403/429/503 page with a marker stays a wall.
- A wall returns `blocked`. The tool does not retry, does not solve it, does not open a browser against it (the test `test_cloudflare_style_page_is_recognised_and_the_run_stops` fails if the browser is called).
- 401 means "credentials needed": `login_wall`.
- Any other status that is not 200 becomes `error`, with a note: 403 and 429 say "a challenge is a signal to stop"; 202 gets its own explanation ("accepted, but no content", some sites answer this to unknown robots while a bot check runs). A plain 403 without wall markers is still just an error (`test_a_plain_403_is_still_just_an_error`).

The URL is itself JSON (lines 319 to 337):

```python
    if is_json:                                                  # the URL is an API, not a page
        try:
            data = json.loads(text)
        except ValueError:
            data = None
        hits = find_in_json(data, needle, mode=match) if data is not None else []
        if not hits and match == "value" and data is not None:
            hits = find_in_json(data, needle, mode="cents")      # 24.90 stored as 2490
        if hits:
            evidence = [f"{h.path} = {_short(h.value)!r}" for h in hits[:5]]
            verdict = Verdict(url, needle_text, "api_direct", RECOMMENDATION["api_direct"], evidence,
                              [*warnings, *_approx_warning(hits[0].approx, hits[0].value, needle)],
                              decision.reason, used)
            return _api_extras(verdict, hits[0].path)
        evidence = ["The URL answers with JSON, but the needle is not in it."]
        if match == "value" and data is not None and find_in_json(data, needle, mode="key"):
            evidence.append("The word IS a field name in this JSON: run again with --match key to find where.")
        return Verdict(url, needle_text, "not_found", RECOMMENDATION["not_found"], evidence, warnings,
                       decision.reason, used)
```

- `json.loads(text)` parses the JSON. If it is broken, `data = None` and the search finds nothing.
- `find_in_json(data, needle, mode=match)` walks the whole JSON and returns every place where the value (or key) is. If nothing is found in `value` mode, it tries again in `cents` mode (24.90 stored as 2490).
- Found: `api_direct`. The evidence shows up to 5 lines `path = value`, for example `price = 1499`. `{...!r}` shows the value with quotes so strings and numbers look different. `_api_extras` adds the paging hints, the script, and `curl`.
- Not found: `not_found`. A kind hint: if the word you typed is a FIELD NAME in this JSON, the evidence suggests `--match key`.

The HTML layers (lines 339 to 371):

```python
    if check_terms:
        sleep(config.DELAY_SECONDS)
        _read_terms(text, fetched.url, session, sleep, ctx)
    extra = dict(alternatives=hints.alternatives(text, fetched.url, decision.sitemaps))
    l1 = search_html(text, needle) if match == "value" else L1Result(False)      # a field name is not on screen
    if l1.found:
        first = l1.hits[0]
        evidence = [f"{len(l1.hits)} match(es) in the HTML. First: <{first.tag}> ...{first.snippet}..."]
        if first.selector:
            plural = "" if first.matches == 1 else f" (it selects {first.matches} elements: a list, or a repeated block)"
            evidence.append(f"CSS selector: {first.selector}{plural}")
        code = snippet.python_code("L1", fetched.url, selector=first.selector, matches=first.matches,
                                   attribute=first.attribute)
        return Verdict(url, needle_text, "L1", RECOMMENDATION["L1"], evidence, warnings, decision.reason, used,
                       selector=first.selector, python_code=code, **extra)
```

- Terms (optional): pause, then `_read_terms` (section 1.12). It happens here, so it only runs for pages that reached this point (not for a refused, blocked or JSON answer).
- `extra`: free hints (feeds, sitemaps). They cost no request, they only read the page already downloaded.
- L1: `search_html` looks for the needle in the visible text and in attributes (chapter B). In `key` mode the layer is skipped, because a field name is not written on screen: `L1Result(False)` is a ready-made "nothing found".
- If found: the evidence says how many matches, which tag, and a CSS selector (and warns if the selector selects many elements, so you know it is a list). The script is made from `fetched.url` (the final address after redirects). The verdict gets `selector`, `python_code` and the hints (`**extra` spreads `alternatives=...`).

```python
    l2 = search_embedded(text, needle, match)
    if not l2.found and match == "value":
        l2 = search_embedded(text, needle, "cents")                # 24.90 stored as 2490 inside the page data
    if l2.found:
        if l2.raw_only:
            evidence = [f"{len(l2.hits)} match(es) in script text. First: ...{h.value}..." for h in l2.hits[:1]]
            if all(h.markup for h in l2.hits):
                warnings.append("The value sits inside HTML markup written by a script: it may be a template that is "
                                "only shown after an action (click, delay). Check it is the data you want.")
            return Verdict(url, needle_text, "L2", RECOMMENDATION["L2_raw"], evidence, warnings, decision.reason,
                           used, **extra)
        evidence = [f"{hit.source} -> {hit.path} = {_short(hit.value)!r}" for hit in l2.hits[:5]]
        top = l2.hits[0]
        warnings.extend(_approx_warning(top.approx, top.value, needle))
        code = snippet.python_code("L2", fetched.url, source=top.source, path=top.path)
        return Verdict(url, needle_text, "L2", RECOMMENDATION["L2"], evidence, warnings, decision.reason, used,
                       json_path=top.path, python_code=code, **extra)
```

- L2: look for the needle in JSON embedded in the page (JSON-LD, `__NEXT_DATA__`, `window.X = {...}`), then, if needed, in the raw text of scripts. Again a second try in `cents` mode.
- `raw_only`: the value was found in script text that is NOT clean JSON (JavaScript syntax such as unquoted keys; since 0.4.2 `var data = [...]` with valid JSON is parsed and gets a path). Verdict L2 with the "regular expression" advice and NO generated script (no `python_code`, because there is no JSON path to dig).
- If every raw hit sits inside HTML written by a script (`h.markup`), a warning says it may be a template shown only after a click.
- Clean JSON: evidence lines `source -> path = value` (up to 5), a cents/key warning if needed, a script from `source` and `path`.

The end of the ladder (lines 373 to 388):

```python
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
    verdict.evidence.insert(0, searched)
    verdict.alternatives = extra["alternatives"]
    return verdict
```

- A sign-in form check comes AFTER L1 and L2 on purpose: a page that has the value AND a login box is still answered (`test_a_page_with_the_value_and_a_login_box_is_still_answered`). Only when the value is missing and the page is a password form do we say `login_wall`.
- `searched`: a sentence that says what was searched (how many embedded JSON documents were scanned). It becomes the first evidence line.
- `use_browser = use_browser or bool(clicks)`: asking for clicks means asking for the browser.
- No browser allowed: stop with `L3_L4`, "run again with --browser". The tool does not open a heavy browser unless you ask.
- Otherwise `base` is a dictionary of the fields every browser-step verdict needs, and `_browser_layers` (section 1.10) decides L3, L4, `not_found`, and so on. Then the "searched" sentence goes first in the evidence.

### 1.9 `_has_needle`

```python
def _has_needle(text: str, needle: Needle) -> bool:
    """True if the page really contains the value (so a page that merely mentions 'captcha' is not a wall)."""
    return bool(search_html(text, needle).found or search_embedded(text, needle).found)
```

Used only in the bot-wall test. It runs L1 and L2 on the page and says yes or no. `a or b` stops at the first `True`.

### 1.10 `_browser_layers`: layers 3 and 4

This function is only reached when the page needs JavaScript and the user allowed the browser.

```python
def _browser_layers(verdict_base: dict, url, needle, session, sleep, used, capture_fn, replay_fn,
                    mode: str = "value", clicks=None) -> Verdict:
    """Layers 3 and 4: only reached when the page needs JavaScript."""
    sleep(config.DELAY_SECONDS)                                   # the page was just downloaded: pause before the browser
    capture = (capture_fn or (lambda u, n: l3_network.capture(u, n, mode=mode, clicks=clicks)))(url, needle)
    used += 1                                                     # one page load in the browser
    verdict_base = {**verdict_base, "requests_used": used}
    notes = list(getattr(capture, "click_notes", []))
    if notes:
        verdict_base["warnings"] = [*verdict_base["warnings"], *notes]
    done = list(getattr(capture, "clicked", []))
    if capture.error:
        return Verdict(**verdict_base, layer="error",
                       recommendation=f"The browser step failed ({capture.error}).")
```

- Pause first, then `capture_fn(url, needle)` opens the browser and records the network calls the page makes (chapter B). If no `capture_fn` was given, the default is `l3_network.capture`. The expression `(capture_fn or (lambda ...))(url, needle)` picks one function and calls it.
- `used += 1`: the whole browser page load counts as one request.
- `{**verdict_base, "requests_used": used}` makes a copy of the dictionary with the new count.
- `click_notes` are the reasons why a click was refused (a "Buy" button). They are added to the warnings. `clicked` lists the selectors that were really clicked.
- If the browser itself failed (`capture.error`): verdict `error`.

```python
    best = next((c for c in capture.candidates if c.body_has_needle), None)
    if best is None:
        if getattr(capture, "blocked", None):                     # the browser saw a protection page: stop, do not fight
            return Verdict(**verdict_base, layer="blocked", recommendation=RECOMMENDATION["blocked"],
                           evidence=[f"The page rendered in the browser looks like: {capture.blocked}."],
                           browser_seconds=capture.seconds)
        layer = "L4" if capture.needle_in_rendered else "not_found"
        seen = f"{len(capture.candidates)} API call(s) recorded in {capture.browser}, none contains the value."
        return Verdict(**verdict_base, layer=layer, recommendation=RECOMMENDATION[layer], evidence=[seen],
                       browser_seconds=capture.seconds)
```

- A "candidate" is one API call the page made. `best` is the first candidate whose answer contains the needle (`None` if none does).
- No candidate has it:
  - the rendered page was a bot wall: `blocked` (the browser case: stop, do not fight);
  - the needle IS in the rendered page, but no API call has it: `L4` ("only a browser can get it");
  - the needle is nowhere, not even rendered: `not_found` ("check the value you typed").

```python
    path = best.json_paths[0] if best.json_paths else ""
    verdict_base["warnings"] = [*verdict_base["warnings"], *_approx_warning(best.approx, "a number", needle)]
    shown = f" (JSON path: {path})" if path else ""
    evidence = [f"{capture.browser} recorded {len(capture.candidates)} API call(s); this one answers with the value: "
                f"{best.method} {best.url}{shown}"]
    if done:
        evidence.insert(0, "Clicked (read-only, as you asked): " + ", ".join(done))
    sleep(config.DELAY_SECONDS)
    api_decision = legal.check(best.url, session, sleep=sleep)    # the API has its own robots.txt (other host? other path?)
    used += 1
    verdict_base["requests_used"] = used
    if not api_decision.allowed:
        evidence.append(f"The API itself is off limits: {api_decision.reason}. It was NOT called.")
        return Verdict(**verdict_base, layer="api_forbidden", recommendation=RECOMMENDATION["api_forbidden"],
                       evidence=evidence, endpoint=best.url, browser_seconds=capture.seconds)
```

- A hidden API was found. `path` is where the value sits inside its JSON.
- The API address may be on another host or another path, with its own robots.txt. So the gate runs AGAIN on `best.url` (`legal.check`). The page was allowed, the API is a different rule.
- Forbidden: verdict `api_forbidden`, exit code 2, and the API is NOT called. This is not a wall of the site, it is a robots rule, so the tool stops.

```python
    if best.method != "GET":                                      # never send a POST: it may change something
        evidence.append(f"{best.method} call: not replayed (the tool only sends GET).")
        verdict = Verdict(**verdict_base, layer="L3_post", recommendation=RECOMMENDATION["L3_post"], evidence=evidence,
                          endpoint=best.url, headers=l4_replay.replayable_headers(best.request_headers),
                          browser_seconds=capture.seconds, method=best.method, post_data=best.post_data)
        return _api_extras(verdict, path)

    replay = (replay_fn or l4_replay.replay)(best, needle, session, sleep, max(1, config.MAX_REQUESTS - used))
    verdict_base["requests_used"] = used + replay.requests_used
    if not replay.ok:
        evidence.append(f"Replay without a browser failed: {replay.note}")
        return Verdict(**verdict_base, layer="L4", recommendation=RECOMMENDATION["L4"], evidence=evidence,
                       endpoint=best.url, browser_seconds=capture.seconds)

    speedup = capture.seconds / replay.seconds if replay.seconds > 0 else None
    evidence.append(f"Replay with requests: status {replay.status}, the value is in the answer.")
    evidence.append("Headers needed besides the User-Agent: " + (", ".join(replay.headers) or "none"))
    verdict = Verdict(**verdict_base, layer="L3", recommendation=RECOMMENDATION["L3"], evidence=evidence,
                      endpoint=best.url, headers=replay.headers, browser_seconds=capture.seconds,
                      replay_seconds=replay.seconds, speedup=speedup)
    return _api_extras(verdict, path)
```

- POST: a POST call can change something on the server (buy, send, delete). The tool never sends one. It returns `L3_post` with the script it WOULD be (the browser's own call, cookies and tokens removed by `replayable_headers`). Test: `test_a_post_api_is_reported_with_its_script_but_never_sent`.
- GET: `l4_replay.replay` calls the API with plain `requests`, first with only our User-Agent, then with the browser's headers, then removes headers one by one to find the MINIMAL set (chapter B). Note the last argument: `max(1, config.MAX_REQUESTS - used)`, the part of the request budget that is left (section 1.13).
- Replay failed: the API needs cookies or page state, so the verdict is `L4` (keep the browser). The evidence says why.
- Replay worked: `L3`. `speedup` = browser time divided by replay time (the README example: browser 5.9 s, direct call 0.01 s). The guard `if replay.seconds > 0 else None` avoids dividing by zero. `replay.headers` are the minimal headers, copied into the verdict and into the script.

### 1.11 `_open_doors`: after a stop, look for the official feed

```python
def _open_doors(verdict: Verdict, needle_text: str, session, sleep) -> None:
    """After a stop, look for the official feed / API of the site. Never retries the page that said no."""
    try:
        sitemaps = legal.check(verdict.url, session, sleep=sleep).sitemaps       # cached: no new request
        result = official.look(verdict.url, Needle(needle_text), session, sleep, sitemaps)
    except Exception as error:                                   # this extra must never break the verdict
        verdict.warnings.append(f"Official doors could not be checked ({type(error).__name__}).")
        return
    verdict.doors = [asdict(d) for d in result.doors]
    verdict.requests_used += result.requests_used
    best = result.best
    if best is None:
        return
    verdict.stopped_by = verdict.layer
    verdict.warnings.insert(0, f"The page itself stays off limits ({'robots.txt' if verdict.stopped_by == 'refused' else 'bot wall'}): "
                               f"the value comes from the publisher's own feed, not from the page.")
    verdict.warnings.append("Many publishers license their feeds for personal, non-commercial reading: read the feed's "
                            "own terms before reusing the content.")
    verdict.layer = "official_feed"
    verdict.recommendation = RECOMMENDATION["official_feed"]
    verdict.endpoint = best.url
    verdict.evidence = [f"Feed: {best.url} ({best.note})", *best.evidence]
    verdict.python_code = official.feed_script(best.url, needle_text)
```

- It returns nothing (`-> None`): it EDITS the verdict it receives.
- `legal.check(verdict.url, ...).sitemaps`: robots.txt of the stopped site was already read, so this answer comes from the cache. No new request. The sitemaps list is a free hint for `doors.py`.
- `official.look(...)` (section 2) finds and reads the feeds. The `try/except Exception` is deliberate: this is an extra. If anything goes wrong, the original verdict (`blocked` or `refused`) is kept and a warning says the doors could not be checked.
- `asdict(d)` turns each `Door` dataclass into a plain dictionary, so the verdict can be saved as JSON.
- `verdict.requests_used += result.requests_used` adds the feed requests to the count.
- `best` is the first door whose feed contains the value (`None` if no feed has it). If there is none, the function ends: the verdict stays `blocked` or `refused`, but the list of doors is already attached so the user can see what the site offers.
- If there is one: remember why the page was stopped (`stopped_by`), put a warning FIRST saying the page itself stays off limits, add a warning about the feed's licence, then CHANGE the verdict: layer `official_feed`, a new recommendation, `endpoint` = the feed address, new evidence, and a script from `official.feed_script`.
- The wall page is never requested again. The test `test_the_wall_page_is_requested_only_once` proves it.

### 1.12 `_read_terms`: the terms of use (optional)

```python
def _read_terms(html: str, page_url: str, session, sleep, ctx: dict) -> None:
    """Find and read the terms page. Every failure becomes a note: this step must never break the verdict."""
    links = terms.find_terms_links(html, page_url)
    if not links:
        ctx["terms"] = terms.TermsReport(verdict="no_link",
                                         note="No terms-of-use link found on this page: look for them yourself.")
        return
    link = links[0]
    decision = legal.check(link, session, sleep=sleep)
    ctx["terms_requests"] = ctx.get("terms_requests", 0) + 1                # its robots.txt (cached if same site)
    if not decision.allowed:
        ctx["terms"] = terms.TermsReport(link, "unread",
                                         note=f"The terms page ({link}) is off limits to robots ({decision.reason}): "
                                              f"read it yourself.")
        return
```

- It looks in the HTML we ALREADY have for a terms link (no request). No link: report `no_link`.
- It takes the best link, `links[0]`, and runs the robots gate on it. The terms page can itself be forbidden to robots (`test_a_terms_page_that_robots_txt_forbids_is_not_downloaded`). Then the report says `unread` and the tool does not download it.
- It counts 1 request for that check, even when the answer comes from the cache.

```python
    sleep(max(config.DELAY_SECONDS, decision.crawl_delay or 0))
    try:
        fetched = fetch.fetch_page(session, link, sleep)
    except requests.RequestException as error:
        ctx["terms"] = terms.TermsReport(link, "unread", note=f"The terms page could not be downloaded "
                                                              f"({type(error).__name__}): read it yourself.")
        return
    ctx["terms_requests"] += fetched.requests_used
    response = fetched.response
    if fetched.refused or response.status_code != 200 or fetch.not_a_page(response):
        ctx["terms"] = terms.TermsReport(link, "unread", note=f"The terms page ({link}) could not be read by the "
                                                              f"tool: read it yourself.")
        return
    report = terms.analyze_terms(terms.visible_text(fetch.decode(response)), fetched.url)
    if report.verdict == "silent":
        report.note = (f"The terms page ({fetched.url}) says nothing about robots, scraping or automated access: that "
                       f"is not permission, read it yourself.")
    ctx["terms"] = report
```

- Pause, then download the terms page with the same safe `fetch_page`. Any trouble becomes an `unread` report with a note. It never raises, never breaks the verdict.
- If it was downloaded: `visible_text` removes scripts, menus and headers, `analyze_terms` finds the sentences about robots (section 3).
- `silent` (nothing found) gets a note: "that is not permission". A silent page is not a green light.

### 1.13 The request budget (how many requests, and who spends them)

The counter is the local variable `used` in `_run`, copied into `verdict.requests_used`.

| Step | Requests counted | Where |
|---|---|---|
| robots.txt of the page | 1 (`used = 1`) | `_run`, line 269 |
| the page | `fetched.requests_used`: 1 GET, 2 if one retry; each redirect hop adds 1 robots check + its GET(s) | line 284 |
| terms page (`--check-terms`) | 1 for its robots check (counted even if cached) + the download | `_read_terms`, added in `triage()` |
| browser page load | 1 | line 113 |
| robots.txt of the hidden API | 1 | line 143 |
| replay without a browser | `replay.requests_used` | line 158 |
| each feed read after a stop | 1 robots check + the download(s) | `doors.py` |

Other limits in the code:

- `config.MAX_REQUESTS = 30` (changeable with `--max-requests N`, never below 3). In this code it is applied where the number of requests can grow: the replay in `_browser_layers` receives `max(1, config.MAX_REQUESTS - used)` (the part of the budget not yet spent), and `l4_replay.replay` stops trying more header combinations when it reaches it. The other steps are small by design: one robots.txt, one page, at most 5 redirect hops, at most 3 feeds (`MAX_FETCHES`), one terms page.
- A pause before every request: `config.DELAY_SECONDS` (2 s, never below `MIN_DELAY` = 1 s), or the site's `Crawl-delay` if longer.
- One retry at most after a timeout or a 502/503/504 (`fetch.py`). A 429 stops the replay at once.
- Cached robots.txt checks are still counted as 1, so the number is a safe upper bound, not an exact count of network calls.

### 1.14 What happens at each stop, and why

| Stop | What triggers it | What the tool does | Why |
|---|---|---|---|
| `refused` (robots) | robots.txt disallows the path, or cannot be read | Returns at once. The page is never downloaded. Exit 2. | robots.txt is the owner's rule for robots. If it cannot be read, the safe answer is "no". |
| `refused` (redirect) | The page redirects to a forbidden address | Stops at that hop, shows the forbidden address. Exit 2. | A redirect is a new URL with its own rule. |
| `blocked` | A Cloudflare/captcha/Akamai-style page (HTTP or rendered) | Returns, names the protection, never retries, never opens the browser against it. Exit 2. | The site actively says no. Solving or hiding would be bypassing a protection. |
| `login_wall` | Redirect to sign-in, HTTP 401, or a password form without the value | Returns. Never logs in, never uses cookies. Exit 2. | The content belongs to an account. |
| `api_forbidden` | The hidden API's own robots.txt disallows it | Returns with the API address. It is NOT called. Exit 2. | Another host or path can have another rule. |
| `L3_post` | The hidden API is a POST | Returns the script, never sends the POST. Exit 0. | A POST can change data on the server. |
| `error` | Network failure, file, huge answer, 403/429/202/5xx | Returns a plain sentence. No retry loop. Exit 3. | Nothing safe to do next. |

After `refused` or `blocked`, only if you asked for `--doors`, `_open_doors` looks at what the site publishes for programs (section 2).

## A worked example: a bot wall, then the official feed (the local `/p/blocked` page)

This run was executed against the local demo shop and the values below come from the real run. The shop must be started first: `python -m demo.shop` (port 8800). Port numbers in the real run were random, so they are written `PORT` here.

Command: `python -m finder http://127.0.0.1:8800/p/blocked --needle 1499 --doors`

1. `cli.main` parses the options (`args.doors = True`), then calls `triage(url, "1499", use_browser=False, ..., find_doors=True)`.
2. `triage` calls `make_session()` (a session with the honest User-Agent) and creates `ctx = {}`. Then `_run(...)`.
3. `_run`: `Needle("1499")` is a number needle: it will also match `1,499`. Nothing was sent yet.
4. `legal.check(url)`: GET `/robots.txt`, answer `User-agent: *` / `Disallow: /private`. `/p/blocked` does not start with `/private`, so `allowed = True`. The host `127.0.0.1` is in `config.ALLOWLIST`, so `terms_reviewed = True` and `warnings = []`. `used = 1`.
5. `sleep(max(2, 0))`: pause of 2 seconds (the real run recorded the pauses `[2, 2]`).
6. `fetch.fetch_page` GETs `/p/blocked`. The answer is HTTP 403, `text/html`, and the page says "Just a moment..." with an element `cf-browser-verification`. No redirect. `used = 2`.
7. Checks that pass: not refused, same URL, `login_redirect` false, `not_a_page` returns `None`, `is_json = False`.
8. `blocks.detect_block(403, headers, text)` finds the marker "just a moment..." and returns `"Cloudflare challenge"`. The status is 403, not 200, so the "unless the value is there" exception does not apply. `_run` returns `Verdict(layer="blocked", evidence=["The answer (403) looks like: Cloudflare challenge."], requests_used=2)`.
9. Back in `triage`: `find_doors` is true and the layer is `blocked`, so `_open_doors` runs.
10. `legal.check(...)` again, from the cache: `sitemaps = []`. Then `doors.look(url, Needle("1499"), session, sleep, [])`:
    - `known_for` finds nothing for `127.0.0.1`, so three guesses are made: `/rss.xml`, `/feed`, `/rss`.
    - First door `/rss.xml`: `_look_at_feed` runs the robots gate on it (1 request counted, from cache), pauses 2 s, downloads it (200, `application/rss+xml`), `parse_feed` returns 2 items, `_search` finds `1,499` in the description of "Oversized Polo is back". Status `found`. `look` stops (`break`). 2 requests used.
11. `_open_doors`: `verdict.doors` gets the 3 doors as dictionaries (the first `found`, the other two still `listed`). `requests_used = 2 + 2 = 4`. `best` is the `/rss.xml` door. `stopped_by = "blocked"`. A warning "The page itself stays off limits (bot wall)..." is inserted first. The layer becomes `official_feed`. `endpoint = http://127.0.0.1:PORT/rss.xml`. `python_code = official.feed_script(...)`.
12. `cli.main` prints the Markdown report and returns `EXIT["official_feed"] = 0`.

Without `--doors` the same run ends at step 8: `blocked`, 2 requests, exit code 2. The wall page was requested exactly once in both cases.

## How to test it

Install once (README): `pip install -e ".[dev]"`. Then, from the project root:

```powershell
python -m pytest tests/test_triage.py -q
python -m pytest tests/test_limits.py tests/test_realworld.py -q -k "login or wall or blocked or key or cents or doors or feed"
```

| Test | What it proves |
|---|---|
| `test_triage.py::test_layer_1_wins_first` | L1 stops the run: 2 requests only, robots.txt first, then the page. |
| `test_layer_2_when_only_embedded`, `test_not_in_html_goes_to_next_layers` | L2 is found in embedded JSON; with nothing found the verdict is `L3_L4`. |
| `test_refused_by_robots_means_the_page_is_never_downloaded` | The fake session saw only the robots.txt request. |
| `test_block_is_a_stop_signal` | A plain 403 becomes `error` with a "stop" advice. |
| `test_download_error_is_reported`, `test_dangerous_needle_raises` | A timeout is an `error` verdict; the needle `19` raises `ValueError`. |
| `test_polite_pause_before_the_page` | `Crawl-delay: 5` makes the tool pause 5 seconds. |
| `test_limits.py::test_http_401_is_a_login_wall` and the other login tests | Redirect to sign-in, 401, and password form all give `login_wall`; a page with the value AND a login box is still answered. |
| `test_limits.py::test_match_key_finds_a_field_name_and_shows_its_value` | Key mode finds `release.tag_name`. |
| `test_limits.py::test_a_decimal_price_is_found_as_cents_in_an_api_with_a_warning` | 24.90 is found as 2490, with a warning. |
| `test_realworld.py::test_cloudflare_style_page_is_recognised_and_the_run_stops` | `blocked`; the browser function fails the test if it is called. |
| `test_realworld.py::test_a_page_with_the_value_is_not_called_blocked_even_if_it_has_a_marker` | A 200 page with the value and a captcha widget is `L1`. |
| `test_realworld.py::test_a_pdf_url_is_reported_as_a_file_not_searched` | A PDF gives `error`, not a search. |
| `test_realworld.py::test_a_post_api_is_reported_with_its_script_but_never_sent` | `L3_post`, and the shop never saw the POST. |
| `test_realworld.py::test_l3_script_uses_only_the_proven_headers_and_runs` | Cookie and Authorization are not in the script; the script runs and prints 1499. |
| `test_realworld.py::test_triage_stops_when_the_browser_sees_a_wall` | A wall seen by the browser gives `blocked`. |

To see it with your own eyes (two terminals, or the shop in the background):

```powershell
python -m demo.shop
python -m finder http://127.0.0.1:8800/p/blocked --needle 1499 --doors
echo $LASTEXITCODE
```

In bash use `echo $?`. Try it with and without `--doors`: the exit code changes from 2 to 0.

## Questions the professor may ask

1. **Why do the steps run in this order?** Because each step costs more than the one before, and the first one is a rule, not a cost. The robots gate comes first (no download without permission). Then the plain HTML (one request). Then embedded JSON (same request, nothing new). The browser comes last, and only with `--browser`. The tool stops at the first step that works, so a simple page costs 2 requests.
2. **What is the difference between `refused` and `blocked`? Why does the tool never retry either?** `refused` is a written rule (robots.txt). `blocked` is an active protection page (captcha, Cloudflare). In both cases the owner said no. Retrying or hiding would be bypassing that decision, which the tool refuses to do by design. Instead, with `--doors`, it uses the way the owner opened for programs (a feed).
3. **A page that mentions "captcha" is not always a wall. How do you tell?** `blocks.detect_block` looks for markers, mostly on small pages. `_run` adds one more rule: a 200 answer that really contains the needle is answered normally (`_has_needle`). A 403/429/503 with a marker is a wall. A login form with a captcha widget on a big page is not a wall either.
4. **What stops the tool from sending too many requests?** A fixed pause before every request (at least 1 second, 2 by default), the site's `Crawl-delay`, one retry at most, a cap of 5 redirects, at most 3 feeds, at most 3 clicks, and `MAX_REQUESTS` (30) that limits the replay. Every run reports `requests_used`. Be honest: the 30 is applied to the replay step, the other steps are small by construction.
5. **How can you test a tool that talks to the internet without the internet?** `triage()` receives the session, the pause function and the browser function as arguments. Tests give a fake session that answers by URL, `lambda s: None` for the pause, and a fake `capture_fn`. Tests that need real HTTP use the local demo shop (127.0.0.1), which nobody can be harmed by.

---

# 2. `finder/doors.py` (official doors after a stop)

## What this file is for

When a site says "no robots on this page" (robots.txt or a bot wall), the tool does not push. But many publishers also
open a door for programs on purpose: an RSS/Atom feed, or an official API with a free key. This file looks for those doors.
It reads the feeds that robots.txt allows, searches the needle in them, and only lists the API pages, because those need a key of your own.

## Walk through the code

### 2.1 Constants and the `KNOWN` table

```python
MAX_FETCHES = 3
MAX_ITEMS = 400

# Doors the publishers themselves announce for programs. kind: feed (we may read it) | api (needs a key of yours).
KNOWN = {
    "nytimes.com": [
        ("feed", "https://rss.nytimes.com/services/xml/rss/nyt/HomePage.xml", "The Times' own RSS feed (Top Stories)"),
        ("feed", "https://rss.nytimes.com/services/xml/rss/nyt/World.xml", "The Times' own RSS feed (World)"),
        ("api", "https://developer.nytimes.com/", "Official NYT APIs (Top Stories, Article Search): free key, your own"),
    ],
    "google.com": [
        ("api", "https://developers.google.com/custom-search/v1/overview",
         "Programmable Search JSON API: official way to run searches (key + quota)"),
    ],
    "lobste.rs": [("feed", "https://lobste.rs/rss", "Lobsters' own RSS feed")],
```

- `MAX_FETCHES = 3`: at most 3 feeds are downloaded per run (politeness).
- `MAX_ITEMS = 400`: at most 400 items are read from one feed.
- `KNOWN` is a dictionary: the key is a domain (`nytimes.com`), the value is a list of doors. A door is a tuple of three things: kind, address, and a short label.
- `kind = "feed"` means we may read it. `kind = "api"` means you must register for your own key: we only list it.
- The table also has `theguardian.com`, `lemonde.fr`, `bbc.com`, `bbc.co.uk`, `reddit.com`, `x.com` and `twitter.com`. These are addresses the publishers announce themselves, so they are listed, not guessed.

```python
CONVENTIONAL = ("/rss.xml", "/feed", "/rss")
```

For a site that is not in the table, the tool guesses these three usual feed paths. A guess costs nothing if it is wrong: it will answer 404 and be marked `unreachable`.

### 2.2 `Door` and `DoorResult`

```python
@dataclass
class Door:
    kind: str                       # feed | api
    url: str
    label: str = ""
    status: str = "listed"          # found | looked | needs_key | off_limits | unreachable | not_a_feed
    note: str = ""
    evidence: list[str] = field(default_factory=list)   # items that contain the needle
    sample: list[str] = field(default_factory=list)     # the first titles the feed offers (what you can get)
    items: int = 0


@dataclass
class DoorResult:
    doors: list[Door] = field(default_factory=list)
    requests_used: int = 0

    @property
    def best(self) -> "Door | None":
        return next((d for d in self.doors if d.status == "found"), None)
```

A `Door` is one possible door. The `status` tells what happened to it:

| status | Meaning |
|---|---|
| `listed` | Only listed. Not looked at (default). |
| `found` | We read the feed and the needle is in it. |
| `looked` | We read the feed, the needle is not in it. |
| `needs_key` | An API page. You need your own key. Never used by the tool. |
| `off_limits` | The feed's own robots.txt forbids it. Not downloaded. |
| `unreachable` | Could not download it, or the answer was not 200. |
| `not_a_feed` | The address answered but is not RSS/Atom. |

`sample` keeps the first 4 titles so you can see what the feed offers. `DoorResult.best` is a `@property`: you write `result.best` without brackets and it returns the first `found` door, or `None`.

### 2.3 `known_for`

```python
def _host(url: str) -> str:
    return (urlsplit(url).hostname or "").lower()


def known_for(url: str) -> list[tuple[str, str, str]]:
    host = _host(url)
    for suffix, doors in KNOWN.items():
        if host == suffix or host.endswith("." + suffix):
            return doors
    return []
```

- `urlsplit(url).hostname` takes the host from a URL (`www.nytimes.com`) and `.lower()` avoids case problems.
- `known_for` loops over the table. A host matches if it equals the domain (`nytimes.com`) OR ends with a dot and the domain (`www.nytimes.com`, `rss.nytimes.com`). The dot matters: `notnytimes.com` does not match.
- No match: an empty list, and `look` will use the conventional addresses.

### 2.4 `parse_feed`: read RSS and Atom

```python
def parse_feed(text: str) -> list[dict]:
    """Items of an RSS or Atom document: title, link, description. Empty list if it is not a feed."""
    head = text.lstrip()[:400].lower()
    if not any(mark in head for mark in ("<rss", "<feed", "<?xml", "<rdf")):
        return []
    try:
        soup = BeautifulSoup(text, "xml")
    except Exception:
        return []
    items = []
    for node in soup.find_all(["item", "entry"], limit=MAX_ITEMS):
        title = node.find("title")
        link = node.find("link")
        body = node.find(["description", "summary", "content"])
        href = (link.get("href") or link.get_text(strip=True)) if link else ""
        items.append({"title": " ".join(title.get_text(" ", strip=True).split()) if title else "",
                      "link": href, "text": " ".join(body.get_text(" ", strip=True).split()) if body else ""})
    return items
```

- The first 400 characters must look like XML: `<rss` (RSS), `<feed` (Atom), `<?xml` or `<rdf`. If not, it is probably an HTML page: return `[]`, no parsing.
- `BeautifulSoup(text, "xml")` uses the `lxml` XML parser.
- RSS uses `<item>`, Atom uses `<entry>`: `find_all(["item", "entry"], limit=MAX_ITEMS)` handles both.
- For each item: `title`; `link`; and the body, which is `<description>` in RSS, `<summary>` or `<content>` in Atom.
- The link differs between formats. RSS: `<link>https://...</link>` (the address is the text). Atom: `<link href="https://..."/>` (the address is an attribute). `link.get("href") or link.get_text(strip=True)` tries the attribute first, then the text.
- `" ".join(text.split())` squeezes any run of spaces and newlines into single spaces.
- The result is a list of dictionaries with the keys `title`, `link`, `text`. The test `test_parse_feed_rss_atom_and_garbage` checks an RSS, an Atom and an HTML page (empty list).

### 2.5 `_search`: find the needle in the items

```python
def _search(items: list[dict], needle: Needle) -> list[str]:
    hits = []
    for item in items:
        for part in ("title", "text", "link"):
            found = needle.search(item[part]) if item[part] else []
            if found:
                where = item["title"] or item["link"]
                hits.append(f"{part}: {snippet(item[part], *found[0])}" + (f"  [{where[:70]}]" if part != "title" else "")
                            + (f"  -> {item['link']}" if item["link"] else ""))
                break
    return hits
```

- For each item it checks three parts in this order: title, description text, link.
- `needle.search(text)` returns a list of `(start, end)` positions. `found[0]` is the first one. `snippet(text, start, end)` cuts a short piece of text around it. `*found[0]` spreads the pair into two arguments.
- One hit per item: `break` leaves the inner loop at the first part that matches.
- The line it builds: `part: ...text around the match...  [title of the item]  -> link`. If the match was in the title, the title is not repeated.
- Because `Needle` handles number formats, `1499` finds `1,499` in "INR 1,499 this week".

### 2.6 `_look_at_feed`: read one feed, politely

```python
def _look_at_feed(door: Door, needle: Needle, session, sleep) -> int:
    """Download one feed if its robots.txt allows it. Returns the number of requests used."""
    used = 0
    decision = legal.check(door.url, session, sleep=sleep)
    used += 1
    if not decision.allowed:
        door.status, door.note = "off_limits", f"robots.txt forbids this feed too ({decision.reason}): not downloaded."
        return used
    sleep(max(config.DELAY_SECONDS, decision.crawl_delay or 0))
    try:
        fetched = fetch.fetch_page(session, door.url, sleep)
    except Exception as error:                                       # network trouble must never break the verdict
        door.status, door.note = "unreachable", f"Could not download it ({type(error).__name__})."
        return used + 1
    used += fetched.requests_used
    response = fetched.response
    if fetched.refused or response.status_code != 200 or fetch.not_a_page(response):
        door.status, door.note = "unreachable", f"The feed answered {getattr(response, 'status_code', '?')}."
        return used
```

- The feed is a different address, often on a different host (`rss.nytimes.com`). So it gets its OWN robots gate: `legal.check(door.url, ...)`. The robots.txt of `www.nytimes.com` says nothing about `rss.nytimes.com`.
- Not allowed: status `off_limits`, "robots.txt forbids this feed too", NOT downloaded. This is the lobste.rs case in the changelog: its feed is forbidden by its own robots.txt, so the tool refuses it too.
- Pause, then `fetch.fetch_page` (safe download with redirect checks). Any exception becomes `unreachable`.
- A refused redirect, a status other than 200, or a file/huge answer: `unreachable` with the status.
- It returns the number of requests used (the robots check counts as 1).

```python
    items = parse_feed(fetch.decode(response))
    if not items:
        door.status, door.note = "not_a_feed", "The address answered, but it is not an RSS/Atom feed."
        return used
    door.items = len(items)
    door.sample = [i["title"] for i in items[:4] if i["title"]]
    door.evidence = _search(items, needle)[:5]
    door.status = "found" if door.evidence else "looked"
    door.note = (f"{len(items)} items read." if door.evidence else
                 f"{len(items)} items read; the value is not in them (feeds only list recent items).")
    return used
```

- `parse_feed` gives the items. Empty means the address answered but it is not a feed (`not_a_feed`). This is what happens with a conventional guess like `/feed` on a site that answers with an HTML page.
- Otherwise: count the items, keep 4 titles as a sample, keep at most 5 evidence lines.
- `found` if the needle is in some item, `looked` if not. The note is honest: a feed only lists RECENT items, so a missing value does not mean the value does not exist.

### 2.7 `look`: the main function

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
    for sitemap in (sitemaps or [])[:2]:
        if sitemap not in seen:
            result.doors.append(Door("sitemap", sitemap, "sitemap listed in robots.txt (list of pages, not downloaded)",
                                     "listed"))
```

- Step 1: make the list of doors. Known doors first (the `seen` set avoids duplicates). If the site is unknown, three guesses on the same scheme and host: `https://site/rss.xml`, `/feed`, `/rss`.
- Step 2: add up to 2 sitemaps from robots.txt (`sitemaps` comes from `_open_doors`). They are only listed, never downloaded: a sitemap is a list of pages, not a feed of content.

```python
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

- API doors: marked `needs_key` and nothing else. No download, no registration, no key. This is a deliberate rule: an API key is a personal agreement between you and the publisher, and a tool must not create one for you.
- Feed doors: at most `MAX_FETCHES` (3) are read.
- As soon as one feed contains the value, stop asking (`break`). The other doors stay as they are: they remain in the list with their default status `listed`. This is also why, when the first NYT feed already has the value, the API door after it shows `listed` and not `needs_key`: the loop never reaches it.

### 2.8 `feed_script`: a ready-to-run script

```python
def feed_script(feed_url: str, needle_text: str) -> str:
    """A ready-to-run Python script that reads the feed and prints the items containing the value."""
    pattern = Needle(needle_text)._regex.pattern                      # same matching rules as the tool (1499 = 1,499)
    return f'''import re
import requests
from bs4 import BeautifulSoup          # pip install requests beautifulsoup4 lxml

FEED = {feed_url!r}
NEEDLE = re.compile({pattern!r}, re.IGNORECASE)

response = requests.get(FEED, headers={{"User-Agent": {config.USER_AGENT!r}}}, timeout=20)
response.raise_for_status()
for item in BeautifulSoup(response.text, "xml").find_all(["item", "entry"]):
    title = item.find("title")
    link = item.find("link")
    body = item.find(["description", "summary", "content"])
    title = title.get_text(" ", strip=True) if title else ""
    text = title + " " + (body.get_text(" ", strip=True) if body else "")
    if NEEDLE.search(text):
        print(title, "->", (link.get("href") or link.get_text(strip=True)) if link else "")
'''
```

- It returns a string with the text of a Python program. `f'''...'''` is a multi-line f-string.
- `Needle(needle_text)._regex.pattern` takes the regular-expression text the tool itself uses, so the script matches exactly like the tool (`1499` also finds `1,499`).
- `{feed_url!r}` and `{pattern!r}` insert a value with quotes and escapes (`repr`), so the generated code is valid Python.
- `{{` and `}}` are how you write a real `{` `}` inside an f-string (here the User-Agent dictionary).
- The script uses the same honest User-Agent, a 20-second timeout, `raise_for_status()` (an HTTP error stops the script), and the same item parsing as `parse_feed`.
- The test `test_generated_feed_script_runs` EXECUTES this script against the local shop and checks that it prints "Oversized Polo is back".

## A worked example: the NYTimes door

Command (from the README): `python -m finder https://www.nytimes.com/ --needle Trump --doors`

How verified: the page answer is described by the CHANGELOG (nytimes.com shows a captcha page to robots, but its RSS feed is allowed and contains the headline). I did NOT call the real site. The door lookup below was checked offline with a fake session that allows everything and serves a small feed with "Trump" in a title. The sequence of requests and the statuses are what the code does.

1. `_run` ends with the verdict `blocked` (the captcha page). `triage` calls `_open_doors`, which calls `doors.look("https://www.nytimes.com/", Needle("Trump"), session, sleep, sitemaps)`.
2. `known_for`: the host `www.nytimes.com` ends with `.nytimes.com`, so the table gives three doors: feed HomePage, feed World, api developer.nytimes.com. If the robots.txt of the page lists sitemaps, up to 2 are appended with status `listed` (not downloaded).
3. The loop reaches door 1 (feed). `fetches = 1`. `_look_at_feed`:
   - `legal.check("https://rss.nytimes.com/services/xml/rss/nyt/HomePage.xml")`: a different host, so a NEW robots.txt request goes to `https://rss.nytimes.com/robots.txt`. Allowed.
   - pause, then GET of `HomePage.xml`. 200, an XML feed.
   - `parse_feed` returns the items. `_search` looks for `Trump` in titles, descriptions and links.
4. If an item matches: `status = "found"`, `note = "N items read."`, and `look` stops. The offline check recorded exactly 2 requests (the feed's robots.txt, then the feed), `requests_used = 2`. The World feed and the API door are left as `listed`.
5. If no item matches: status `looked`. The loop goes to door 2 (World, `fetches = 2`), then to the API door, which becomes `needs_key` (never called).
6. Back in `_open_doors`: with a `found` door, the verdict becomes `official_feed`, the endpoint is the feed address, and `feed_script` writes the script. Without one, the verdict stays `blocked`, and the doors (feeds `looked`, API `needs_key`) are shown so the user knows where to go next.

## How to test it

```powershell
python -m pytest tests/test_limits.py -q -k "official_feed or doors or feed or parse_feed or known_publishers"
```

| Test | What it proves |
|---|---|
| `test_bot_wall_then_official_feed` | `/p/blocked` becomes `official_feed`, `stopped_by == "blocked"`, the evidence has `1,499`, the warning says "off limits". |
| `test_robots_refusal_then_official_feed` | `/private/page` (refused) also becomes `official_feed`, `stopped_by == "refused"`. |
| `test_doors_are_off_by_default` | Without `find_doors`, the verdict stays `blocked` and `doors == []`. |
| `test_feed_without_the_value_keeps_the_stop` | Needle "zebra stripes": the verdict stays `blocked`, the feed is `looked` and has a `sample`. |
| `test_the_wall_page_is_requested_only_once` | The shop saw `/p/blocked` exactly once. |
| `test_generated_feed_script_runs` | The script made by `feed_script` is executed and prints the item. |
| `test_known_publishers_and_api_doors_need_a_key` | NYT has a `feed` and an `api`; an unknown site has none; Google gives only `needs_key`, `best is None`. |
| `test_parse_feed_rss_atom_and_garbage` | RSS, Atom, and an HTML page (empty list). |

## Questions the professor may ask

1. **Is reading the feed a way around the robots.txt refusal?** No. robots.txt rules are per address. The page is still never touched again (it is requested once only). The feed is a different address that the publisher offers for programs, and it gets ITS OWN robots check. If that check says no, the feed is not downloaded (`off_limits`). The tool also warns that many publishers license their feeds for personal reading only.
2. **Why a small table plus guesses? Why only 3 feeds?** The table holds addresses the publishers announce themselves, so it is exact and polite. The three conventional paths are a cheap guess for other sites, and a wrong guess just answers 404. The cap of 3 downloads (`MAX_FETCHES`) keeps the run small and polite.
3. **Why are API pages only listed (`needs_key`)?** An API needs a key that is a personal agreement between a person and the publisher. The tool never registers for you, never uses a key it was not given, so it only tells you where to go.
4. **What if the value is not in the feed?** The door becomes `looked`, the verdict keeps the original stop (`blocked` or `refused`), and the doors list is attached. The note says feeds only list recent items, so "not found in the feed" is not "does not exist".
5. **How do you read RSS and Atom with the same code?** `parse_feed` searches for both `<item>` (RSS) and `<entry>` (Atom), takes the body from `description`, `summary` or `content`, and reads the link either from the `href` attribute (Atom) or from the text (RSS).

---

# 3. `finder/terms.py` (the terms reader)

## What this file is for

robots.txt is the site's rule for robots. The terms of use are the site's rule for everybody, and a lawyer reads them. The tool cannot give legal advice. It does the boring part: it finds the terms page, and quotes the sentences that talk about scraping, bots and automated access, marking the ones that forbid it. A human decides. Keywords are in English and French. It only runs with `--check-terms`.

## Walk through the code

### 3.1 The word lists (regular expressions)

A regular expression (regex) is a pattern for text. `re.I` means "ignore upper and lower case".

```python
_LINK_WORDS = ("terms of use", "terms of service", "terms and conditions", "terms & conditions", "conditions of use",
               "user agreement", "acceptable use", "legal notice", "terms", "tos", "conditions générales",
               "conditions generales", "cgu", "cgv", "mentions légales", "mentions legales",
               "conditions d'utilisation", "conditions d’utilisation")
_LINK_HREF = re.compile(r"(terms|tos|conditions|cgu|cgv|legal|mentions-legales|user-agreement|acceptable-use)", re.I)
```

- `_LINK_WORDS`: texts that a "terms" link usually has. The ORDER is a ranking: the earlier, the better.
- `_LINK_HREF`: a pattern for the address of such a link (`/terms`, `/cgu`, `/legal`). It is the second choice when the text did not match.

```python
_TOPIC = re.compile(
    r"(scrap(?:e|er|ers|ing)<BS>|crawl|spider|<BS>robots?<BS>|<BS>bots?<BS>|data[- ]mining|harvest|"
    r"automated\s+(?:means|access|tool|collection|data|process|system|software|quer|retriev|extract|scrap|device)|"
    r"automatic(?:ally)?\s+(?:access|collect|extract|retriev|download)|data extraction|"
    r"extract(?:ing|ion)?\s+(?:of\s+)?(?:data|content|information)|machine[- ]readable|"
    r"extraction automatique|collecte automatis|accès automatis|outil automatis|aspirat|moissonn|"
    r"robot d'indexation|exploration de donn)", re.I)
```

(The first line is shown with `<BS>` where the real file has one invisible backspace character. See the box "A real problem in line 20" below. The other lines are copied as they are.)

> **Update:** this bug was found while writing this chapter and has since been fixed in the code (the five backspace characters are now real `\b`), with a regression test `test_terms_words_match_as_whole_words_even_when_they_are_the_only_keyword`. The text below describes the code as it was before the fix.

`_TOPIC` is the list of words that mean "this sentence is about robots": scrape, crawl, spider, robot, bot, data mining, harvest, "automated means/access/tool...", "automatic access...", "data extraction", "machine-readable", and French words (`extraction automatique`, `collecte automatis...`, `accès automatis...`, `moissonn...`). The `|` means "or". `(?:...)` is a group that does not capture.

```python
_FORBID = re.compile(r"(\bnot\b|prohibit|forbid|unauthori[sz]ed|without (?:our |the |prior |express |written )|"
                     r"\bno\b|interdit|interdiction|ne pas|sans (?:l'|autorisation|accord)|n'est pas autoris|"
                     r"est strictement|verboten|may not|must not|shall not|cannot|can't)", re.I)
_API = re.compile(r"\bapi\b|developer|développeur|open data|données ouvertes", re.I)
MAX_BYTES = 600_000
```

- `_FORBID`: words of prohibition (`not`, `prohibit`, `forbid`, `interdit`, `may not`, `must not`...). `\b` marks a word boundary, so `\bnot\b` matches the word "not" but not "notice".
- `_API`: words that suggest an official API or open data exists.
- `MAX_BYTES`: the terms page text is cut at 600,000 characters before parsing.

### 3.2 `TermsReport`

```python
@dataclass
class TermsReport:
    url: str = ""
    verdict: str = "unread"          # prohibits | mentions | silent | unread
    sentences: list[str] = field(default_factory=list)
    note: str = ""
```

The result: which page was read, a verdict (`prohibits`, `mentions`, `silent`, `unread`; `triage.py` also uses `no_link`), the quoted sentences, and a note.

### 3.3 `find_terms_links`: find the terms page

```python
def find_terms_links(html: str, base_url: str) -> list[str]:
    """Up to 3 links to a terms-of-use page, best first. Reads only the HTML we already have (no request)."""
    try:
        soup = BeautifulSoup(html, "lxml")
    except Exception:
        return []
    scored: list[tuple[int, str]] = []
    for link in soup.find_all("a", href=True):
        text = " ".join(link.get_text(" ", strip=True).lower().split())
        href = link["href"].strip()
        if href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue
        score = 0
        for rank, word in enumerate(_LINK_WORDS):
            if text == word or (len(word) > 4 and word in text):
                score = 100 - rank
                break
        if not score and _LINK_HREF.search(urlsplit(href).path):
            score = 10
        if score and len(text) <= 80:
            url = urljoin(base_url, href).split("#")[0]
            if urlsplit(url).scheme in ("http", "https") and all(url != u for _, u in scored):
                scored.append((score, url))
    scored.sort(key=lambda pair: -pair[0])
    return [url for _, url in scored[:3]]
```

- It reads only the HTML already downloaded: no request.
- For every `<a href=...>` link: `text` is its visible text, lower-cased and with single spaces; `href` is its address. Links that only jump inside the page (`#`), run JavaScript, or open mail/phone are skipped.
- Score by text: it walks `_LINK_WORDS`. If the text equals a word, or (for words longer than 4 letters) contains it, the score is `100 - rank`. The first word in the list that matches wins (`break`). "Terms of use" scores 100, "Terms of Service" 99, `CGU` 88. Short words (4 letters or fewer, like `tos` or `cgu`) must match the WHOLE text, so the text rule does not fire on a link whose text only contains them inside another word.
- If no word matched, the address is the second chance: if its path matches `_LINK_HREF`, score 10.
- Keep the link only if it scored and its text is at most 80 characters (a long sentence is not a footer link).
- `urljoin(base_url, href)` turns `/terms` into a full address. `.split("#")[0]` cuts the `#fragment`. Only `http`/`https`, and no duplicates.
- Sort by score, highest first, and return the best 3. `triage.py` uses only the first.
- The test `test_find_terms_links_ranks_and_ignores_noise` shows `Terms of Service` first, `CGU` in the list, and `About` and `#top` ignored.

### 3.4 `analyze_terms`: quote the sentences

```python
def analyze_terms(text: str, url: str = "") -> TermsReport:
    """Quote the sentences about automated access. 'prohibits' if one of them also contains a prohibition."""
    sentences = [" ".join(part.split()) for part in re.split(r"(?<=[.!?;])\s+|\n{2,}|\r?\n", text)]
    relevant = [s for s in sentences if 20 <= len(s) <= 600 and _TOPIC.search(s)]
    forbidding = [s for s in relevant if _FORBID.search(s)]
    api = [s for s in sentences if 20 <= len(s) <= 400 and _API.search(s) and _TOPIC.search(s)]
    chosen = (forbidding or relevant)[:4]
    if api and not forbidding:
        chosen = (chosen + api[:1])[:4]
    shown = [s if len(s) <= 260 else s[:257] + "..." for s in chosen]
    verdict = "prohibits" if forbidding else ("mentions" if relevant else "silent")
    return TermsReport(url, verdict, shown)
```

- Split the text into sentences: after a `.`, `!`, `?` or `;` followed by space, or at blank lines and line ends. `" ".join(part.split())` cleans each sentence.
- `relevant`: sentences 20 to 600 characters long that match `_TOPIC` (about robots, scraping, automation). Too short and too long sentences are ignored.
- `forbidding`: the relevant ones that also match `_FORBID` (a prohibition word).
- `api`: sentences about an API or open data that also have a topic word.
- `chosen`: the forbidding sentences if any, else the relevant ones, at most 4. If there are no forbidding sentences but there is an API sentence, one API sentence is added (so the user sees "an official API exists").
- Long sentences are cut to 260 characters.
- The verdict: `prohibits` if at least one forbidding sentence, `mentions` if only relevant ones, `silent` if none. `silent` is NOT permission (the note in `_read_terms` says so).

```python
def visible_text(html: str) -> str:
    soup = BeautifulSoup(html[:MAX_BYTES], "lxml")
    for tag in soup(["script", "style", "noscript", "template", "nav", "header"]):
        tag.decompose()
    return soup.get_text("\n", strip=True)
```

- Cut the HTML at 600,000 characters, parse it, remove the tags that hold no readable text (script, style, menus, header), and return the text with one line per block (`"\n"` as separator).

### A real problem in line 20 (found while writing this chapter)

The file `finder/terms.py` line 20 contains five invisible BACKSPACE characters (byte `0x08`) where the regex word boundary `\b` was meant to be (marked `<BS>` above). In a regex, a backspace character is just a character that never appears in a web page. Effect, checked by running the code: these alternatives can never match, so a sentence whose only keyword is `scrape`, `scraping`, `scraper`, `robot(s)` or `bot(s)` is NOT detected. Examples that the current code reports as `silent`: "You may not scrape or copy any content from the Service.", "Bots are not allowed to access this website at all.", "You may not use any robot to access the site." Sentences with `crawl`, `spider`, `automated means`, and the other keywords still work, which is why the tests pass (their sample sentences always contain one of those). The fix is to replace each of the five invisible characters by `\b` (two characters, backslash and b) and to add a test with a sentence that contains only "scrape". Nothing was changed in the code while writing this chapter. Tell the professor about it before they find it: the tool quotes and a human decides, but the detection list has a hole.

## A worked example: a terms page that forbids robots (`/p/withterms`)

Run against the local shop. Values are from a real run.

Command: `python -m finder http://127.0.0.1:8800/p/withterms --needle 1499 --check-terms`

1. `_run` goes through robots (allowed), download (200) and the JSON test (not JSON). Then `if check_terms:`: pause of 2 s, `_read_terms(text, fetched.url, session, sleep, ctx)`.
2. `terms.find_terms_links(html, page_url)`: the page has `Privacy` (`/privacy`) and `Terms of use` (`/terms`). `Privacy` matches no word and its path matches no pattern, so it scores 0. `Terms of use` equals the first word of `_LINK_WORDS`, score 100. Result: `["http://127.0.0.1:PORT/terms"]`.
3. `legal.check(link)`: robots.txt is cached, `/terms` is allowed. `ctx["terms_requests"] = 1`.
4. Pause, `fetch.fetch_page(session, link, sleep)`: 200. `ctx["terms_requests"] = 2`.
5. `visible_text` keeps the lines of the page. `analyze_terms` splits them into sentences. The sentence "You may not use any robot, spider, scraper or other automated means to access the Service without our prior written permission." matches `_TOPIC` (spider, automated means) and `_FORBID` (may not, without our). So `forbidding` has 1 sentence. The sentence "Our public API is described on the developer page." matches `_API` but has no topic word, so it is not used. Verdict `prohibits`.
6. `_run` continues: L1 finds `1499` in `span.price`. The verdict is `L1`.
7. In `triage()`: `verdict.terms_url = ".../terms"`, `terms_verdict = "prohibits"`, `terms = [that sentence]`, `requests_used = 2 + 2 = 4`, and the loud warning is inserted FIRST: "THE TERMS OF USE APPEAR TO FORBID AUTOMATED COLLECTION...".

## How to test it

```powershell
python -m pytest tests/test_limits.py -q -k "terms"
```

| Test | What it proves |
|---|---|
| `test_terms_that_forbid_robots_are_found_quoted_and_flagged` | `prohibits`, the right URL, the quoted sentence, the loud warning first, and `requests_used == 4`. |
| `test_french_terms_are_understood` | A French page ("Il est interdit d'utiliser des robots...") gives `prohibits`. |
| `test_terms_that_say_nothing_are_reported_as_silent_and_not_as_permission` | `silent`, with a note "not permission". |
| `test_a_terms_page_that_robots_txt_forbids_is_not_downloaded` | The terms page under `/private/` is never requested; the report is `unread`. |
| `test_no_terms_link_is_said_plainly` | `no_link`, with "look for them yourself". |
| `test_terms_are_not_read_unless_asked` | Without `check_terms`, the terms page is never requested. |
| `test_find_terms_links_ranks_and_ignores_noise`, `test_analyze_terms_quotes_the_relevant_sentences_only` | The ranking of links, and that only the relevant sentence is quoted. |

## Questions the professor may ask

1. **Is this legal advice? Can I trust a "silent" result?** No to both. The tool quotes the sentences about automated access, and a human decides. `silent` only means the keywords were not found; the note says it is not permission. A `prohibits` result puts a loud warning first.
2. **How reliable is the detection?** It is keyword matching in English and French, not understanding. It can miss a sentence (see the box about line 20: `scrape`/`bot` alone are currently missed) or quote a sentence that is not a ban. That is why the sentences are QUOTED, so a person can judge them.

---

# 4. `finder/batch.py` (many pages from a CSV)

## What this file is for

Batch mode runs the triage on many pages listed in a CSV file and gives back one table (JSON, CSV or Markdown). One session is shared, so the robots.txt of a site is read once however many of its pages are in the list. One bad row never stops the others.

## Walk through the code

### 4.1 Constants and `read_rows`

```python
MAX_ROWS = 200
_YES = {"1", "yes", "y", "true", "browser"}
CSV_COLUMNS = ["url", "needle", "layer", "recommendation", "endpoint", "method", "selector", "json_path",
               "headers", "params", "requests_used"]


def read_rows(path: str | Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise ValueError("the file has no rows")
    if not {"url", "needle"} <= set(rows[0]):
        raise ValueError("the first line must be a header with at least: url,needle")
    if len(rows) > MAX_ROWS:
        raise ValueError(f"{len(rows)} rows: the limit is {MAX_ROWS} per run (be kind to the sites)")
    return rows
```

- `MAX_ROWS = 200`: a run is limited, to be kind to the sites.
- `_YES`: the values in the `browser` column that mean "allow the browser".
- `CSV_COLUMNS`: the columns of the CSV output file.
- `open(..., encoding="utf-8-sig")`: Excel adds an invisible mark (BOM) at the start of a UTF-8 file. `utf-8-sig` removes it, so the first column is called `url`, not `\ufeffurl`. `newline=""` is what the `csv` module asks for.
- `csv.DictReader` reads each row as a dictionary: `{"url": ..., "needle": ..., "browser": ...}`, keys from the header line.
- Three checks, each a `ValueError` with a clear message: no rows; the first row has no `url` and `needle` columns (`{"url", "needle"} <= set(rows[0])` means "the set on the left is inside the set on the right"); more than 200 rows.

### 4.2 `run`

```python
def run(rows: list[dict], *, session=None, sleep=time.sleep, browser_default: bool = False, capture_fn=None,
        progress=None, browser_name: str = "auto", headless: bool = True,
        check_terms: bool = False) -> list[Verdict]:
    session = session or triage_module.make_session()
    verdicts = []
    for index, row in enumerate(rows, 1):
        url, needle = (row.get("url") or "").strip(), (row.get("needle") or "").strip()
        use_browser = browser_default or (row.get("browser") or "").strip().lower() in _YES
        match = (row.get("match") or "value").strip().lower() or "value"
        clicks = [c.strip() for c in (row.get("click") or "").split("|") if c.strip()]
        capture = capture_fn or (lambda u, n, _m=match, _c=clicks: l3_network.capture(
            u, n, browser=browser_name, headless=headless, mode=_m, clicks=_c))
        try:
            verdict = triage_module.triage(url, needle, session=session, sleep=sleep, use_browser=use_browser,
                                           capture_fn=capture, match=match, clicks=clicks,
                                           check_terms=check_terms)
        except ValueError as error:
            verdict = Verdict(url, needle, "error", f"Bad row: {error}")
        except Exception as error:                              # a crash on one page must not lose the others
            verdict = Verdict(url, needle, "error", f"Unexpected error: {type(error).__name__}: {error}")
        verdicts.append(verdict)
        if progress:
            progress(index, len(rows), verdict)
    return verdicts
```

- The `*` in the signature means everything after it must be given by name (`session=...`). It avoids mixing up many similar arguments.
- ONE session for all rows (`make_session()` once). This is what makes the robots.txt cache work across rows.
- `enumerate(rows, 1)` gives a counter starting at 1, used for the progress line.
- `row.get("url") or ""`: if the column is missing or empty, use an empty text; then `.strip()` removes spaces. Row values can be `None` when a CSV line is short, which is why the `or ""`.
- `use_browser`: the global `--browser` OR the row's `browser` cell (`1`, `yes`, `y`, `true`, `browser`).
- `match`: the row's `match` cell, default `value`. `... or "value"` is there twice: once for a missing column, once for an empty cell.
- `clicks`: the row's `click` cell, selectors separated by `|`. Empty pieces are dropped.
- `capture`: the browser function. The odd `lambda u, n, _m=match, _c=clicks:` writes the row's `match` and `clicks` as DEFAULT VALUES of the lambda. Without that, every lambda would use the values of the last row (a classic Python trap with loops). Default values are fixed at the moment the lambda is created.
- `try`: call the single-page triage for this row. `except ValueError`: the triage raises it for a bad needle (too short, empty) or bad `match`: the row becomes an `error` verdict "Bad row: ...". `except Exception`: any other crash becomes "Unexpected error". The loop goes on to the next row.
- `progress(index, total, verdict)` is an optional callback; the CLI uses it to print `[3/5] refused ...`.
- Batch does not pass `find_doors`, so batch mode never opens doors, and each row uses its own `match` and `click` (the `--match` and `--click` command-line options are not used in batch).

### 4.3 `to_markdown`

```python
def to_markdown(verdicts: list[Verdict]) -> str:
    counts: dict[str, int] = {}
    for v in verdicts:
        counts[v.layer] = counts.get(v.layer, 0) + 1
    lines = [f"# Batch triage: {len(verdicts)} page(s)", "",
             "Summary: " + ", ".join(f"{TITLES.get(k, k)} = {n}" for k, n in sorted(counts.items())), "",
             "| # | URL | needle | verdict | how | requests |", "|---|---|---|---|---|---|"]
    for i, v in enumerate(verdicts, 1):
        how = v.selector or v.json_path or (f"{v.method} {v.endpoint}" if v.endpoint else "")
        cell = lambda text: str(text).replace("|", "\\|").replace("\n", " ")
        lines.append(f"| {i} | {cell(v.url[:70])} | {cell(v.needle[:28])} | {v.layer} | {cell(how[:70])} | "
                     f"{v.requests_used} |")
    return "\n".join(lines) + "\n"
```

- First loop: count how many verdicts of each layer (`counts.get(key, 0) + 1` is "the current count, or 0, plus one").
- The summary line uses `TITLES` from `report.py` to print friendly names ("Layer 1: raw HTML = 1").
- One table row per verdict. `how` shows the most useful location: the CSS selector (L1), else the JSON path, else `METHOD endpoint`, else empty.
- `cell` makes text safe for a Markdown table: `|` would break the table, so it becomes `\|`, and line breaks become spaces. Long values are cut (url 70, needle 28, how 70).

### 4.4 `write`

```python
def write(path: str | Path, verdicts: list[Verdict]) -> None:
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".json":
        path.write_text(json.dumps([asdict(v) for v in verdicts], indent=2, ensure_ascii=False), encoding="utf-8")
    elif suffix == ".csv":
        with open(path, "w", newline="", encoding="utf-8-sig") as handle:       # utf-8-sig: Excel shows £ € correctly
            writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
            writer.writeheader()
            for v in verdicts:
                row = asdict(v)
                row["headers"] = json.dumps(v.headers, ensure_ascii=False)
                row["params"] = ";".join(v.params)
                writer.writerow({k: row[k] for k in CSV_COLUMNS})
    elif suffix in (".md", ".markdown"):
        path.write_text(to_markdown(verdicts), encoding="utf-8")
    else:
        raise ValueError("the output file must end with .json, .csv or .md")
```

- The file type is chosen by the extension, case-insensitive.
- `.json`: everything, including `python_code`, via `asdict`. `indent=2` makes it readable, `ensure_ascii=False` keeps `£ €` as they are.
- `.csv`: only the `CSV_COLUMNS`, one line per page. `utf-8-sig` writes the BOM so Excel shows `£` and `€` correctly. The `headers` dictionary is turned into a JSON text, and `params` into `a;b`, because a CSV cell must be plain text. `{k: row[k] for k in CSV_COLUMNS}` keeps only the chosen columns.
- `.md`: the table of `to_markdown`.
- Anything else: `ValueError`. The CLI calls `write(path, [])` BEFORE the batch starts, so a wrong extension fails immediately and not after a long run.

## A worked example: five rows, one bad

A real run on the local shop. The file `rows.csv`:

```csv
url,needle,browser
http://127.0.0.1:PORT/p/static,1499,
http://127.0.0.1:PORT/p/embedded,1499,
http://127.0.0.1:PORT/private/page,1499,
http://127.0.0.1:PORT/p/static,1,
http://127.0.0.1:PORT/p/blocked,1499,
```

1. `read_rows`: 5 rows, header has `url` and `needle`, below 200. The first row is `{'url': '...', 'needle': '1499', 'browser': ''}`.
2. `run`: one session. For every row, `triage()` is called.
3. Row 1: `L1` (selector `span.price`), 2 requests. Row 2: `L2` (JSON path `offers.price`), 2 requests (robots.txt came from the cache but is still counted). Row 3: `refused`, 1 request. Row 5: `blocked`, 2 requests.
4. Row 4: the needle `1` is too short, so `Needle("1")` raises `ValueError` inside `_run`. `run` catches it: `Verdict(url, "1", "error", "Bad row: ...")`, 0 requests. The other rows are not affected.
5. The progress callback printed `[1/5] L1 ...` to `[5/5] blocked ...`.
6. `to_markdown` printed:

```
Summary: Layer 1: raw HTML = 1, Layer 2: embedded data = 1, Blocked by a bot-protection page: stop = 1, Error = 1, Refused = 1

| # | URL | needle | verdict | how | requests |
| 1 | .../p/static | 1499 | L1 | span.price | 2 |
| 2 | .../p/embedded | 1499 | L2 | offers.price | 2 |
| 3 | .../private/page | 1499 | refused |  | 1 |
| 4 | .../p/static | 1 | error |  | 0 |
| 5 | .../p/blocked | 1499 | blocked |  | 2 |
```

## How to test it

```powershell
python -m pytest tests/test_realworld.py -q -k "batch"
```

| Test | What it proves |
|---|---|
| `test_batch_runs_many_rows_and_one_bad_row_does_not_stop_the_others` | The five layers `["L1", "L2", "refused", "error", "blocked"]`, "Bad row" for the short needle, and that `.json`, `.csv`, `.md` files are written and `.txt` raises. |
| `test_batch_rejects_bad_files` | An empty file, a wrong header, and more than 200 rows are refused. |
| `test_cli_batch` | `--batch FILE --out FILE.json` works end to end and writes the file. |

## Questions the professor may ask

1. **What happens if one URL in a batch crashes?** The `try/except` around each row turns it into an `error` verdict (`Bad row` for `ValueError`, `Unexpected error` for anything else) and the loop continues. The other results are not lost.
2. **Why is the limit 200 rows, and why share one session?** 200 is a politeness limit ("be kind to the sites"). One shared session means the robots.txt of a site is downloaded once and kept for an hour, not once per row. The usual pauses between requests still apply.

---

# 5. `finder/cli.py` (the command line)

## What this file is for

This is the entry point you type in a terminal: `apifinder URL --needle 1499`, or `python -m finder ...`. It reads the options (with `argparse`), calls `triage()` or the batch runner, prints the result, and returns an exit code so scripts and CI can react. `finder/__main__.py` is just `raise SystemExit(main())`, and `pyproject.toml` maps the command `apifinder` to `finder.cli:main`.

## Walk through the code

### 5.1 Exit codes

```python
EXIT = {"L1": 0, "L2": 0, "api_direct": 0, "official_feed": 0, "L3": 0, "L3_post": 0, "L4": 0, "refused": 2, "api_forbidden": 2,
        "blocked": 2, "login_wall": 2, "L3_L4": 3, "not_found": 3, "error": 3}
```

A dictionary from the verdict to the exit code:

| Exit code | Meaning | Verdicts |
|---|---|---|
| `0` | A way was found | `L1`, `L2`, `api_direct`, `official_feed`, `L3`, `L3_post`, `L4` |
| `2` | Stopped on purpose | `refused`, `blocked`, `login_wall`, `api_forbidden` |
| `3` | Not found, an error, or the browser was not used yet | `L3_L4`, `not_found`, `error` |
| `64` | Bad arguments (returned by `main` and `_run_batch`, not in this table) | |

`L4` gives `0` because it IS an answer: "a browser is needed". The module docstring at the top of the file lists the same codes but forgets to name `official_feed` (it is in the table, which is what the code uses). `64` is the usual "usage error" number in the Unix `sysexits` convention.

### 5.2 `build_parser`: every flag

```python
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="apifinder", description="Which is the cheapest way to scrape this value? "
                                     "Checks robots.txt first, then tries the cheapest method.")
    parser.add_argument("url", nargs="?", help="the page to analyse (robots.txt is checked first)")
    parser.add_argument("--needle", help="a value visible on the page: a price (1499) or a title")
    parser.add_argument("--batch", metavar="FILE.csv", help="analyse many pages: a CSV with the columns url,needle[,browser]")
    parser.add_argument("--out", metavar="FILE", help="batch: write the results to FILE (.json, .csv or .md)")
    parser.add_argument("--browser", action="store_true",
                        help="if the value is not in the HTML, open a browser to look for a hidden API (heavier)")
    parser.add_argument("--click", action="append", metavar="SELECTOR", default=[],
                        help="read-only click before looking at the network (a tab, 'show more'); up to 3, repeatable. "
                             "The tool refuses to click anything that buys, logs in, deletes or submits a form")
    parser.add_argument("--match", choices=["value", "key"], default="value",
                        help="value (default): the needle is a value you see. key: it is a field name inside the JSON")
```

```python
    parser.add_argument("--doors", action="store_true",
                        help="if the site stops the tool (robots.txt or a bot wall), look for the site's own RSS feed or "
                             "official API pages and read the feeds robots.txt allows. The wall itself is never touched")
    parser.add_argument("--check-terms", action="store_true",
                        help="also find and read the site's terms of use (one more request) and quote what they say "
                             "about scraping / automated access. Not legal advice")
    parser.add_argument("--browser-name", choices=["auto", "chrome", "edge"], default="auto")
    parser.add_argument("--show", action="store_true", help="show the browser window (default: headless)")
    parser.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    parser.add_argument("--contact", help="your URL or email, written in the User-Agent so site owners can reach you "
                                          "(or set APIFINDER_CONTACT)")
    parser.add_argument("--delay", type=float, metavar="SECONDS", help=f"pause between requests (minimum {config.MIN_DELAY})")
    parser.add_argument("--timeout", type=float, metavar="SECONDS", help="timeout of every request")
    parser.add_argument("--max-requests", type=int, metavar="N", help="request budget of one page")
    parser.add_argument("--version", action="version", version=f"apifinder {__version__}")
    return parser
```

`argparse` is Python's standard library for command-line options. `add_argument` declares one option. `action="store_true"` means a switch: present is `True`, absent is `False`. `type=float` converts the text to a number. `choices=[...]` refuses other values.

| Option | Type | Default | What it does |
|---|---|---|---|
| `url` (positional) | text, optional (`nargs="?"`) | none | The page to analyse. |
| `--needle TEXT` | text | none | The value to find (required with a URL). |
| `--batch FILE.csv` | path | none | Many pages from a CSV (instead of a URL). |
| `--out FILE` | path | none | Batch only: write the results to `.json`, `.csv` or `.md`. |
| `--browser` | switch | off | Allow the browser step (L3/L4) when the value is not in the HTML. |
| `--click SELECTOR` | text, repeatable (`action="append"`) | `[]` | Read-only click first. Up to 3 are used (the limit is `MAX_CLICKS` in `l3_network.py`). Implies the browser. |
| `--match {value,key}` | choice | `value` | `key`: the needle is a field name in JSON. |
| `--doors` | switch | off | After `refused` or `blocked`, look for the official feed or API pages. |
| `--check-terms` | switch | off | Read the terms of use and quote the relevant sentences. |
| `--browser-name {auto,chrome,edge}` | choice | `auto` | Which browser to drive. |
| `--show` | switch | off | Show the browser window (default: headless, no window). |
| `--json` | switch | off | Print JSON instead of Markdown. |
| `--contact TEXT` | text | none | Your URL or email, written in the User-Agent (or the `APIFINDER_CONTACT` variable). |
| `--delay SECONDS` | float | 2 | Pause between requests. Below 1 second is refused. |
| `--timeout SECONDS` | float | 20 | Timeout of every request. Must be above 0. |
| `--max-requests N` | int | 30 | Request budget of one page. At least 3. |
| `--version` | built in | | Prints `apifinder 0.4.0` and ends. |
| `-h`, `--help` | built in | | argparse adds it for free. |

The defaults for delay, timeout and max requests live in `config.py` (chapter A), not in the parser: here they stay `None` so that "not given" can be told apart from a value.

### 5.3 `main`

```python
def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):                       # pages contain £ € ₹ accents: never crash on printing
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if bool(args.batch) == bool(args.url):
        print("Give either a URL with --needle, or --batch FILE.csv.", file=sys.stderr)
        return 64
    if args.url and not args.needle:
        print("--needle is required with a URL.", file=sys.stderr)
        return 64
    try:
        config.configure(contact=args.contact, delay=args.delay, timeout=args.timeout, max_requests=args.max_requests)
    except ValueError as error:
        print(f"Bad option: {error}", file=sys.stderr)
        return 64
```

- `argv=None`: when `None`, `argparse` reads the real command line. Tests pass a list (`main([url, "--needle", "1499"])`), so `main` is testable.
- `sys.stdout.reconfigure(encoding="utf-8", errors="replace")`: a Windows console may use an old encoding that cannot print `£ € ₹`. This forces UTF-8 and replaces what it cannot print instead of crashing. `hasattr` checks that the output supports it (a test capture may not).
- `bool(args.batch) == bool(args.url)`: this is true when BOTH are given or NEITHER is given. Both cases are errors: choose a URL or a batch file. Exit 64, message on `stderr`.
- A URL without `--needle`: exit 64.
- `config.configure(...)` stores the contact, delay, timeout and budget in the shared settings. It raises `ValueError` if a value would make the tool impolite or useless (delay below 1 s, timeout not positive, budget below 3). Exit 64 with "Bad option". Because the other modules read `config.DELAY_SECONDS` when they run, the new values apply everywhere.

```python
    def capture(url, needle):
        return l3_network.capture(url, needle, browser=args.browser_name, headless=not args.show, mode=args.match,
                                  clicks=args.click)

    if args.batch:
        return _run_batch(args, capture)
    try:
        verdict = triage(args.url, args.needle, use_browser=args.browser or bool(args.click), capture_fn=capture,
                         match=args.match, clicks=args.click, check_terms=args.check_terms, find_doors=args.doors)
    except ValueError as error:
        print(f"Bad needle: {error}", file=sys.stderr)
        return 64
    print(report.to_json(verdict) if args.json else report.to_markdown(verdict))
    return EXIT[verdict.layer]
```

- `capture` is a small function defined inside `main`. It remembers the user's choices (browser name, headless, match mode, clicks) and is given to `triage` as `capture_fn`. The browser only opens if the triage reaches that step.
- A batch is handled by `_run_batch`.
- Single page: `use_browser=args.browser or bool(args.click)` (asking for clicks implies the browser), and `find_doors=args.doors`.
- `ValueError` from the triage (too short needle, bad match) is printed as "Bad needle" and returns 64. The test `test_cli_bad_needle_exit_code` checks `--needle 19`.
- The report goes to `stdout`: Markdown, or JSON with `--json`. Messages and errors go to `stderr`, so you can redirect the result to a file.
- The exit code is looked up in `EXIT` by the verdict's layer.

### 5.4 `_run_batch`

```python
def _run_batch(args, capture) -> int:
    try:
        rows = batch.read_rows(args.batch)
        if args.out:
            batch.write(args.out, [])                            # fail now on a bad extension, not after 20 minutes
    except (OSError, ValueError) as error:
        print(f"Bad batch: {error}", file=sys.stderr)
        return 64

    def progress(index, total, verdict):
        print(f"[{index}/{total}] {verdict.layer:<13} {verdict.url[:80]}", file=sys.stderr, flush=True)

    verdicts = batch.run(rows, browser_default=args.browser, capture_fn=None, progress=progress,
                         browser_name=args.browser_name, headless=not args.show,
                         check_terms=args.check_terms)
    if args.out:
        batch.write(args.out, verdicts)
        print(f"Wrote {len(verdicts)} result(s) to {args.out}", file=sys.stderr)
    print(batch.to_markdown(verdicts))
    return 0 if any(EXIT[v.layer] == 0 for v in verdicts) else 3
```

- Reading the CSV and the first test write of the output file are in one `try`. `OSError` covers a missing file; `ValueError` covers a bad header, no rows, too many rows, or a bad extension. All give exit 64 and "Bad batch".
- `batch.write(args.out, [])` writes an empty result file first. If the extension is wrong, it fails now, and not after a long run.
- `progress` prints one line per page to `stderr`: `[3/5] refused       http://...`. `{verdict.layer:<13}` pads the name to 13 characters so the columns line up. `flush=True` shows it immediately.
- `capture_fn=None`: the batch builds its own browser function per row, because `match` and `click` come from the CSV (`batch.run`, section 4).
- Output: write the file if `--out`, then ALWAYS print the Markdown table.
- Exit code of a batch: `0` if at least one row found a way (`EXIT[...] == 0`), else `3`. A batch never returns `2`: some pages may be stopped on purpose, and the code only says whether anything was found.

The last lines of the file (`if __name__ == "__main__": raise SystemExit(main())`) run `main` when the file is executed directly, and turn its return value into the process exit code.

## A worked example: a refused page and a bad needle

Command: `python -m finder http://127.0.0.1:8800/private/page --needle 1499`

1. `main(None)`: `build_parser()`, `parse_args` reads `sys.argv`. `args.url` is set, `args.needle = "1499"`, every switch is off, `args.match = "value"`, `args.click = []`.
2. `sys.stdout` is switched to UTF-8. `bool(args.batch)` is `False`, `bool(args.url)` is `True`: they differ, so the check passes. The needle is given.
3. `config.configure(None, None, None, None)` changes nothing. No `--batch`, so the single-page path runs.
4. `triage(url, "1499", use_browser=False, capture_fn=capture, match="value", clicks=[], check_terms=False, find_doors=False)`.
5. `_run`: `Needle("1499")` is fine. `legal.check` reads robots.txt (`Disallow: /private`). `/private/page` matches, so `Decision(False, "disallowed by robots.txt")`. `_run` returns `Verdict(layer="refused", recommendation="Stopped: disallowed by robots.txt.", requests_used=1)`. The page was never downloaded.
6. Back in `main`: `report.to_markdown(verdict)` is printed ("# Triage: Refused").
7. `return EXIT["refused"]`, which is `2`. `raise SystemExit(2)` makes the shell see exit code 2. This is what `test_cli_single_page_prints_code_and_exit_code` asserts.

With the needle `19` instead: `triage` raises `ValueError("number too short: ...")` before any request. `main` prints `Bad needle: number too short: it would match by accident. Use 3+ digits or a decimal (19.99)` on `stderr` and returns `64`.

## How to test it

```powershell
python -m pytest tests/test_realworld.py tests/test_triage.py -q -k "cli or configure"
python -m finder --version
python -m finder
echo $LASTEXITCODE
```

| Test | What it proves |
|---|---|
| `test_realworld.py::test_cli_single_page_prints_code_and_exit_code` | `/p/static` returns 0 and prints the selector; `/private/page` returns 2; `/p/blocked` returns 2. |
| `test_realworld.py::test_cli_argument_errors` | No arguments, a URL without `--needle`, URL plus `--batch`, `--delay 0.1`, and a missing batch file all return 64. |
| `test_realworld.py::test_cli_batch` | `--batch` plus `--out` writes the file and returns 0. |
| `test_realworld.py::test_configure_contact_delay_and_limits` | `configure` puts the contact in the User-Agent; a delay of 0.2, a timeout of 0 and a budget of 1 are refused. |
| `test_triage.py::test_cli_bad_needle_exit_code` | `--needle 19` returns 64 and prints "Bad needle". |

`python -m finder` with no arguments should print "Give either a URL with --needle, or --batch FILE.csv." and exit with 64.

## Questions the professor may ask

1. **What do the exit codes mean and why do they exist?** `0` a way was found, `2` the tool stopped on purpose (robots.txt, bot wall, login, forbidden API), `3` nothing found or an error, `64` bad arguments. They let a script or CI decide without reading the text. Splitting "stopped on purpose" (2) from "failed" (3) matters: a stop is a respected rule, not a bug.
2. **Why does the tool refuse `--delay 0.1`?** The politeness floor is 1 second (`config.MIN_DELAY`). `config.configure` raises `ValueError` for anything faster, and the CLI turns it into "Bad option" with exit 64. The tool is built so that a user cannot make it hammer a site by accident.

---

# Honest notes before you present

These are small facts about the code that a careful professor could find. Know them first.

1. **`terms.py` line 20 has five invisible backspace characters** instead of regex `\b`. Effect: a sentence whose only keyword is `scrape`/`scraping`/`scraper`, `robot(s)` or `bot(s)` is not detected as relevant (section 3). The tests pass because their sentences contain other keywords.
2. **The request budget (`MAX_REQUESTS = 30`) is enforced in the replay step.** The other steps are small by construction (1 robots.txt, 1 page, at most 5 redirect hops, at most 3 feeds, 1 terms page). Say it like that.
3. **`requests_used` counts a cached robots.txt check as one request**, so it is a safe upper bound, not an exact count of network calls.
4. **In `doors.look`, when a feed is `found` the loop breaks**, so the API doors after it keep the status `listed` and not `needs_key`. They are still shown.
5. **The `cli.py` docstring** lists the exit-0 verdicts without `official_feed`. The `EXIT` table, which is what the code uses, has it.
6. **Doors only open after `refused` or `blocked`** (line 189 of `triage.py`). A `login_wall`, an `api_forbidden` or an `error` does not trigger the door search, and batch mode never uses doors.
7. How this chapter was checked: the flows in the worked examples were run against the local demo shop (`python -m demo.shop` style, in a script), and the NYT door order was checked offline with a fake session. The pytest suite itself was not run while writing (pytest was not installed in that environment), so run `python -m pytest -q` yourself before the presentation.
