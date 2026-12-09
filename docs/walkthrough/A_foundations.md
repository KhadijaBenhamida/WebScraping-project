# Chapter A: The foundations

*Deep code walkthrough, chapter A. For a student who must understand every line and present the project to a professor.*

You do not need to know web scraping to read this chapter. Every new word is explained the first time it appears. The code quotes are copied by a script straight from the source files. Each quote shows the file name and the line numbers, so you can open the file and follow along.

---

## 0. What these eight files do together

The whole project answers one question:

> "The value I can see on this web page (a price, a title): where does it really come from, and what is the lightest way to get it with code?"

To answer it, the tool downloads the page and looks for the value in four places, one after the other. These four places are called **layers**:

- **L1**: the value is written in the raw HTML of the page.
- **L2**: the value is inside JSON data embedded in the page (JSON = a simple text format for data, like `{"price": 1499}`).
- **L3**: the value comes from a **hidden API**: a separate address that the page's JavaScript calls to get its data.
- **L4**: the value only appears after JavaScript runs, so a real browser is needed (the last resort).

Before any layer can work, the tool needs some **foundations**. These eight files are the foundations. Every other file (the layers, the triage logic, the command line, the web interface) uses them.

| File | Its one job | Think of it as |
|---|---|---|
| `config.py` | Holds the settings: timeout, pause between requests, who we are | the rule book |
| `legal.py` | Answers "may we fetch this URL?" by reading robots.txt | the permission desk |
| `fetch.py` | Downloads one page politely and safely | the polite courier |
| `needle.py` | Defines the value we look for and how it matches | the magnifying glass |
| `blocks.py` | Recognises "robots not welcome" pages and login pages | the stop-sign detector |
| `hints.py` | Finds free extra tips (feeds, sitemaps, paging) | the free tips |
| `snippet.py` | Writes ready-to-run Python and curl code | the code writer |
| `report.py` | Turns the final result into text for a human or a program | the printer |

One run, simplified (the real order is in `finder/triage.py`, function `_run`):

```text
you give: a URL and a needle (the value you see on the page)
   |
   v
needle.py    Needle("1499")             is the needle well-formed and not too short?
   |
legal.py     check(url)                 read robots.txt: may we fetch this? (config.py gives the name and timeout)
   |
   |   pause (config.py), then...
   v
fetch.py     fetch_page(session, url)   download; every redirect goes through legal.check again
   |
blocks.py    detect_block(...)          is it a bot wall or a login page? then STOP, do not fight it
   |
   v
layers L1..L4 look for the needle        (they call Needle.search / matches_* from needle.py)
   |
hints.py + snippet.py                    free hints + a ready-to-run script for the layer that was found
   |
report.py    to_markdown / to_json      the text the human (or a program) reads
```

The main design idea behind all of this: **be useful, but never impolite and never illegal**. Three of these files (`config.py`, `legal.py`, `fetch.py`) exist almost only for that. A fourth (`blocks.py`) makes sure the tool stops when a site says no.

### Words you need first

- **HTTP request / response**: your program asks a server for an address (the request); the server answers (the response) with a status code, headers and a body.
- **Status code**: a number in the answer. 200 = OK. 301/302/303/307/308 = redirect ("go to another address"). 401 = log in first. 403 = forbidden. 404 = not found. 429 = too many requests. 502/503/504 = the server is busy or broken for the moment.
- **Header**: a small "label: value" line that travels with a request or a response (for example `Content-Type: text/html`).
- **robots.txt**: a text file at the root of a site (`https://site/robots.txt`) where the owner tells robots which paths they may not visit. It is a polite request, not a lock.
- **User-Agent**: the header in which a program says who it is. Browsers say "Chrome"; our tool says "ApiFinder".
- **Session**: a `requests.Session` object. It reuses the connection and remembers settings between requests.
- **Timeout**: the longest we wait for an answer before giving up.
- **Regular expression (regex)**: a small pattern language to describe text. For example `\d` is a digit and `+` means "one or more".
- **Dataclass**: a Python class declared with `@dataclass`. Python writes the boring `__init__` for you, so it is just a labelled box of values.
- **Needle**: the value you can see on the page and want to locate (explained in section 4).

### How to run the examples in this chapter

Open a terminal in the project root, activate the virtual environment, then run the commands. On Windows PowerShell, run this first so that symbols like the pound sign print correctly: `$env:PYTHONIOENCODING="utf-8"`. The tests run with `python -m pytest <file> -v` (or `.venv\Scripts\python -m pytest ...` if you did not activate the environment).

---

## 1. `finder/config.py` (the settings)

### What this file is for

`config.py` is the one place where the tool's settings live: how long to wait for a site, how long to pause between two requests, and who we are (our User-Agent). It also keeps the list of sites that a human has reviewed.

The project needs it because politeness must be the same everywhere. All other files read these same numbers, so no corner of the code can "forget" to be polite. A small guard function also refuses settings that would make the tool aggressive.

### Walk through the code

*`finder/config.py`, lines 4-5:*

```python
VERSION = "0.4.0"
PROJECT_URL = "https://github.com/KhadijaBenhamida/WebScraping-project"
```

- `VERSION` is the tool's version number. It is put inside the User-Agent so a site owner can see which version of the robot visited.
- `PROJECT_URL` is the project's home page. It is the default "way to reach us".

*`finder/config.py`, lines 7-11:*

```python
TIMEOUT = 20            # seconds, on every request
DELAY_SECONDS = 2       # pause between two requests to the same site (never below MIN_DELAY)
MIN_DELAY = 1.0         # politeness floor: configure() refuses anything faster
MAX_REQUESTS = 30       # hard safety limit for one run
RETRY_PAUSE = 3         # seconds before the single retry after a timeout / 502 / 503 / 504
```

- Line 7, `TIMEOUT = 20`: wait at most 20 seconds for an answer. Without a timeout a request to a dead server could hang forever.
- Line 8, `DELAY_SECONDS = 2`: pause 2 seconds between two requests to the same site. This is the "politeness pause". A human clicks slowly; a robot that fires 100 requests per second can slow a small site down.
- Line 9, `MIN_DELAY = 1.0`: the floor. `configure()` (below) refuses any delay smaller than this. So even the user cannot make the tool too fast by accident.
- Line 10, `MAX_REQUESTS = 30`: the request budget of one run. In the code it is used to compute how many requests the replay step may still make (`triage.py`, line 157: `max(1, config.MAX_REQUESTS - used)`).
- Line 11, `RETRY_PAUSE = 3`: how long to wait before the single retry after a timeout or a 502/503/504 answer (used in `fetch.py` and `legal.py`).

The comments `#` at the end of each line are the author's explanation. Note the words "never below MIN_DELAY": the rule is written next to the number.

*`finder/config.py`, lines 13-16:*

```python
# An honest name with a way to reach us. Never a copied browser User-Agent (the browser must use this one too).
# Set your own contact (a URL or an address) with --contact or the APIFINDER_CONTACT variable.
CONTACT = os.environ.get("APIFINDER_CONTACT") or f"+{PROJECT_URL}"
USER_AGENT = f"Mozilla/5.0 (compatible; ApiFinder/{VERSION}; {CONTACT})"
```

- Lines 13-14 are comments that state the rule: the tool uses an **honest name with a way to reach us**. It never copies a browser's User-Agent. Even the Selenium browser used for layer L3 uses this same one (`l3_network.py` line 191 passes it with `--user-agent=`).
- Line 15: `os.environ.get("APIFINDER_CONTACT")` reads an environment variable (a setting that lives outside the program). If it is not set, it gives `None`, and `or` then picks the second value: `f"+{PROJECT_URL}"`. The `f"..."` is an f-string: the text inside `{ }` is replaced by the variable's value. So the default contact is `+https://github.com/KhadijaBenhamida/WebScraping-project`.
- Line 16: builds the User-Agent. With the defaults it is: `Mozilla/5.0 (compatible; ApiFinder/0.4.0; +https://github.com/KhadijaBenhamida/WebScraping-project)`. Well-known robots (Googlebot, Bingbot) use this same shape: "Mozilla/5.0 (compatible; Name/version; +link)". The important parts are the name `ApiFinder` and the link.

**Why it matters for legal.py:** robots.txt rules are written per robot name. `legal.py` looks for the name `apifinder` (lower case). So the name must always appear inside the User-Agent. A test checks exactly this.

*`finder/config.py`, lines 19-37:*

```python
def configure(contact: str | None = None, delay: float | None = None, timeout: float | None = None,
              max_requests: int | None = None) -> None:
    """Change the settings of this run. Raises ValueError if a value would make the tool impolite or useless."""
    global CONTACT, USER_AGENT, DELAY_SECONDS, TIMEOUT, MAX_REQUESTS
    if contact:
        CONTACT = contact.strip()
        USER_AGENT = f"Mozilla/5.0 (compatible; ApiFinder/{VERSION}; {CONTACT})"
    if delay is not None:
        if delay < MIN_DELAY:
            raise ValueError(f"the delay between requests cannot be below {MIN_DELAY} second(s)")
        DELAY_SECONDS = delay
    if timeout is not None:
        if timeout <= 0:
            raise ValueError("the timeout must be positive")
        TIMEOUT = timeout
    if max_requests is not None:
        if max_requests < 3:
            raise ValueError("at least 3 requests are needed (robots.txt, the page, one more)")
        MAX_REQUESTS = max_requests
```

- Line 19-20: the function takes four optional arguments. `str | None = None` means "a string, or None, and the default is None". `None` means "do not change this setting". `-> None` means the function returns nothing.
- Line 22, `global CONTACT, ...`: inside a function, assigning to a name creates a new local variable. `global` tells Python "these names are the module's variables from the top of the file, change those". Without this line, `TIMEOUT = timeout` would change nothing outside the function.
- Lines 23-25: if a contact was given (`if contact:` is false for `None` and for an empty string), store it without spaces around, then rebuild the User-Agent so it contains the new contact.
- Lines 26-29: for the delay we test `is not None` (not just `if delay:`). That is on purpose: `delay=0` is a value the user chose, so it must be checked and refused, not silently ignored. If it is smaller than `MIN_DELAY`, raise `ValueError` with a clear message.
- Lines 30-33: the timeout must be positive.
- Lines 34-37: at least 3 requests, because even the smallest useful run needs robots.txt, the page, and one more request. The error message says this.
- Raising `ValueError` stops everything at once with a clear sentence. The command line (`cli.py`, line 67) catches it and prints "Bad option: ..." (exit code 64).

*`finder/config.py`, lines 40-46:*

```python
# Sites that a human reviewed: robots.txt AND terms of use, with the date.
# Any other host still goes through the robots.txt gate, but the tool warns that the terms were not reviewed.
# Add a line only after reading the terms yourself.
ALLOWLIST: dict[str, str] = {
    "127.0.0.1": "local test shop (Day 4 lab), nobody is harmed",
    "localhost": "local test shop (Day 4 lab), nobody is harmed",
}
```

- `ALLOWLIST` is a dictionary: host name -> a note saying why it is trusted. The comment explains: these are sites where a **human** read robots.txt **and** the terms of use. A robot cannot judge terms of use; only a person can.
- Only the two local addresses are in it: the demo shop used in the lab and the tests. "Nobody is harmed" because it is our own fake shop on our own computer.
- For any other site the tool still checks robots.txt, but it adds the warning "Terms of use not reviewed for this site: read them yourself" (`triage.py` line 270). The comment says it clearly: "Add a line only after reading the terms yourself."
- `dict[str, str]` is a type hint: keys and values are strings.

### How it connects

- Who changes it: `cli.py` line 67 calls `config.configure(contact=..., delay=..., timeout=..., max_requests=...)` with the command-line options `--contact`, `--delay`, `--timeout`, `--max-requests`.
- Who reads it: `legal.py`, `fetch.py`, `triage.py`, `l3_network.py`, `l4_replay.py`, `snippet.py`, `doors.py`.
- **A detail worth knowing:** those files write `config.TIMEOUT` (they look the value up at the moment they need it). They do not write `from config import TIMEOUT` (which would copy the value once, at import time). That is why a later `configure()` call is seen everywhere.
- What it returns: `configure()` returns nothing. It changes the module variables, or raises `ValueError`.

### How to test it

Tests (both in `tests/test_realworld.py`):

- `test_configure_contact_delay_and_limits`: sets a contact and a delay of 1.5, then checks that a delay of 0.2, a timeout of 0 and `max_requests=1` all raise `ValueError`.
- `test_the_user_agent_still_names_the_robot_for_robots_txt`: checks that `legal.AGENT` ("apifinder") is inside the User-Agent.

Run them:

```bash
python -m pytest tests/test_realworld.py -k "configure or user_agent" -v
```

Try it yourself (the first line prints the User-Agent, the second raises the error):

```bash
python -c "from finder import config; print(config.USER_AGENT); config.configure(delay=0.2)"
```

Expected: the User-Agent line, then `ValueError: the delay between requests cannot be below 1.0 second(s)`.

### Questions the professor may ask

1. **Why does the tool say "ApiFinder" instead of pretending to be Chrome?**
   Honesty and transparency. The site owner can see who visits, read about the robot at the link, contact us, or block us by name. Hiding behind a browser name would be deception. The same name is used by the browser in layer L3.
2. **Why can the delay not be below 1 second?**
   To protect the server. A guard in `configure()` makes politeness a rule of the program, not a favour from the user. The robots.txt `Crawl-delay` can make the pause longer (the code uses `max(DELAY_SECONDS, crawl_delay)`), never shorter.
3. **What is the ALLOWLIST for, and why are only local addresses in it?**
   It marks the sites whose terms of use a human has read. Reading robots.txt is not the same as reading the terms. For every other site the tool warns that the terms were not reviewed.
4. **Why `global` in `configure()`?**
   Because the function must change the module's own variables. Without `global`, Python would make local copies and the real settings would never change.

---

## 2. `finder/legal.py` (the legal gate: robots.txt)

### What this file is for

`legal.py` answers one question before anything else: **"may we fetch this URL?"** It reads the site's `robots.txt` and applies its rules. It is called "Layer 0" in the file's docstring: it comes before all four layers.

The project needs it because scraping without asking is rude and can be unlawful. robots.txt is how a site owner says "robots, please stay out of these paths". The tool obeys it. If it cannot read robots.txt, it refuses (the safe default), except when the site says "there is no robots.txt" (a 404 answer), which means "no rule".

The file also writes its own robots.txt parser, because the standard Python parser (`urllib.robotparser`) does not understand the wildcards that real sites use. The file's docstring explains this: patterns like `Disallow: /search*`, `/*?sort=` and `/*.json$`.

### Walk through the code

**The rules in plain words (same as Google's, from the docstring):**

1. A group written for our robot name wins; if there is none, the `*` group (everyone) is used.
2. The **longest** matching rule wins.
3. If an Allow and a Disallow are equally long, **Allow wins**.
4. `*` matches anything; `$` means "the address ends here".
5. If no rule matches, the URL is allowed.

*`finder/legal.py`, lines 20-38:*

```python
AGENT = "apifinder"                                      # our robot name as a robots.txt would write it


@dataclass
class Decision:
    allowed: bool
    reason: str
    crawl_delay: float | None = None
    terms_reviewed: bool = False
    sitemaps: list[str] = field(default_factory=list)    # "Sitemap:" lines of robots.txt (free hints for the user)
    signals: str = ""                                    # "Content-Signal:" preferences (ai-train=no ...), if any


@dataclass
class Rules:
    rules: list[tuple[bool, str]]                        # (allow?, pattern)
    crawl_delay: float | None = None
    sitemaps: list[str] = field(default_factory=list)
    signals: str = ""
```

- Line 20, `AGENT = "apifinder"`: our robot name as it would be written in a robots.txt, in lower case.
- Lines 23-30, `Decision`: the answer of the legal gate. It is a dataclass, a labelled box with these fields:
  - `allowed`: True or False. The main answer.
  - `reason`: a sentence that explains the answer (it is shown to the user).
  - `crawl_delay`: seconds the site asks us to wait between requests, or None.
  - `terms_reviewed`: True only if the host is in `ALLOWLIST` (see `config.py`).
  - `sitemaps`: the `Sitemap:` lines found in robots.txt (free hints for the user).
  - `signals`: the `Content-Signal:` text, if any. This is a newer, optional line where some sites state their wishes about AI use (for example `ai-train=no`). The tool only reports it. It does not treat it as a rule.
- `field(default_factory=list)`: a default value written directly as `[]` would be one single list shared by all Decisions (a classic Python trap). `default_factory=list` creates a new empty list for each Decision.
- Lines 33-38, `Rules`: the parsed content of a robots.txt, for our robot only. `rules` is a list of pairs `(allow?, pattern)`: `(False, "/private")` means `Disallow: /private`.

*`finder/legal.py`, lines 41-44:*

```python
def robots_url(url: str) -> str:
    """The robots.txt address of the site that serves `url`."""
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}/robots.txt"
```

- `urlsplit(url)` cuts a URL into parts (scheme, netloc, path, query...).
- It builds the robots.txt address of the **same site**: same scheme (`https`) and same `netloc` (host and port). For `https://shop.example/a/b?x=1` the answer is `https://shop.example/robots.txt`. A robots.txt always sits at the root.

*`finder/legal.py`, lines 47-58:*

```python
def parse_robots(text: str, agent: str = AGENT) -> Rules:
    """The rules that apply to `agent`: its own group if there is one, else the "*" group."""
    groups: list[dict] = []                              # each: {"agents": [...], "rules": [...], "delay": None}
    current, in_rules = None, False
    sitemaps: list[str] = []
    signals = ""
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        name, value = (part.strip() for part in line.split(":", 1))
        field = name.lower()
```

- Line 47: `parse_robots(text, agent)` takes the robots.txt text and returns a `Rules` object for `agent` (default `apifinder`).
- Line 49: `groups` will hold the groups. In a robots.txt, one or more `User-agent:` lines are followed by `Allow:` / `Disallow:` lines. Together they form a group. Each group is a small dictionary.
- Line 50: `current` is the group we are building now. `in_rules` is a flag: "the current group already has rules".
- Lines 51-52: the lists we fill for sitemaps and the content signal.
- Line 53: go through the text line by line.
- Line 54: `raw.split("#", 1)[0]` throws away everything after `#` (a comment), then `.strip()` removes the spaces around.
- Lines 55-56: a line without a colon (empty line, junk) is ignored with `continue` (skip to the next line).
- Line 57: split on the **first** colon only (`split(":", 1)`). It matters because a value can itself contain colons, like `Sitemap: https://shop.example/sitemap.xml`. The generator expression strips spaces around both parts.
- Line 58: field names are not case-sensitive, so we use lower case. *Small detail:* the name `field` here is a local variable and hides the `field` imported from dataclasses at the top. It is harmless because this function never needs that import.

*`finder/legal.py`, lines 59-78:*

```python
        if field == "sitemap" and value.startswith("http"):
            sitemaps.append(value)
        elif field == "content-signal" and not signals:
            signals = value[:120]
        elif field == "user-agent":
            if current is None or in_rules:              # a new group starts after the previous one had rules
                current = {"agents": [], "rules": [], "delay": None}
                groups.append(current)
                in_rules = False
            current["agents"].append(value.lower())
        elif current is not None and field in ("allow", "disallow"):
            in_rules = True
            if value:                                    # "Disallow:" with nothing = allow everything
                current["rules"].append((field == "allow", value))
        elif current is not None and field == "crawl-delay":
            in_rules = True
            try:
                current["delay"] = float(value)
            except ValueError:
                pass
```

- Lines 59-60: a `Sitemap:` line, if the value starts with `http`, is saved.
- Lines 61-62: a `Content-Signal:` line is saved once (the first one), and cut to 120 characters (`value[:120]`) so a strange file cannot give us a huge text.
- Lines 63-68: a `User-agent:` line. A **new group** starts if there is no group yet (`current is None`) or if the current group already had rules (`in_rules`). Otherwise the line belongs to the same group. That is how two consecutive lines `User-agent: Bot1` and `User-agent: ApiFinder` share one set of rules. Line 68 saves the agent name in lower case.
- Lines 69-72: an `Allow` or `Disallow` line, only if a group exists (rules before any `User-agent` line are ignored). `in_rules = True` records that the group has rules now. An **empty** value (`Disallow:` with nothing) means "allow everything", so nothing is added. Otherwise the pair `(field == "allow", value)` is added: `True` for Allow, `False` for Disallow.
- Lines 73-78: a `Crawl-delay:` line. `float(value)` turns the text into a number. If the text is not a number, `float` raises `ValueError`, and `except ValueError: pass` ignores it.

*`finder/legal.py`, lines 79-83:*

```python
    own = [g for g in groups if agent in g["agents"]]
    chosen = own or [g for g in groups if "*" in g["agents"]]
    rules = [rule for g in chosen for rule in g["rules"]]
    delay = next((g["delay"] for g in chosen if g["delay"] is not None), None)
    return Rules(rules, delay, sitemaps[:5], signals)
```

- Line 79: `own` = the groups where our robot name is in the list of agents.
- Line 80: `chosen = own or [...]`: if `own` is empty (an empty list counts as false), use the groups of `*` instead. So a specific group **replaces** the star group; they are not merged.
- Line 81: put the rules of the chosen group(s) in one flat list (a list comprehension with two `for`).
- Line 82: `next(generator, None)` takes the first crawl delay that is not None (or None if there is none).
- Line 83: return a `Rules` object. Only the first 5 sitemaps are kept (`sitemaps[:5]`).

*`finder/legal.py`, lines 86-90:*

```python
def _matches(pattern: str, path: str) -> bool:
    regex = re.escape(pattern).replace(r"\*", ".*")
    if regex.endswith(r"\$"):
        regex = regex[:-2] + "$"
    return re.match(regex, path) is not None
```

- This function turns a robots.txt pattern into a regex and tests the path.
- `re.escape(pattern)` puts a backslash before every special character, so a `.` in `/data.json` means a real dot and not "any character". It also turns `*` into `\*`.
- `.replace(r"\*", ".*")` then turns the escaped star into `.*` (regex for "anything"). This is how the robots wildcard `*` works.
- Lines 88-89: after `re.escape`, a final `$` looks like `\$`. If the regex ends with it, those last two characters are replaced by a real `$` (the end anchor). So `/*.json$` only matches paths that end with `.json`.
- Line 90: `re.match` tests from the **start** of the path. So `/private` also matches `/private/page`: a rule is a prefix, unless it ends with `$`.

*`finder/legal.py`, lines 93-100:*

```python
def is_allowed(rules: Rules, url: str) -> bool:
    parts = urlsplit(url)
    path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
    best_length, allowed = -1, True                      # no matching rule: allowed
    for allow, pattern in rules.rules:
        if _matches(pattern, path) and (len(pattern) > best_length or (len(pattern) == best_length and allow)):
            best_length, allowed = len(pattern), allow
    return allowed
```

- Lines 94-95: `path` is the path **plus the query**: robots rules like `/*?sort=` talk about the query part. If the path is empty it becomes `/`.
- Line 96: start with `best_length = -1` and `allowed = True`. This is rule 5: with no matching rule the URL is allowed.
- Lines 97-99: for every rule, if its pattern matches, and it is **longer** than the best so far, or **equal in length and an Allow**, it becomes the new best. That is rule 2 (longest wins) and rule 3 (Allow wins a tie). The length of the pattern is used as a measure of how specific the rule is.
- Example: `Disallow: /shop` and `Allow: /shop/public`. The URL `/shop/public/a` matches both; the Allow is longer, so it wins and the URL is allowed.

*`finder/legal.py`, lines 103-109:*

```python
def _terms_reviewed(url: str) -> bool:
    return (urlsplit(url).hostname or "") in config.ALLOWLIST


def _valid_url(url: str) -> bool:
    parts = urlsplit(url)
    return parts.scheme in ("http", "https") and bool(parts.netloc)
```

- `_terms_reviewed`: True if the host name is in `config.ALLOWLIST`. `.hostname` has no port number, so `127.0.0.1:8000` becomes `127.0.0.1`. The `or ""` avoids a crash if there is no host.
- `_valid_url`: only `http` and `https` with a real host are accepted. A string like `not a url` or `ftp://...` is refused **before any network call**. A name that starts with `_` is a helper meant for use inside the file only.

*`finder/legal.py`, lines 112-129:*

```python
CACHE_SECONDS = 3600


def _read_robots(url: str, session, user_agent: str, sleep):
    """Download robots.txt (one retry after a timeout / 502-504). Returns (response, error_text)."""
    last_error = None
    for attempt in range(2):
        try:
            response = session.get(robots_url(url), timeout=config.TIMEOUT, headers={"User-Agent": user_agent})
        except requests.RequestException as error:
            last_error = f"robots.txt could not be read ({type(error).__name__}): refusing to be safe"
        else:
            if response.status_code not in (502, 503, 504):
                return response, None
            last_error = f"robots.txt answered {response.status_code}: refusing to be safe"
        if attempt == 0:
            sleep(config.RETRY_PAUSE)                    # a slow server is not a "no": ask once more, politely
    return None, last_error
```

- Line 112: `CACHE_SECONDS = 3600`: an answer is remembered for one hour.
- Lines 115-117: `_read_robots` downloads robots.txt. It receives the session, the User-Agent and a `sleep` function (the pause function is passed in so that tests can replace it with a function that does not wait). It returns two things: `(response, error_text)`.
- Line 118: `for attempt in range(2)`: at most two tries (the first one and one retry).
- Lines 119-120: `try:` the download. The timeout comes from `config.TIMEOUT`; the User-Agent header is sent.
- Lines 121-122: if the request fails (`requests.RequestException` is the parent of all network errors of the library), keep a clear error message with the error's type name.
- Lines 123-126: if no error happened (`else:` of a `try` runs only when nothing was raised): any status **except** 502/503/504 is returned right away (the caller decides what 404, 403... mean). For 502/503/504, remember the error text and go on.
- Lines 127-128: after the first failed try, wait `RETRY_PAUSE` seconds and try once more. The comment explains the thinking: "a slow server is not a no". After the second failure the loop ends.
- Line 129: both tries failed: return `(None, last_error)`.
- Why only one retry: the tool never hammers a server that is in trouble.
- *Detail:* this call uses the default behaviour of `requests`, which follows redirects automatically for robots.txt itself. The **page** is different: `fetch.py` follows its redirects by hand.

*`finder/legal.py`, lines 132-147:*

```python
def check(url: str, session=None, user_agent: str | None = None, sleep=time.sleep) -> Decision:
    """Decide whether `url` may be fetched. `session` is any object with .get(url, timeout=, headers=) (for tests).

    The answer for a site is remembered on the session for an hour: a batch of pages of one site reads its
    robots.txt once, not once per page.
    """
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
```

- Line 132: `check(url, session=None, user_agent=None, sleep=time.sleep)` is the main function of the file. The `session` and the `sleep` can be passed in. In real use the tool passes a real session. In tests a **fake session** answers instead, so tests need no internet and no waiting.
- Lines 138-139: an invalid URL is refused at once, no network.
- Line 140: use the given User-Agent, or the one from `config`.
- Line 141: is this host in the allowlist? (`terms_reviewed`).
- Line 142: if there is no session, create one.
- Line 143: `key` is the robots.txt address of this site. It is the cache key: one entry per site.
- Line 144: `getattr(session, "_robots_cache", None)` reads the cache stored on the session object, or None if there is none yet.
- Line 145: `cached` is the saved `(time, outcome)` for this site, if any.
- Line 146: the cache is valid if it exists and it is younger than an hour. `time.monotonic()` is a clock that only goes forward, which makes it safe for measuring how much time passed.
- Line 147: if the cache is valid, reuse the saved outcome. The result: a batch of pages from one site reads robots.txt **once**, not once per page.

*`finder/legal.py`, lines 148-164:*

```python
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
        try:
            if cache is None:
                cache = session._robots_cache = {}
            cache[key] = (time.monotonic(), outcome)
        except AttributeError:                                           # a session that refuses attributes: no cache
            pass
```

- Line 149: not cached, so download it.
- Lines 150-151: on any error the answer is **refuse**. The error is **not** cached ("try again next time").
- Lines 152-153: a 404 means the site publishes no robots.txt. The outcome is `("none", None)`: no rules.
- Lines 154-156: any other status that is not 200 (403, 401, 429, 500...) is refused with "refusing to be safe". This is the cautious choice: if we cannot read the rules, we do not guess. (Some big crawlers treat a 403 as "no rules"; this project chooses the stricter reading.)
- Lines 157-158: status 200: parse the text. The outcome is `("rules", Rules)`.
- Lines 159-164: store the outcome with the current time. `cache = session._robots_cache = {}` creates the dictionary and attaches it to the session in one line. If the session object does not allow new attributes, `AttributeError` is caught and we simply go on with no cache.

*`finder/legal.py`, lines 166-172:*

```python
    kind, rules = outcome
    if kind == "none":
        return Decision(True, "no robots.txt (404): no rule published", terms_reviewed=reviewed)
    if not is_allowed(rules, url):
        return Decision(False, "disallowed by robots.txt", terms_reviewed=reviewed, sitemaps=rules.sitemaps)
    return Decision(True, "allowed by robots.txt", crawl_delay=rules.crawl_delay, terms_reviewed=reviewed,
                    sitemaps=rules.sitemaps, signals=rules.signals)
```

- Line 166: unpack the outcome into `kind` and `rules`.
- Lines 167-168: no robots.txt: allowed, with the reason "no robots.txt (404): no rule published".
- Lines 169-170: the rules forbid this URL: `allowed=False`, reason "disallowed by robots.txt". The sitemaps are still returned.
- Lines 171-172: otherwise allowed. The decision also carries the crawl delay, the sitemaps and the content signal.
- Every Decision carries `terms_reviewed`, so the caller can warn about the terms.

### How it connects

- **First call of every run:** `triage.py` line 268, `decision = legal.check(url, session, sleep=sleep)`. If `decision.allowed` is False, the run stops with the verdict `refused`. The crawl delay sets the pause before the page (`max(config.DELAY_SECONDS, decision.crawl_delay or 0)`), `terms_reviewed` creates the terms warning, `signals` creates the usage-preferences warning.
- `fetch.py` line 98 calls it for **every redirect target**.
- `triage.py` line 142 calls it for the hidden API's address (its own host and path may have different rules). Line 206 asks for the sitemaps again (answered from the cache: no new request). Line 236 checks the terms-of-use page before reading it (cached if it is the same site). `doors.py` line 122 uses it too.
- Returns a `Decision`. `parse_robots` returns `Rules`, `is_allowed` returns True/False.

### How to test it

Tests in `tests/test_legal.py` (19 tests, all with a **fake session**, no internet):

- `test_robots_url`, `test_allowed_path_and_crawl_delay`, `test_disallowed_path`
- `test_specific_agent_rule_is_obeyed`, `test_specific_group_beats_star_group_and_groups_are_separate`, `test_several_user_agent_lines_share_one_group`
- `test_missing_robots_means_no_rule` (404), `test_server_error_refuses`, `test_network_error_refuses`
- `test_one_timeout_is_retried_once_then_it_works`, `test_a_503_is_retried_once_but_two_failures_still_refuse` (never more than one try plus one retry)
- `test_robots_is_read_once_per_site_per_session` (the cache), `test_sitemap_lines_are_collected`, `test_invalid_url_refuses_without_network`
- `test_wildcard_rules_are_understood` (`*` and `$`), `test_longest_rule_wins_and_allow_wins_a_tie`, `test_empty_disallow_comments_and_crawl_delay`, `test_disallow_everything`
- `test_terms_reviewed_only_for_allowlisted_hosts`

```bash
python -m pytest tests/test_legal.py -v
```

Try the rules without any network:

```bash
python -c "from finder import legal; r = legal.parse_robots('User-agent: *\nDisallow: /private\nAllow: /private/public\n'); print(legal.is_allowed(r, 'https://x.example/private/a'), legal.is_allowed(r, 'https://x.example/private/public/a'), legal.is_allowed(r, 'https://x.example/home'))"
```

Expected: `False True True` (the Allow is longer than the Disallow, so it wins for the second URL).

Try the whole gate with a fake session. Save this as `try_legal.py` in the project root and run `python try_legal.py`:

```python
# try_legal.py  (run it from the project root: python try_legal.py)
from finder import legal


class Reply:
    def __init__(self, status_code=200, text=""):
        self.status_code, self.text = status_code, text


class FakeSession:
    def __init__(self, reply):
        self.reply, self.asked = reply, []

    def get(self, url, timeout=None, headers=None):
        self.asked.append(url)
        return self.reply


robots = "User-agent: *\nDisallow: /private\nCrawl-delay: 3\n"
session = FakeSession(Reply(200, robots))
print(legal.check("https://shop.example/product/1", session))
print(legal.check("https://shop.example/private/x", session))
print("downloads of robots.txt:", len(session.asked))            # 1: the second answer came from the cache
print(legal.check("https://shop.example/x", FakeSession(Reply(403)), sleep=lambda s: None))
print(legal.check("https://shop.example/x", FakeSession(Reply(404))))
```

Expected: the first is allowed with `crawl_delay=3.0`; the second is `disallowed by robots.txt`; the download count is 1; the 403 gives `refusing to be safe`; the 404 gives `no robots.txt (404): no rule published`.

### Questions the professor may ask

1. **Why did you write your own robots.txt parser?**
   The standard `urllib.robotparser` ignores the wildcards `*` and `$` that real sites use (the file's docstring says so). A parser that misses `Disallow: /search*` would let the tool visit pages the owner closed. Ours follows Google's rules: specific group first, longest rule wins, Allow wins a tie.
2. **What happens when robots.txt cannot be read?**
   The tool refuses (network error, 5xx after one retry, 401, 403, 429...). Only a 404 means "no robots.txt, no rule" and is allowed. The reason: if we cannot see the owner's wishes, we do not guess in our own favour.
3. **Is obeying robots.txt enough to be legal?**
   No. robots.txt is a request from the owner, not a law, and it is not the terms of use. That is why `Decision` has `terms_reviewed`, why the `ALLOWLIST` exists, and why the tool warns "Terms of use not reviewed" and can read the terms (`--check-terms`). The final judgement belongs to a human.
4. **Why does `check` get the `session` and `sleep` as arguments?**
   So it can be tested without internet and without waiting: tests pass a fake session and a `sleep` that does nothing. It also lets the cache live on the session, so the whole run shares it.


---

## 3. `finder/fetch.py` (polite HTTP)

### What this file is for

`fetch.py` downloads one page, safely. "Safely" means three things: it decodes the text correctly, it never follows a redirect blindly, and it refuses to treat a file or a giant answer as a web page.

The project needs it because the `requests` library has two behaviours that are dangerous for a polite robot. First, it follows redirects silently, so a page we may fetch could send us to a page robots.txt forbids, or to another site. Second, when a page does not declare its character set, `requests` guesses ISO-8859-1, so `£` becomes `Â£` and a needle with `£`, `€` or an accent silently fails. The file's docstring names both problems.

### Walk through the code

*`finder/fetch.py`, lines 17-18:*

```python
MAX_REDIRECTS = 5
REDIRECT_CODES = {301, 302, 303, 307, 308}
```

- `MAX_REDIRECTS = 5`: we follow at most 5 redirects. After that it is an error (a redirect loop would otherwise run forever).
- `REDIRECT_CODES`: the status codes that mean "go to another address": 301, 302, 303, 307, 308. It is a set `{...}`, which is fast to test with `in`.

*`finder/fetch.py`, lines 21-33:*

```python
def content_type(response) -> str:
    return ((getattr(response, "headers", None) or {}).get("content-type") or "").lower()


def decode(response) -> str:
    """The text of a response. If the server did not declare a charset, try UTF-8 before requests' ISO-8859-1 guess."""
    raw = getattr(response, "content", None)
    if raw is None or "charset" in content_type(response):
        return response.text
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return response.text
```

- Lines 21-22, `content_type`: returns the `Content-Type` header in lower case, or an empty string. `getattr(response, "headers", None) or {}` is defensive: if the object has no headers (a fake object in a test), use an empty dictionary instead of crashing. `.lower()` makes comparisons easy. (With the real `requests`, header names are case-insensitive.)
- Lines 25-26, `decode`: the docstring says what it does: try UTF-8 before the guess of `requests`.
- Line 27: `raw` = the raw bytes of the body.
- Lines 28-29: if there are no raw bytes, or if the server **declared a charset** (the word "charset" is in the Content-Type), trust `response.text`. When the server declares an encoding, `requests` is right.
- Lines 30-33: otherwise try to decode the bytes as UTF-8 (the most common encoding on the web). If the bytes are not valid UTF-8, Python raises `UnicodeDecodeError` and we fall back to `response.text`.
- Why this works: the pound sign is two bytes in UTF-8. Read as ISO-8859-1, those two bytes become the two characters `Â£`. And text that is not UTF-8 almost always contains byte patterns that are invalid in UTF-8, so the "try UTF-8 first" test fails loudly and we fall back safely.

*`finder/fetch.py`, lines 36-53:*

```python
MAX_BYTES = 15_000_000
_BINARY_PREFIXES = ("image/", "audio/", "video/", "font/")
_BINARY_TYPES = ("application/pdf", "application/zip", "application/octet-stream", "application/gzip",
                 "application/x-", "application/vnd.", "application/msword")


def not_a_page(response) -> str | None:
    """Why this answer must not be searched as a web page (a file, or far too big), else None."""
    kind = content_type(response).split(";")[0].strip()
    if kind.startswith(_BINARY_PREFIXES) or kind.startswith(_BINARY_TYPES):
        return f"The URL is a file ({kind}), not a web page. Download it directly if you are allowed to."
    try:
        size = int((getattr(response, "headers", None) or {}).get("Content-Length", 0))
    except ValueError:
        size = 0
    if size > MAX_BYTES:
        return f"The answer is {size // 1_000_000} MB: far too big to be a product page (limit {MAX_BYTES // 1_000_000} MB)."
    return None
```

- Line 36: `MAX_BYTES = 15_000_000`: 15 million bytes (15 MB). The underscores are only for readability.
- Lines 37-39: two tuples of content types that are files, not pages: images, audio, video, fonts, PDF, zip, binary streams, Office documents (`application/vnd.`), and anything starting with `application/x-`.
- Lines 42-43, `not_a_page`: returns a sentence explaining why the answer must **not** be searched as a web page, or `None` if it is fine.
- Line 44: `content_type(response).split(";")[0].strip()` keeps the type only. `text/html; charset=utf-8` becomes `text/html`.
- Lines 45-46: `startswith` accepts a tuple, so one test checks all prefixes. If it is a file, return the message "The URL is a file (...), not a web page."
- Lines 47-50: read the `Content-Length` header (the size the server announces). If it is missing, the default is 0. If it is not a number, `int()` raises `ValueError` and we use 0.
- Lines 51-52: bigger than the limit: return the message "far too big to be a product page". `size // 1_000_000` is whole-number division, giving megabytes.
- Line 53: otherwise `None`.
- *Limit to remember:* the size test only sees what the server announces. A server that does not send `Content-Length` is not caught here.

*`finder/fetch.py`, lines 56-61:*

```python
@dataclass
class Fetched:
    response: object
    url: str                                  # the address that finally answered
    requests_used: int
    refused: legal.Decision | None = None     # set when a redirect led somewhere robots.txt forbids
```

- `Fetched` is the result of a download (a dataclass):
  - `response`: the response object of the last request.
  - `url`: the address that finally answered (after redirects).
  - `requests_used`: how many requests were made. It feeds the "Requests used" line of the report.
  - `refused`: normally `None`. If a redirect led to a place robots.txt forbids, it holds the `Decision` that explains why.

*`finder/fetch.py`, lines 64-86:*

```python
RETRY_STATUS = {502, 503, 504}


def _get_with_one_retry(session, url: str, sleep):
    """GET without following redirects. One polite retry after a timeout, a dropped connection or a 502/503/504.
    Returns (response, requests_made). Raises requests.RequestException if the second try fails too."""
    for attempt in range(2):
        try:
            extra = {"stream": True} if isinstance(session, requests.Session) else {}   # headers first, body later
            response = session.get(url, timeout=config.TIMEOUT, headers={"User-Agent": config.USER_AGENT},
                                   allow_redirects=False, **extra)
        except (requests.Timeout, requests.ConnectionError):
            if attempt == 1:
                raise
        else:
            if response.status_code not in RETRY_STATUS or attempt == 1:
                return response, attempt + 1
            retry_after = (getattr(response, "headers", None) or {}).get("Retry-After", "")
            if retry_after.isdigit():                       # the server says when: wait that long (max 30 s)
                sleep(min(int(retry_after), 30))
                continue
        sleep(config.RETRY_PAUSE)
    raise AssertionError("unreachable")
```

- Line 64: the statuses that deserve one retry: 502, 503, 504 ("server busy").
- Lines 67-69: the docstring: GET **without** following redirects, with one polite retry. It returns `(response, requests_made)`. If the second try also fails with a network error, the error is raised.
- Line 70: `for attempt in range(2)`: attempt 0 and attempt 1 (so at most 2 requests).
- Line 72: `stream=True` means "download the headers now and the body later". This lets `not_a_page` look at the type and size **before** the body is downloaded. It is added only for a real `requests.Session` (`isinstance`), so fake sessions in tests do not need to accept it.
- Lines 73-74: the real request: with the timeout and the honest User-Agent from `config`, and `allow_redirects=False`. This is the key line: **we stop `requests` from following redirects**, because we want to check each one ourselves.
- Lines 75-77: on a timeout or a connection error: if it was the second attempt, raise the error again. If it was the first, do nothing here (the code continues to line 85).
- Lines 78-80: no error. If the status is not retryable, or this was the second attempt, return the answer with the number of requests made (`attempt + 1`).
- Lines 81-84: it is a 502/503/504 on the first attempt. Read the `Retry-After` header (the server tells us how long to wait). If it is only digits, wait that many seconds, but never more than 30 (`min(..., 30)`), then `continue` (try again, skipping the generic pause). Only a number of seconds is understood; the date form of this header falls back to the normal pause.
- Line 85: the generic pause of `RETRY_PAUSE` (3 s) before the second try.
- Line 86: `raise AssertionError("unreachable")`: the loop always returns or raises by the second attempt. This line only documents it, and would warn us if a future change broke that.

| Attempt | What happened | What the code does |
|---|---|---|
| 1 | timeout or connection error | wait 3 s, try again |
| 1 | 502/503/504 with `Retry-After: 5` | wait 5 s (at most 30), try again |
| 1 | 502/503/504 without it | wait 3 s, try again |
| 1 | any other status | return it |
| 2 | network error | raise it |
| 2 | any status, even 503 | return it |

*`finder/fetch.py`, lines 89-106:*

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

- Line 89: `fetch_page(session, url, sleep)` is the public function.
- Line 91: `used` counts requests; `current` is the address we are fetching now.
- Line 92: `range(MAX_REDIRECTS + 1)` is 6 rounds: the first request plus 5 redirects.
- Lines 93-94: download one address (with the retry rule) and add the number of requests to `used`.
- Line 95: read the `Location` header (where the redirect points).
- Line 96: is it a redirect status **and** does it have a `Location`? A 3xx without a `Location` cannot be followed, so it is returned as a normal answer at line 105.
- Line 97: `urljoin(current, location)` turns a relative address like `/new` into a full one (`https://a.example/new`) using the current address.
- Line 98: **the legal gate again**, on the new address. If the redirect goes to another site, that site's robots.txt is read. This is the whole point of the file.
- Line 99: count one request for this check. (If the answer came from the cache, the real number is smaller, so the counter errs on the safe side.)
- Lines 100-101: if the new address is not allowed, return a `Fetched` with `refused` set. The forbidden page is **never downloaded**; `response` is the redirect answer itself.
- Line 102: otherwise pause politely before the next request: the larger of our delay and the site's `Crawl-delay`.
- Lines 103-104: move to the new address and loop again.
- Line 105: not a redirect: return the answer, the final address and the count.
- Line 106: if the loop ends, there were too many redirects: raise `requests.TooManyRedirects`. The caller (`triage.py` line 281) catches `requests.RequestException` and reports an "error" verdict.

### How it connects

- `triage.py` line 280 calls `fetch.fetch_page(session, url, sleep)` right after the legal gate and the pause. It checks `fetched.refused` (verdict `refused`), compares `fetched.url` with the original URL (to warn "Redirected to ..."), and adds `fetched.requests_used` to its counter.
- Helpers used by other files: `fetch.not_a_page` (`triage.py` lines 252 and 295, `doors.py` line 135), `fetch.decode` (`triage.py` lines 256 and 300, `doors.py` line 138, `l4_replay.py` line 61), `fetch.content_type` (`triage.py` line 301, to know if the answer is JSON).
- `fetch.py` itself calls `legal.check` for every redirect and reads `config.TIMEOUT`, `config.USER_AGENT`, `config.RETRY_PAUSE`, `config.DELAY_SECONDS`.
- Returns a `Fetched`, or raises a `requests` error.

### How to test it

Tests in `tests/test_fetch_and_fixes.py`:

- Encoding: `test_utf8_page_without_charset_is_decoded_correctly`, `test_declared_charset_is_respected`, `test_invalid_utf8_falls_back_to_requests_text`, `test_needle_with_a_currency_symbol_now_matches_a_utf8_page_without_charset`.
- Redirects: `test_redirect_to_an_allowed_page_is_followed_and_reported`, `test_redirect_to_a_forbidden_page_is_refused_and_never_downloaded`, `test_redirect_to_another_site_checks_that_sites_robots`, `test_redirect_loop_is_an_error_not_an_infinite_loop`, `test_fetch_page_raises_on_too_many_redirects`.

Other tests that cover this file:

- `tests/test_real_redirects.py`: the same redirect cases over real HTTP against the local demo shop.
- `tests/test_realworld.py`: `test_a_503_is_retried_once_over_real_http` (robots.txt + the 503 + the retry = 3 requests), `test_a_monster_answer_is_refused_by_its_declared_size`, `test_a_pdf_url_is_reported_as_a_file_not_searched`.

```bash
python -m pytest tests/test_fetch_and_fixes.py tests/test_real_redirects.py -v
```

Try it with a fake internet. Save as `try_fetch.py` in the project root and run `python try_fetch.py`:

```python
# try_fetch.py  (run it from the project root: python try_fetch.py)
from finder import fetch


class Reply:                                   # a fake answer, like requests.Response
    def __init__(self, status_code=200, text="", headers=None):
        self.status_code, self.text, self.headers = status_code, text, headers or {}


class FakeSession:                             # a fake "internet": a dictionary of URL -> answer
    def __init__(self, routes):
        self.routes, self.asked = routes, []

    def get(self, url, timeout=None, headers=None, **kwargs):
        self.asked.append(url)
        return self.routes[url]


routes = {
    "https://a.example/robots.txt": Reply(200, "User-agent: *\nDisallow: /private\n"),
    "https://a.example/old": Reply(302, headers={"Location": "/private/secret"}),
}
session = FakeSession(routes)
fetched = fetch.fetch_page(session, "https://a.example/old", sleep=lambda seconds: None)
print("stopped at :", fetched.url)
print("refused    :", fetched.refused.reason)
print("requests   :", fetched.requests_used)
print("asked      :", session.asked)
```

Expected output:

```text
stopped at : https://a.example/private/secret
refused    : disallowed by robots.txt
requests   : 2
asked      : ['https://a.example/old', 'https://a.example/robots.txt']
```

Look at the last line: the forbidden address `/private/secret` was **never requested**. Only the redirecting page and robots.txt were.

### Questions the professor may ask

1. **Why do you follow redirects by hand instead of letting `requests` do it?**
   A redirect can point to a path robots.txt forbids, or to another website with its own rules. `requests` would follow it silently. By hand, we run the legal gate on each new address before downloading it, and we stop after 5 redirects.
2. **What is the encoding problem and how do you solve it?**
   With no declared charset, `requests` reads the page as ISO-8859-1, so `£` becomes `Â£` and a needle with `£`, `€` or an accent would miss. We try UTF-8 first on the raw bytes and fall back to `response.text` if the bytes are not valid UTF-8. If the server declares a charset, we trust it.
3. **Why only one retry, and why respect `Retry-After`?**
   A server that answers 502/503/504 is struggling. Hammering it makes it worse. One retry covers a short hiccup. If the server says how long to wait (`Retry-After`), we wait that long (up to 30 s).
4. **What is `stream=True` for?**
   It downloads the headers first and the body later. So `not_a_page` can see "this is a PDF" or "this is 90 MB" and the caller can close the connection instead of downloading it (`triage.py` line 297 does `response.close()`).

---

## 4. `finder/needle.py` (what the needle is and how matching works)

### What this file is for

The **needle** is a value you can *see* on the page: a price like `1499`, or a title like `Oversized Polo`. The page is the haystack. The tool looks for the needle in every layer (HTML, embedded JSON, network answers, rendered page). The layer where it is found tells you where the data really comes from.

`needle.py` defines the `Needle` class: it turns what the user typed into a precise search pattern. The hard part is **numbers**. The same price is written in many ways (`1499`, `1,499.00`, `1 499,00 €`, `₹ 1499`). A needle `1499` must match all of them. But it must **not** match `14.99`, `14999` or `1499.50`: a wrong match would send the user to the wrong layer. So the file is careful about both: match every real format, reject look-alikes.

### Walk through the code

*`finder/needle.py`, lines 9-11:*

```python
_SEP = r"[ ,.  ]"                       # thousands separators seen in the wild
_NUMBER = re.compile(r"(\d{1,3}(?:[ ,.  ]\d{3})+|\d+)(?:[.,](\d{1,2}))?")
_CURRENCY = re.compile(r"[€$£₹¥]|\b(?:EUR|USD|GBP|INR|Rs)\b\.?", re.IGNORECASE)
```

- Line 9, `_SEP`: the characters that people use as a **thousands separator**: a normal space, a comma, a dot, a no-break space (`\xa0`, U+00A0) and a narrow no-break space (` `, U+202F). The last two look like spaces but are different characters. Web pages and currency formats use them a lot, so they must be handled. The brackets `[ ... ]` mean "any one of these characters". The `r"..."` prefix is a raw string, so backslashes are kept as they are.
- Line 10, `_NUMBER`: describes what a number needle may look like.
  - `\d` is a digit; `{1,3}` means 1 to 3 times; `+` means one or more; `?` means optional; `(?: ... )` is a group that is not captured.
  - Group 1: `\d{1,3}(?:SEP\d{3})+` is "1 to 3 digits, then one or more blocks of separator + exactly 3 digits" (like `1,499` or `12 345 678`), **or** `\d+` (just digits, like `1499`).
  - Group 2: `(?:[.,](\d{1,2}))?` is an optional decimal part: a dot or comma, then 1 or 2 digits.
  - So `1.499` is read as 1499 (a thousands separator), and `19.99` as 19 and 99 (a decimal), because a thousands block needs exactly 3 digits.
- Line 11, `_CURRENCY`: currency signs (`€ $ £ ₹ ¥`) or currency words (`EUR USD GBP INR Rs`), ignoring upper/lower case (`re.IGNORECASE`). `\b` marks a word boundary. These are removed from the needle before reading the number.

*`finder/needle.py`, lines 14-27:*

```python
def _number_regex(int_digits: str, decimals: str | None) -> re.Pattern:
    digits = int_digits.lstrip("0") or "0"
    chunks = []
    while len(digits) > 3:                         # 1499 -> ["1", "499"]
        chunks.insert(0, digits[-3:])
        digits = digits[:-3]
    chunks.insert(0, digits)
    body = (_SEP + "?").join(chunks)
    if decimals and int(decimals) != 0:
        decimals = decimals.rstrip("0")            # 19.90 is stored as 19.9 by many sites
        body += r"[.,]" + decimals + "0?"
    else:
        body += r"(?:[.,]0{1,2})?"                 # 1499 also matches 1499.00
    return re.compile(r"(?<![\d.,])" + body + r"(?!\d|[.,]\d)")
```

This function builds the real search pattern for a number. Take `Needle("1499")` as the example.

- Line 15: remove leading zeros (`0149` is `149`); if nothing is left use `"0"`.
- Lines 16-20: cut the digits in blocks of three **from the right**: `1499` becomes `["1", "499"]`. `insert(0, ...)` puts each block at the front.
- Line 21: join the blocks with an **optional** separator: `_SEP + "?"` is "a separator, or nothing". So `1499`, `1,499`, `1 499` and `1.499` all fit.
- Lines 22-24: if there is a decimal part that is not zero (`19.99`): strip trailing zeros (`19.90` becomes `9`, because many sites print `19.9`), and require `[.,]` then the decimals, then an optional `0`. So `19.9` and `19.90` both match.
- Lines 25-26: otherwise (a whole number like `1499`): allow an optional `.0` or `.00` at the end, so `1499` also matches `1499.00`.
- Line 27: add the **guards**: `(?<![\d.,])` at the start and `(?!\d|[.,]\d)` at the end. They are called lookbehind and lookahead: they look at the neighbouring characters without including them in the match.
  - Start guard: the match must **not** be preceded by a digit, a dot or a comma. This rejects `21499` and `a.1499`.
  - End guard: the match must **not** be followed by a digit, or by a dot/comma and a digit. This rejects `14999` and `1499.50`.
- The final pattern for `1499` is: `(?<![\d.,])1[ ,.\xa0 ]?499(?:[.,]0{1,2})?(?!\d|[.,]\d)`.

| Text | Needle `1499` matches? | Why |
|---|---|---|
| `1499` | yes | exact |
| `1,499.00` | yes | optional separator, optional `.00` |
| `1 499,00 €` | yes | space separator, decimal comma, the euro sign is not a digit |
| `₹ 1499` | yes | the rupee sign is not a digit |
| `14.99` | no | that is fourteen and ninety-nine cents |
| `14999` | no | followed by a digit (end guard) |
| `21499` | no | preceded by a digit (start guard) |
| `1499.50` | no | followed by `.5` (end guard) |

*`finder/needle.py`, lines 30-31:*

```python
def _squash(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())
```

- `_squash` makes a text lower case and removes everything that is not a letter or a digit. `Tag Name`, `tag_name` and `tagName` all become `tagname`. It is used to compare JSON key names.

*`finder/needle.py`, lines 34-51:*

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

- Line 35: `__init__` runs when you write `Needle("1499")`.
- Line 36: `(raw or "").strip()`: `None` becomes an empty string, and spaces around are removed.
- Lines 37-38: an empty needle is an error (`ValueError`).
- Lines 39-40: keep the original text in `self.raw`. `self.cents` starts as `None` (explained below).
- Line 41: remove the currency signs and words, then strip.
- Line 42: `fullmatch` means the **whole** cleaned text must look like a number (not just a part).
- Lines 43-45: it is a number: `kind = "number"`; keep only the digits of the integer part (`re.sub(r"\D", "", ...)` removes every non-digit).
- Lines 46-47: **the safety rule against accidents.** If the integer part has fewer than 3 digits (after removing leading zeros) and there is no decimal part, refuse. A needle like `19` or `5` would match dates, ids and many random places. `19.99` is allowed because it has decimals, which makes it specific.
- Line 48: build the regex with `_number_regex`.
- Lines 49-51: **cents.** Some APIs store `24.90` as the whole number `2490` (cents). For a needle with a non-zero decimal part, compute that integer: `24 * 100 + 90 = 2490`. `ljust(2, "0")` makes `24,9` into `90` so it also gives 2490. The line is a conditional expression: `value if condition else None`. For a whole-number needle (`1499`) `cents` stays `None`: a whole number is never read as cents.

*`finder/needle.py`, lines 52-57:*

```python
        else:
            self.kind = "text"
            text = " ".join(raw.split())
            if len(text) < 3:
                raise ValueError("text too short: it would match by accident (3+ characters)")
            self._regex = re.compile(re.escape(text).replace(r"\ ", r"\s+"), re.IGNORECASE)
```

- Lines 52-53: not a number: `kind = "text"`.
- Line 54: `" ".join(raw.split())` collapses any run of spaces, tabs and newlines into one space.
- Lines 55-56: a text needle must have at least 3 characters (same reason as above).
- Line 57: `re.escape(text)` makes all special characters literal, then `.replace(r"\ ", r"\s+")` turns each escaped space into `\s+` ("one or more whitespace characters"). With `re.IGNORECASE`, `Oversized Polo` matches `The oversized   POLO shirt` and also a line break between the words.

*`finder/needle.py`, lines 59-61:*

```python
    def search(self, text: str) -> list[tuple[int, int]]:
        """Every (start, end) where the needle appears in `text`."""
        return [(m.start(), m.end()) for m in self._regex.finditer(text)]
```

- `search` returns **every** place where the needle appears in a text, as a list of `(start, end)` positions. `finditer` yields each match; `m.start()` and `m.end()` are its positions. Layers L1 and L2 use these positions to show a short piece of text around each hit.

*`finder/needle.py`, lines 63-69:*

```python
    def matches_scalar(self, value: Any) -> bool:
        """Does a JSON value (string, int, float) contain the needle? Booleans and None never match."""
        if isinstance(value, bool) or value is None:
            return False
        if isinstance(value, (int, float, str)):
            return bool(self._regex.search(str(value)))
        return False
```

- `matches_scalar` is for JSON data. A "scalar" is a simple value (string, number). The docstring says: booleans and `None` never match.
- Line 65: `isinstance(value, bool)` is tested **first**, on purpose. In Python `True` is also an integer. And `str(True)` is `"True"`, which a text needle like `true` would match. A JSON flag `"in_stock": true` must not look like a hit.
- Lines 67-68: for `int`, `float` or `str`, turn it into text (`str(value)`) and test the regex with `search` (anywhere in the text). `1499.0` becomes `"1499.0"`, which the optional `.0` accepts.
- Line 69: lists, dictionaries and anything else: `False`.

*`finder/needle.py`, lines 71-77:*

```python
    def matches_cents(self, value: Any) -> bool:
        """Is this JSON value the needle written in cents (2490 for 24.90)? Only for decimal needles, only integers."""
        if self.cents is None or isinstance(value, bool):
            return False
        if isinstance(value, int):
            return value == self.cents
        return isinstance(value, str) and value.strip().isdigit() and int(value) == self.cents
```

- `matches_cents` answers: "is this JSON value the needle written in cents (`2490` for `24.90`)?"
- Line 73: if the needle has no cents value (a whole-number needle), or the value is a boolean: `False`.
- Lines 75-76: an integer must equal `self.cents` exactly.
- Line 77: a string of digits (`"2490"`) is also accepted. A float like `24.9` is not: it would already be found by `matches_scalar`.
- Why it exists: if a price is shown as `24.90` and stored as `2490`, a plain search would never find it. The tool then reports it with a warning that the match is "whole cents", to be checked by the user.

*`finder/needle.py`, lines 79-81:*

```python
    def matches_key(self, key: Any) -> bool:
        """Is this JSON key the needle? 'tag_name', 'tagName' and 'Tag Name' are the same key."""
        return _squash(str(key)) == _squash(self.raw) and len(_squash(self.raw)) >= 3
```

- `matches_key` is for the option `match="key"`: the user types a **field name** instead of a value. It compares the squashed names, and the needle must have at least 3 squashed characters. So the needle `tag_name` matches the keys `tagName` and `Tag Name`, but not `tag`.

*`finder/needle.py`, lines 87-90:*

```python
def snippet(text: str, start: int, end: int, width: int = 40) -> str:
    """A short piece of text around a match, on one line."""
    piece = text[max(0, start - width):end + width]
    return " ".join(piece.split())
```

- This is a plain function, not part of the class. It cuts a short piece of text around a match (`width` characters on each side) so that the report can show the **evidence**. `max(0, start - width)` avoids a negative index. `" ".join(piece.split())` puts it on one line.
- Do not confuse it with the file `snippet.py` (section 7): this one is a *text excerpt* (`needle.snippet`), that one writes *code*.

### How it connects

- `triage.py` line 267 creates the needle: `needle = Needle(needle_text)`. A bad needle (empty, `19`, `ab`) raises `ValueError` and the command line prints "Bad needle: ...".
- `l1_html.py` calls `needle.search(...)` on the page text and on attribute values.
- `l2_embedded.py` uses `matches_key`, `matches_scalar` and `matches_cents` while it walks through embedded JSON, and `search` on script text.
- `l3_network.py` and `l4_replay.py` use `search` on API answers. `doors.py` uses `search` on feed items.
- `snippet()` (the function) is imported by `l1_html.py`, `l2_embedded.py` and `doors.py`.
- Returns: lists of positions, booleans, or a short text.

### How to test it

Tests in `tests/test_needle.py`:

- `test_number_needle_matches_formats` and `test_number_needle_rejects_lookalikes` (the two tables above, run on 7 and 6 sample texts).
- `test_decimal_needle`, `test_trailing_zero_decimals_are_optional`, `test_formatted_needle_is_understood`.
- `test_text_needle_ignores_case_and_spacing`.
- `test_dangerous_needles_are_refused` (`""`, `"   "`, `"19"`, `"ab"`, `"5"`).
- `test_matches_scalar` (also `True`, `None` and a list are refused).

Cents are tested in `tests/test_limits.py`: `test_a_whole_number_needle_is_never_read_as_cents` (it checks `Needle("24.90").cents == 2490` and `Needle("1499").cents is None`).

```bash
python -m pytest tests/test_needle.py -v
```

Try it:

```bash
python -c "from finder.needle import Needle; n = Needle('1499'); print([bool(n.search(t)) for t in ['1499', '1,499.00', '1 499,00 €', '₹ 1499', '14.99', '14999', '1499.50']])"
```

Expected: `[True, True, True, True, False, False, False]`.

```bash
python -c "from finder.needle import Needle; n = Needle('24.90'); print(n.cents, n.matches_cents(2490), n.matches_scalar(24.9), n.matches_scalar(2490))"
```

Expected: `2490 True True False`. The page value `2490` is not a match as plain text for `24.90`, only as cents.

### Questions the professor may ask

1. **Why can the needle `19` not be used?**
   It is too short: it would match dates, ids, parts of other numbers, and the tool would report a wrong layer. A needle needs 3 or more digits, or a decimal like `19.99`. A text needle needs 3 or more characters.
2. **How do you avoid matching `14999` or `1499.50` when searching for `1499`?**
   With a start guard and an end guard in the regex: the match cannot be glued to another digit, and cannot be followed by a decimal part other than `.0`/`.00`. A false match is worse than a miss, because it sends the user to the wrong layer.
3. **What are "cents" and why do you handle them?**
   Many APIs store `24.90` as the integer `2490`. A normal search for `24.90` would miss it. `Needle` keeps the cents value for decimal needles, and `matches_cents` compares integers exactly. The report adds a warning, because only the user knows if that site really stores cents.
4. **Why is the boolean test done before the number test?**
   In Python `True` is an integer, and `str(True)` is `"True"`. Without the early test, a JSON flag could match a needle like `true`.

---

## 5. `finder/blocks.py` (bot-wall and login detection)

### What this file is for

Some sites protect themselves with a **bot wall**: a page from Cloudflare, a captcha, Akamai, DataDome... that says "prove you are human". These pages answer 200 or 403, they are small, and they contain none of the data. A login page is similar: the content is behind an account.

If the tool searched such a page, it would say "the value is not here, open a browser". That would be wrong, and worse, it would push the user to fight a protection. `blocks.py` recognises these pages so the tool can **stop** and tell the truth: "the site does not want automated access on this path; look for an official API or ask for permission". The file's docstring is clear: the tool never solves, bypasses or hides from these protections. That is outside the project by design.

### Walk through the code

*`finder/blocks.py`, lines 12-25:*

```python
_MARKERS = [
    ("Cloudflare challenge", ["just a moment...", "cf-browser-verification", "challenge-platform",
                              "attention required! | cloudflare", "checking your browser before accessing"]),
    ("captcha", ["g-recaptcha", "h-captcha", "hcaptcha.com", "px-captcha", "captcha-delivery.com",
                 "are you a robot", "verify you are human", "please complete the security check",
                 "unusual traffic from your computer"]),
    ("DataDome / PerimeterX / Imperva", ["datadome", "_pxhd", "incapsula incident", "request unsuccessful. incapsula"]),
    ("Akamai access denied", ["reference #18.", "errors.edgesuite.net"]),
    ("a generic block page", ["access denied", "request blocked", "you have been blocked"]),
]
_SMALL_PAGE = 40_000          # a challenge page is small; a big page that merely mentions "captcha" is not one
_BLOCK_STATUS = {401, 403, 429, 503}
_WEAK = {"captcha", "a generic block page"}
_WEAK_SMALL_PAGE = 8_000     # with a 200 answer, a captcha widget on a big page is a login form, not a wall
```

- Lines 12-21, `_MARKERS`: a list of pairs `(name of the protection, [words that appear in its page])`. For example, a Cloudflare page contains `just a moment...` or `cf-browser-verification`; a captcha page contains `g-recaptcha` or `h-captcha`. The order matters: the first group that matches wins. The words are in lower case because the page text is lowered before the comparison.
- Line 22, `_SMALL_PAGE = 40_000`: a challenge page is small. A big page that merely **mentions** "captcha" (in a footer, say) is not a wall.
- Line 23, `_BLOCK_STATUS`: the status codes that usually come with a wall: 401, 403, 429, 503.
- Line 24, `_WEAK`: two groups made of words that a **normal** page can also contain (a login form with a captcha widget, a page that says "access denied" in some text). They are "weak evidence".
- Line 25, `_WEAK_SMALL_PAGE = 8_000`: with a 200 answer, a weak marker only counts on a page smaller than 8,000 characters. A bigger 200 page with a captcha widget is a login form, not a wall.

*`finder/blocks.py`, lines 28-42:*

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

- Line 28: `detect_block(status, headers, text)` returns the **name** of the protection, or `None`.
- Line 30: turns the headers into a dictionary with lower-case keys and values, so we can compare easily. `headers or {}` handles "no headers".
- Lines 31-32: Cloudflare can announce a challenge directly in a header: `cf-mitigated: challenge`. If it is there, we know for sure.
- Line 33: `lowered` is the first 80,000 characters of the page in lower case (`_SMALL_PAGE * 2`). We do not scan more than that.
- Lines 34-35: if the status is **not** a blocking one **and** the page is big, it is not a wall: return `None` at once. A small page with status 200 is still checked, because some challenges answer 200.
- Lines 36-37: go through the groups; `any(marker in lowered for marker in markers)` is True if at least one marker word is in the page.
- Lines 38-40: if the group is "weak" and the status is 200 and the page is longer than 8,000 characters, `continue` (skip this group). The comment on line 38 says why: "words a normal page can also contain (a login form)".
- Line 41: return the name of the protection.
- Line 42: nothing matched: `None`.
- A plain 403 page without any marker returns `None`. The caller then reports it as an ordinary error ("The page answered 403"). The tool does not guess a wall without evidence.

*`finder/blocks.py`, lines 45-57:*

```python
_LOGIN_PATH = re.compile(r"/(log-?in|sign-?in|signin|sso|auth|authenticate|connexion|account/login|users?/login|session/new)(/|$|\?)",
                         re.I)
_PASSWORD_FIELD = re.compile(r"<input[^>]+type=[\"']?password", re.I)


def login_redirect(requested_url: str, final_url: str) -> bool:
    """Did asking for this page end on a sign-in page? (the content is behind an account)"""
    return requested_url != final_url and bool(_LOGIN_PATH.search(urlsplit(final_url).path + "/"))


def login_form(text: str) -> bool:
    """A small page whose main thing is a password field: a sign-in form, not the content."""
    return len(text) < 60_000 and bool(_PASSWORD_FIELD.search(text))
```

- Line 45-46, `_LOGIN_PATH`: a regex (case-insensitive, `re.I`) for paths such as `/login`, `/signin`, `/sso`, `/auth`, `/connexion`, `/account/login`, `/session/new`. It must be followed by `/`, the end of the text, or `?`.
- Line 47, `_PASSWORD_FIELD`: a regex for an `<input ... type="password"` tag. `[^>]+` means "any characters except `>`", so the `type` is inside the same tag.
- Lines 50-52, `login_redirect(requested_url, final_url)`: did asking for this page end on a sign-in page? Two conditions: the final address is **different** from the one requested (so a user who asks for the login page itself is not flagged), **and** the path of the final address looks like a login path. The `+ "/"` added to the path makes a path that ends in `/login` match the "followed by `/`" part of the regex.
- Lines 55-57, `login_form(text)`: a **small** page (under 60,000 characters) that contains a password field. A big page with a password field is probably a normal page with a login box in the corner.

### How it connects

All three functions are called from `triage.py`, in `_run`:

- Line 291: `blocks.login_redirect(url, fetched.url)`: if the page redirected to a sign-in address, the verdict is `login_wall`.
- Line 303: `blocks.detect_block(response.status_code, headers, text)`, only when the answer is **not** JSON. If a wall is found, the verdict is `blocked`, **except** when the status is 200 and the page contains the needle (line 304: `not (response.status_code == 200 and _has_needle(text, needle))`). If we can see the value, the page is not walling us.
- Line 373: `blocks.login_form(text)` runs after L1 and L2 found nothing: if the page is a sign-in form and the value is not on it, the verdict is `login_wall`.
- `l3_network.py` line 249: when the needle was not found in the text rendered by the browser, `detect_block(200, {}, text)` is run on that text, to say "stop" if the browser met a wall too.
- Returns: a protection name (text) or `None`; True/False for the two login functions.

### How to test it

Tests:

- `tests/test_realworld.py`: `test_cloudflare_style_page_is_recognised_and_the_run_stops` (the browser must not even be opened), `test_a_plain_403_is_still_just_an_error`, `test_a_big_normal_page_that_mentions_captcha_is_not_a_wall`, `test_cloudflare_header_and_small_captcha_pages`, `test_a_page_with_the_value_is_not_called_blocked_even_if_it_has_a_marker`, `test_a_login_form_with_a_captcha_widget_is_not_a_wall`.
- `tests/test_limits.py`: `test_redirect_to_a_sign_in_page_is_a_login_wall`, `test_a_sign_in_form_without_the_value_is_a_login_wall`, `test_http_401_is_a_login_wall`, `test_a_page_with_the_value_and_a_login_box_is_still_answered`.

```bash
python -m pytest tests/test_realworld.py tests/test_limits.py -k "wall or captcha or cloudflare or 403 or login" -v
```

Try it:

```bash
python -c "from finder import blocks; print(blocks.detect_block(403, {}, '<title>Just a moment...</title>'), blocks.detect_block(403, {}, '<h1>Forbidden</h1>'), blocks.login_redirect('https://a.example/p/1', 'https://a.example/login?next=/p/1'))"
```

Expected: `Cloudflare challenge None True`.

### Questions the professor may ask

1. **Why does the tool stop on a bot wall instead of trying harder?**
   Because bypassing a protection is something the site owner explicitly does not want, and it can be unlawful. The honest answer is "stop, look for an official API or ask for permission". Saying "not found, use a browser" would be false and would push the user toward evasion.
2. **How do you avoid false alarms?**
   Four rules: a big page with a normal status is never a wall; "weak" markers (captcha, "access denied") do not count on a big 200 page; a plain 403 with no marker stays an ordinary error; and in `triage.py`, a 200 page that contains the needle is answered normally even if it has a marker.
3. **What is the difference between `blocked` and `login_wall`?**
   `blocked` means a bot-protection page (Cloudflare, captcha...). `login_wall` means the content is behind an account (a redirect to a sign-in page, a 401, or a small page that is only a password form). In both cases the tool stops and never logs in.
4. **Does it detect every protection?**
   No. It is a list of known markers, so it is a heuristic. A wall with unknown wording is reported as an ordinary error (for example "the page answered 403"), which is still a stop.

---

## 6. `finder/hints.py` (free hints)

### What this file is for

`hints.py` gives **free tips**: free means "no extra request". It only reads what the tool already downloaded (the page's HTML, the robots.txt result, the API address). The tips help the user: a feed or a sitemap is often a cleaner and more stable source than scraping the page, and the paging parameters of an API show how to ask for the next results.

### Walk through the code

*`finder/hints.py`, lines 12-16:*

```python
_FEED_TYPES = ("application/rss+xml", "application/atom+xml", "application/feed+json", "application/json",
               "application/json+oembed")
_PAGING_NAMES = {"page", "p", "pg", "pagenumber", "page_number", "offset", "start", "skip", "from", "limit",
                 "per_page", "perpage", "page_size", "pagesize", "size", "count", "rows", "take", "cursor", "after",
                 "before", "next", "token", "next_token", "page_token", "since", "until"}
```

- `_FEED_TYPES`: the `type` values of `<link>` tags that announce a feed or a JSON alternative: RSS, Atom, JSON Feed, plain JSON, oEmbed. (RSS and Atom are two formats of "feeds": lists of the newest items of a site that programs can read.)
- `_PAGING_NAMES`: names of URL parameters that usually control paging: `page`, `offset`, `limit`, `cursor`, `per_page`, `after`, `token`... It is a set, so the lookup is fast.

*`finder/hints.py`, lines 19-36:*

```python
def alternatives(html: str, base_url: str, sitemaps: list[str] | None = None) -> list[str]:
    found: list[str] = []
    try:
        soup = BeautifulSoup(html, "lxml")
    except Exception:                                      # a broken page must never break the verdict
        soup = None
    if soup is not None:
        for link in soup.find_all("link", href=True):
            rel = " ".join(link.get("rel") or []).lower()
            kind = (link.get("type") or "").lower()
            if "alternate" in rel and kind in _FEED_TYPES:
                label = link.get("title") or kind
                entry = f"{kind.split('/')[-1]} alternative: {urljoin(base_url, link['href'])} ({label})"
                if entry not in found:
                    found.append(entry)
    for sitemap in (sitemaps or [])[:3]:
        found.append(f"sitemap listed in robots.txt: {sitemap}")
    return found[:8]
```

- Line 19: `alternatives(html, base_url, sitemaps)` returns a list of short sentences.
- Lines 20-24: parse the HTML with BeautifulSoup (the library that reads HTML) and the `lxml` parser. The `try/except Exception` has a comment: "a broken page must never break the verdict". If parsing fails, `soup` is `None` and we skip the feed search.
- Line 26: `soup.find_all("link", href=True)` finds every `<link>` tag that has an `href`.
- Line 27: `link.get("rel")` is a **list** in BeautifulSoup (an attribute with several values), so it is joined into one lower-case string.
- Line 28: the `type` attribute in lower case.
- Line 29: it is an alternative version of the page (`alternate`) **and** its type is in the list.
- Line 30: the label is the `title` attribute, or the type if there is no title.
- Line 31: builds the sentence. `kind.split('/')[-1]` keeps the part after the slash (`application/rss+xml` becomes `rss+xml`). `urljoin(base_url, link['href'])` makes the address complete (`/feed.xml` becomes `https://a/feed.xml`).
- Lines 32-33: avoid duplicates.
- Lines 34-35: add up to 3 of the sitemaps that robots.txt listed (`legal.check` collected them in `Decision.sitemaps`). A sitemap is a file in which the site lists its pages.
- Line 36: return at most 8 hints.

*`finder/hints.py`, lines 39-43:*

```python
def pagination(url: str) -> list[str]:
    """Paging parameters present in an API address, with their current value."""
    names = [(name, value) for name, value in parse_qsl(urlsplit(url).query, keep_blank_values=True)
             if name.lower() in _PAGING_NAMES]
    return [f"{name}={value}" for name, value in names]
```

- `parse_qsl` turns the query part of the address (`page=3&q=x&limit=20`) into a list of `(name, value)` pairs. `keep_blank_values=True` keeps a parameter even if its value is empty.
- Keep only names that are in `_PAGING_NAMES`, compared in lower case.
- Return them as text `name=value`. For `https://a/api?page=3&q=x&limit=20` the answer is `['page=3', 'limit=20']` (the `q` is not a paging parameter).

### How it connects

- `triage.py` line 342: `hints.alternatives(text, fetched.url, decision.sitemaps)`. The list goes into `Verdict.alternatives`.
- `triage.py` line 87 (function `_api_extras`): `hints.pagination(address)` for an API address. The list goes into `Verdict.params`.
- `report.py` prints both under "Hints (found for free)" (section 8).
- The sitemaps come from `legal.py` (`Decision.sitemaps`, filled by `parse_robots`).

### How to test it

Tests in `tests/test_realworld.py`: `test_hints_helpers` (both functions, no network) and `test_feed_alternative_is_found_without_extra_requests` (against the local demo shop: the verdict must contain an `rss+xml alternative` that points to the shop's `/feed.xml`).

```bash
python -m pytest tests/test_realworld.py -k "hints or feed_alternative" -v
```

Try the paging hint:

```bash
python -c "from finder import hints; print(hints.pagination('https://a/api?page=3&q=x&limit=20'))"
```

Expected: `['page=3', 'limit=20']` (the `q` is not a paging parameter).

Try the feed hint. Save as `try_hints.py` in the project root and run `python try_hints.py`:

```python
# try_hints.py  (run it from the project root: python try_hints.py)
from finder import hints

html = '<link rel="alternate" type="application/rss+xml" href="/feed.xml" title="News">'
print(hints.alternatives(html, "https://a/", ["https://a/sitemap.xml"]))
```

Expected:

```text
['rss+xml alternative: https://a/feed.xml (News)', 'sitemap listed in robots.txt: https://a/sitemap.xml']
```

### Questions the professor may ask

1. **What does "free" mean here?**
   No extra request. The tool reads data it already has: the downloaded HTML, the sitemaps from robots.txt, the API address. This keeps the number of requests low, which is part of being polite.
2. **Why suggest a feed or a sitemap?**
   A feed is meant for programs. It is more stable than scraping page layout, and it is something the site publishes on purpose. For the user it can be the better and more respectful source.
3. **Why is the BeautifulSoup call inside `try/except`?**
   A hint is a bonus. A weird or broken page must never stop the main answer, so any parsing problem just means "no feed hints".
4. **Why list the paging parameters?**
   If a hidden API URL has `page=3&limit=20`, the user learns which values to change to get the next results. The report reminds them to keep the pause between requests.

---

## 7. `finder/snippet.py` (ready-to-paste code)

### What this file is for

The tool does not only say **which** layer holds the value. It also hands over the working recipe: a short, complete Python script (with `requests` and BeautifulSoup) for the layer that was found, and the same call as a `curl` command for API layers. `curl` is a command-line program that sends an HTTP request.

The project needs it because a student or a user wants a result they can run now, not only a diagnosis. The scripts contain **no cookie and no token**: only the honest User-Agent and the headers that the API was proven to need. That keeps the tool away from other people's sessions and secrets.

*Note about the file's docstring:* it says the scripts are tested in `tests/test_snippet.py`. That file does not exist. The real tests are in `tests/test_realworld.py` (listed below). They really **run** the generated scripts.

### Walk through the code

This file writes **code as text**. Most of the strings below are templates. The tool fills the blanks (URL, selector, path) and returns the finished script as a string. Nothing in the templates runs inside `snippet.py`.

*`finder/snippet.py`, lines 10-16:*

```python
_DIG = '''
def dig(data, path):
    """Follow a path like 'props.pageProps.product.variants[1].price' inside parsed JSON."""
    for key in re.findall(r"[^.\\[\\]]+", path):
        data = data[int(key)] if isinstance(data, list) else data[key]
    return data
'''
```

- `_DIG` is a text (a triple-quoted string) that contains a small helper function, `dig`. It is pasted into the generated scripts that need it.
- What `dig` does: it follows a **path** such as `props.pageProps.product.variants[1].price` inside parsed JSON. `re.findall(r"[^.\[\]]+", path)` splits the path into pieces: every run of characters that are not `.`, `[` or `]`. For that path the pieces are `props`, `pageProps`, `product`, `variants`, `1`, `price`. For each piece: if the current data is a list, the piece is an index (`int(key)`), otherwise it is a dictionary key.
- Inside this normal string the backslashes are doubled (`\\[`). In the generated script they become single (`\[`). That is why the code here looks different from the code in the generated file.

*`finder/snippet.py`, lines 19-22:*

```python
def _header_block(extra: dict | None) -> str:
    headers = {"User-Agent": config.USER_AGENT, **(extra or {})}
    inner = ",\n".join(f"    {name!r}: {value!r}" for name, value in headers.items())
    return f"HEADERS = {{\n{inner},\n}}"
```

- Builds the `HEADERS = {...}` block of a generated script.
- Line 20: a dictionary with our User-Agent, plus any extra headers (`**(extra or {})` unpacks them into the dictionary; `or {}` handles `None`).
- Line 21: one line per header. `{name!r}` and `{value!r}` write each as a Python **repr**: quoted, with special characters escaped. So the generated code is always valid Python, even if a value contains a quote.
- Line 22: wraps the lines in `HEADERS = { ... }`.

*`finder/snippet.py`, lines 25-32:*

```python
def _l1(url, selector, matches, attribute) -> str:
    read = f'element.get({attribute!r})' if attribute else "element.get_text(strip=True)"
    many = (f"# the selector matches {matches} elements: this loops over all of them\n"
            f"for element in soup.select({selector!r}):\n    print({read})") if matches > 1 else (
        f"element = soup.select_one({selector!r})\nprint({read})")
    return (f"import requests\nfrom bs4 import BeautifulSoup\n\nURL = {url!r}\n{_header_block(None)}\n\n"
            f"html = requests.get(URL, headers=HEADERS, timeout={config.TIMEOUT}).content\n"
            f'soup = BeautifulSoup(html, "lxml")\n{many}\n')
```

- `_l1` writes the script for **layer 1** (the value is in the raw HTML).
- Line 26: how to read the value: if the value was in an attribute (for example `data-price`) the script calls `element.get('data-price')`, otherwise `element.get_text(strip=True)` (the visible text).
- Lines 27-29: if the selector matches **more than one** element (a list of products), the script loops over all of them with `soup.select(...)`; if it matches one, it uses `soup.select_one(...)`. A **CSS selector** is the short address of an element in the HTML, like `span.price`.
- Lines 30-32: assembles the script: imports, `URL`, `HEADERS`, the download, the parsing and the print. The timeout is written into the script from `config.TIMEOUT`.
- It downloads `.content` (raw bytes) and gives them to BeautifulSoup, which then works out the page encoding itself.

*`finder/snippet.py`, lines 35-53:*

```python
def _l2(url, source, path) -> str | None:
    head = (f"import json\nimport re\n\nimport requests\nfrom bs4 import BeautifulSoup\n{_DIG}\nURL = {url!r}\n"
            f"{_header_block(None)}\n\nhtml = requests.get(URL, headers=HEADERS, timeout={config.TIMEOUT}).content\n"
            f'soup = BeautifulSoup(html, "lxml")\n')
    if source.startswith("window."):
        name = source[len("window."):]
        return head + (f"text = soup.decode()\nstart = text.index({name!r}) + len({name!r})\n"
                       f'start = text.index("=", start) + 1\n'
                       f"data, _ = json.JSONDecoder().raw_decode(text[start:].lstrip())\n"
                       f"print(dig(data, {path!r}))\n")
    if source.startswith("script#"):
        return head + (f"script = soup.find('script', id={source[len('script#'):]!r})\n"
                       f"print(dig(json.loads(script.string), {path!r}))\n")
    if source.startswith("script[") and source.endswith("]"):
        kind = source[len("script["):-1]
        return head + (f"for script in soup.find_all('script', type={kind!r}):    # a page can hold several blocks\n"
                       f"    try:\n        print(dig(json.loads(script.string), {path!r}))\n        break\n"
                       f"    except (KeyError, IndexError, TypeError, ValueError):\n        continue\n")
    return None
```

- `_l2` writes the script for **layer 2** (the value is in JSON embedded in the page). The `source` says where that JSON lives. There are three kinds:
  - Line 39-44, `window.NAME`: the page has a JavaScript line like `window.__STATE__ = {...};`. The script finds `NAME`, finds the `=` after it, then uses `json.JSONDecoder().raw_decode(...)`, which reads **one** JSON value and ignores what comes after it (such as `; window.z = 1;`).
  - Lines 45-47, `script#ID`: a `<script id="...">` tag holding JSON (like `__NEXT_DATA__`). The script finds it by id and uses `json.loads(script.string)`.
  - Lines 48-52, `script[type]`: scripts of a given type (for example `application/ld+json`). A page can hold several, so the script loops and tries each one; if `dig` fails (`KeyError`, `IndexError`, `TypeError`, `ValueError`) it moves to the next.
- Every branch ends with `dig(data, path)` and a `print`.
- Line 53: an unknown source gives `None` (no script).

*`finder/snippet.py`, lines 56-66:*

```python
def _api(url, headers, method, post_data, path) -> str:
    call = (f"requests.get(URL, headers=HEADERS, timeout={config.TIMEOUT})" if method == "GET" else
            f"requests.post(URL, headers=HEADERS, data={post_data or ''!r}, timeout={config.TIMEOUT})")
    if not path:                                       # not JSON (an HTML fragment, plain text): read the text
        return (f"import requests\nfrom bs4 import BeautifulSoup\n\nURL = {url!r}\n{_header_block(headers)}\n\n"
                f"response = {call}\nresponse.raise_for_status()\n"
                f"# this API answers with text / an HTML fragment, not JSON: parse it like a page\n"
                f'soup = BeautifulSoup(response.text, "lxml")\nprint(soup.get_text(" ", strip=True))\n')
    tail = f"print(dig(response.json(), {path!r}))\n"
    return (f"import re\n\nimport requests\n{_DIG}\nURL = {url!r}\n{_header_block(headers)}\n\n"
            f"response = {call}\nresponse.raise_for_status()\n{tail}")
```

- `_api` writes the script for an API address (layers `api_direct`, `L3`, `L3_post`).
- Lines 57-58: `call` is the text of the request: `requests.get(...)` for GET, `requests.post(..., data=...)` for POST. For POST the body is written with `!r` so it stays valid code.
- Lines 59-63: if there is no JSON path, the API answers with text or an HTML fragment. The script then parses it like a page and prints its text.
- Lines 64-66: otherwise: `response.raise_for_status()` (stop with an error on a 4xx/5xx answer), then `print(dig(response.json(), path))`.
- Reminder: a POST script is only **written**. The tool never sends POST requests (they can change something on the server). The verdict says so.

*`finder/snippet.py`, lines 69-80:*

```python
def python_code(layer: str, url: str, *, selector: str = "", matches: int = 0, attribute: str = "",
                source: str = "", path: str = "", endpoint: str | None = None, headers: dict | None = None,
                method: str = "GET", post_data: str | None = None) -> str | None:
    if layer == "L1" and selector:
        return _l1(url, selector, matches, attribute)
    if layer == "L2" and source and path:
        return _l2(url, source, path)
    if layer == "api_direct":
        return _api(url, {}, "GET", None, path)
    if layer in ("L3", "L3_post") and endpoint:
        return _api(endpoint, headers or {}, method, post_data, path)
    return None
```

- `python_code` is the public function. The `*` in the signature means everything after it must be given by name (`selector=...`). It is a dispatcher: it looks at the layer and calls the right helper.
- Line 72-73: `L1` needs a selector.
- Lines 74-75: `L2` needs a source and a path.
- Lines 76-77: `api_direct` (the URL itself is a JSON API): no extra headers, GET.
- Lines 78-79: `L3` and `L3_post` need the hidden endpoint; they use the proven headers and the method.
- Line 80: anything else: `None`. A missing script is better than a wrong one.

*`finder/snippet.py`, lines 83-96:*

```python
def _quote(text: str) -> str:
    return "'" + str(text).replace("'", "'\\''") + "'"


def curl_command(url: str, headers: dict | None = None, method: str = "GET", post_data: str | None = None) -> str:
    parts = ["curl -s"]
    if method != "GET":
        parts.append(f"-X {method}")
    for name, value in {"User-Agent": config.USER_AGENT, **(headers or {})}.items():
        parts.append(f"-H {_quote(f'{name}: {value}')}")
    if method != "GET" and post_data:
        parts.append(f"--data-raw {_quote(post_data)}")
    parts.append(_quote(url))
    return " ".join(parts)
```

- `_quote` wraps a text in **single quotes** for a bash command. Inside single quotes nothing is special in bash, except that you cannot put a single quote there. The trick: close the quote, write an escaped quote, reopen: `'` becomes `'\''`. So `it's` is written `'it'\''s'`.
- `curl_command` builds the command piece by piece: `curl -s` (`-s` is silent mode); `-X POST` if the method is not GET; one `-H 'Name: value'` per header, starting with our User-Agent; `--data-raw '...'` with the body for a POST; and finally the quoted URL. `" ".join(parts)` makes one line.
- Line 92 has an f-string inside an f-string, with different quote types, which is allowed.

### How it connects

- `triage.py` function `_api_extras` (lines 88-91): `snippet.python_code(...)` and `snippet.curl_command(...)` for API verdicts. The text goes into `Verdict.python_code` and `Verdict.curl`.
- `triage.py` line 350 (layer 1) and line 369 (layer 2): `snippet.python_code("L1", ...)` and `snippet.python_code("L2", ...)`.
- `report.py` prints `verdict.python_code` and `verdict.curl` in code blocks (section 8).
- It reads `config.USER_AGENT` and `config.TIMEOUT` so the scripts use the same honest identity.
- Returns: a `str` (or `None` for `python_code` when it cannot write a script).

### How to test it

Tests in `tests/test_realworld.py`. Most of them use the helper `run_code`, which really **executes** the generated script and checks what it prints:

- `test_l1_script_runs_and_prints_the_value`, `test_l1_selector_on_a_list_says_how_many_elements_it_selects` (the script prints both items of a list)
- `test_l2_script_runs_and_prints_the_value`, `test_window_variable_script_runs`
- `test_api_direct_script_and_paging_hints`
- `test_l3_script_uses_only_the_proven_headers_and_runs` (checks that `Cookie` and `Authorization` values are **not** in the script)
- `test_a_post_api_is_reported_with_its_script_but_never_sent` (the script uses `requests.post`, the demo shop never saw the call)
- `test_attribute_value_gets_an_attribute_script`, `test_curl_quotes_awkward_values`

```bash
python -m pytest tests/test_realworld.py -k "script or curl or attribute_value" -v
```

Try it:

```bash
python -c "from finder import snippet; print(snippet.python_code('L1', 'https://x.test/p', selector='span.price', matches=1))"
```

Expected: a complete script that imports `requests` and BeautifulSoup, has a `HEADERS` block with the User-Agent, downloads the page with `timeout=20`, and prints `soup.select_one('span.price')`'s text.

```bash
python -c "from finder import snippet; print(snippet.curl_command('https://x.test/api?page=1', {'Accept': 'application/json'}))"
```

Expected: one line starting with `curl -s -H 'User-Agent: Mozilla/5.0 (compatible; ApiFinder/0.4.0; ...)' -H 'Accept: application/json' 'https://x.test/api?page=1'`.

### Questions the professor may ask

1. **Why do the generated scripts never contain cookies or tokens?**
   A cookie or token belongs to a person's session or account. Copying it would mean using someone's identity, and it would leak a secret into a file that gets shared. The tool keeps only the User-Agent and the headers the API was proven to need. A test checks that a `Cookie` and an `Authorization` header are dropped.
2. **How do you know the generated code works?**
   The tests run it. They execute the generated script against the local demo shop (or against a page held in memory) and compare what it prints with the expected value. They also compile the POST script. A script that is only read can hide a typo; a script that is run cannot.
3. **What does the `dig` helper do?**
   It follows a path like `items[4].name` through parsed JSON: a piece is a list index if the current data is a list, otherwise a key. The tool finds the path in layer 2/3, and the script replays it.
4. **Why `!r` in the f-strings, and why the `'\''` in `_quote`?**
   Both are about **safe quoting**. `!r` writes a value as a valid Python literal. `'\''` writes a single quote inside a bash single-quoted word. Without them, a URL or header containing a quote would break the generated code, or worse, inject extra commands.

---

## 8. `finder/report.py` (the printer)

### What this file is for

`report.py` turns a `Verdict` (the result of a run, a dataclass defined in `triage.py`) into text: **Markdown** for a human, or **JSON** for another program. It makes no decision. It only formats.

The project needs it so that the logic (finding the layer) and the presentation (how it looks) are separate. The same Verdict can be shown on a terminal, saved to a file, or read by a script.

### Walk through the code

*`finder/report.py`, lines 7-22:*

```python
TITLES = {
    "L1": "Layer 1: raw HTML",
    "L2": "Layer 2: embedded data",
    "L3": "Layer 3: hidden API",
    "L3_post": "Layer 3: hidden API (POST, not replayed)",
    "official_feed": "Page closed to robots, but the publisher's own feed has it",
    "blocked": "Blocked by a bot-protection page: stop",
    "login_wall": "Behind a login: the tool never logs in",
    "L4": "Layer 4: a browser is needed",
    "L3_L4": "Layers 3-4: hidden API or browser (not checked)",
    "api_forbidden": "Hidden API found, but its robots.txt forbids it",
    "api_direct": "The URL is itself a JSON API",
    "not_found": "Not found",
    "refused": "Refused",
    "error": "Error",
}
```

- `TITLES` is a dictionary from the short code of a layer (`L1`, `blocked`, `refused`...) to a human title ("Layer 1: raw HTML", "Blocked by a bot-protection page: stop"). It covers all 14 possible verdicts, including the stop cases: `refused`, `blocked`, `login_wall`, `api_forbidden`.

*`finder/report.py`, lines 25-26:*

```python
def to_json(verdict: Verdict) -> str:
    return json.dumps(asdict(verdict), indent=2, ensure_ascii=False)
```

- `asdict(verdict)` (from `dataclasses`) turns the dataclass into a plain dictionary, including its lists. `json.dumps` turns that into JSON text.
- `indent=2` makes it readable. `ensure_ascii=False` keeps characters like `£`, `€` and accents as they are instead of `£` escapes. This matters because the tool deals with prices.

*`finder/report.py`, lines 29-40:*

```python
def to_markdown(verdict: Verdict) -> str:
    lines = [
        f"# Triage: {TITLES.get(verdict.layer, verdict.layer)}",
        "",
        f"- **URL:** {verdict.url}",
        f"- **Needle:** `{verdict.needle}`",
        f"- **Verdict:** {verdict.recommendation}",
        f"- **Requests used:** {verdict.requests_used}",
    ]
    if verdict.endpoint and verdict.layer in ("L3", "L3_post"):
        lines.append(f"- **Hidden API:** `{verdict.method} {verdict.endpoint}`")
        lines.append("- **Headers needed:** " + (", ".join(f"`{h}`" for h in verdict.headers) or "none"))
```

- Line 29: `to_markdown(verdict)` builds a list of lines called `lines`, then joins them at the end.
- Line 31: the title. `TITLES.get(verdict.layer, verdict.layer)` looks up the title and falls back to the raw code if the layer is not in the dictionary.
- Lines 33-36: the always-present facts: URL, needle (in backticks, to show it as code), verdict (the recommendation sentence) and the number of requests used.
- Lines 38-40: only for a hidden API (`L3` or `L3_post`) with an endpoint: the method and address, and the headers it needs (or "none"). `", ".join(...)` joins the header names; `or "none"` is the fallback when the list is empty.

*`finder/report.py`, lines 41-51:*

```python
    if verdict.speedup:
        lines.append(f"- **Speed:** browser {verdict.browser_seconds:.2f} s, direct call {verdict.replay_seconds:.2f} s "
                     f"(about {verdict.speedup:.0f}x faster)")
    if verdict.evidence:
        lines += ["", "## Evidence", *[f"- {item}" for item in verdict.evidence]]
    if verdict.doors:
        lines += ["", "## Official doors (what the site publishes for programs)"]
        for door in verdict.doors:
            lines.append(f"- **{door['kind']}** [{door['status']}] {door['url']}: {door['label']}"
                         + (f" ({door['note']})" if door["note"] else ""))
            lines += [f"  - what it offers: {title}" for title in door["sample"][:3]]
```

- Lines 41-43: if there is a speed-up (browser time versus direct call time), print both times with 2 decimals (`:.2f`) and the factor with none (`:.0f`).
- Lines 44-45: the **Evidence** section. `*[f"- {item}" for item in verdict.evidence]` builds one bullet per piece of evidence, and the star `*` spreads them into the list.
- Lines 46-51: the **Official doors** section: feeds or APIs that the site publishes for programs (found after a stop). Each door shows its kind, status, address and label, plus up to 3 samples of what it offers.

*`finder/report.py`, lines 52-65:*

```python
    if verdict.terms_verdict:
        label = {"prohibits": "the terms appear to FORBID automated collection", "mentions": "the terms mention "
                 "automated access", "silent": "nothing about automated access found", "unread": "not read",
                 "no_link": "no terms link found"}.get(verdict.terms_verdict, verdict.terms_verdict)
        lines += ["", f"## Terms of use: {label}"]
        if verdict.terms_url:
            lines.append(f"- Page read: {verdict.terms_url}")
        lines += [f'- "{sentence}"' for sentence in verdict.terms]
        lines.append("- This is not legal advice: a person must read the terms.")
    if verdict.python_code:
        lines += ["", "## Ready-to-run Python (requests" + (" + BeautifulSoup" if "BeautifulSoup" in verdict.python_code
                                                            else "") + ")", "", "```python", verdict.python_code.rstrip(), "```"]
    if verdict.curl:
        lines += ["", "## The same call with curl (bash)", "", "```bash", verdict.curl, "```"]
```

- Lines 52-60: the **Terms of use** section, only if the terms were read. The dictionary turns a code (`prohibits`, `mentions`, `silent`, `unread`, `no_link`) into a sentence; `.get(code, code)` falls back to the code. The page that was read, and the quoted sentences, are added. The last line is always: "This is not legal advice: a person must read the terms."
- Lines 61-63: the **Ready-to-run Python** section: the script in a fenced block. The heading adds "+ BeautifulSoup" only if the script uses it. `rstrip()` removes the extra blank line at the end.
- Lines 64-65: the **curl** section, if there is one.

*`finder/report.py`, lines 66-75:*

```python
    hints = []
    if verdict.params:
        hints.append("Paging parameters in the API address: " + ", ".join(f"`{p}`" for p in verdict.params)
                     + " (change them to get the next results, keeping the pause between requests).")
    hints += verdict.alternatives
    if hints:
        lines += ["", "## Hints (found for free)", *[f"- {item}" for item in hints]]
    if verdict.warnings:
        lines += ["", "## Warnings", *[f"- {item}" for item in verdict.warnings]]
    return "\n".join(lines) + "\n"
```

- Lines 66-72: the **Hints** section. It joins the paging parameters (from `hints.pagination`, with a reminder to keep the pause between requests) and the alternatives (from `hints.alternatives`).
- Lines 73-74: the **Warnings** section (terms not reviewed, redirected, cents...).
- Line 75: `"\n".join(lines) + "\n"` makes one text with a final newline.
- Every section is added **only when it has content**, so a short verdict gives a short report.

### How it connects

- `cli.py` line 84: `print(report.to_json(verdict) if args.json else report.to_markdown(verdict))`. The option `--json` chooses the format.
- `demo/run_demo.py` line 36 prints `report.to_markdown(hidden)`.
- `report.py` imports `Verdict` from `triage.py`. It only reads fields (`verdict.layer`, `verdict.python_code`, `verdict.warnings`...). It prints what the other foundation files produced earlier: the script and the curl command (`snippet.py`), and the paging parameters and alternatives (`hints.py`).
- *Do not confuse:* `batch.py` has its own `to_markdown(verdicts)` for many rows of a CSV file. It is a different function.
- Returns a `str`.

### How to test it

Tests:

- `tests/test_triage.py`: `test_reports` (the Markdown contains "Layer 2" and the JSON can be parsed back with `layer == "L2"`).
- `tests/test_limits.py`: `test_report_shows_the_terms_section` (the "Terms of use" section and the "not legal advice" line appear).
- `tests/test_realworld.py`: `test_cli_single_page_prints_code_and_exit_code` (the whole path up to the printed report).

```bash
python -m pytest tests/test_triage.py -k reports -v
```

Try it:

```bash
python -c "from finder.triage import Verdict; from finder import report; v = Verdict('https://x/', '1499', 'L1', 'The value is in the raw HTML.', evidence=['span.price'], requests_used=3); print(report.to_markdown(v))"
```

Expected:

```text
# Triage: Layer 1: raw HTML

- **URL:** https://x/
- **Needle:** `1499`
- **Verdict:** The value is in the raw HTML.
- **Requests used:** 3

## Evidence
- span.price
```

Replace `report.to_markdown(v)` by `report.to_json(v)` to see the same result as JSON.

### Questions the professor may ask

1. **Why is the report in its own file?**
   Separation of concerns. `triage.py` decides; `report.py` only displays. You can change the look or add a new format without touching the logic, and the same `Verdict` feeds the terminal, a JSON file, the batch mode and the interface.
2. **Why `ensure_ascii=False`?**
   So currency signs and accents stay readable in the JSON. The values the tool handles (`£51.77`, `₹ 1,499`) would otherwise appear as escape codes.
3. **Why does a report say "This is not legal advice"?**
   Because the tool only **quotes** sentences from the terms of use. Deciding what is allowed belongs to a human, and the tool says so in every report that includes the terms.

---

## 9. Summary: what to remember about the foundations

| File | The one sentence to say | The most important design decision |
|---|---|---|
| `config.py` | One place for the settings, with a guard | A minimum delay of 1 s that nobody can lower; an honest User-Agent |
| `legal.py` | "May we fetch this?" from robots.txt | If robots.txt cannot be read, refuse (except a 404); own parser with `*` and `$` |
| `fetch.py` | Download politely and safely | Redirects followed by hand, each one through the legal gate; UTF-8 first |
| `needle.py` | The value we look for, matched in every written format | Accept real formats, reject look-alikes; refuse needles that are too short |
| `blocks.py` | Recognise walls and logins | Stop and tell the truth; never bypass |
| `hints.py` | Free tips from data we already have | No extra request |
| `snippet.py` | A script you can run | No cookie, no token; tested by running it |
| `report.py` | The verdict as Markdown or JSON | Only formats, never decides |
