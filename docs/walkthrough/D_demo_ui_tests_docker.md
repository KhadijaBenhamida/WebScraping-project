> **Note (0.4.4):** the guided tour and the scoreboard shown in the video and described below were removed from the interface. The same cases are example buttons in the Lab. The code explained here did not change.

# Chapter D: the demo shop, the web interface, the tests, Docker and CI

Project: **Hidden API Finder** (version 0.4.0). This chapter covers everything that sits *around* the engine in `finder/`:
the stage (a fake shop), the control panel (the web page), the safety net (tests) and the packaging (Docker and GitHub Actions).

All line numbers below refer to the files as they are in the repository today.
In the code blocks, the text is copied from the real files. A line that contains `...` means "some text left out here to keep the block short" (the `...` is not in the real file).

---

## 0. Before you start

### 0.1 The big picture in one drawing

```
 your browser tab                  demo/ui.py  (port 8900)                finder/triage.py
 (page: demo/page.html)  --POST--> checks Host, Origin, JSON  --> run_triage() --> L0 L1 L2 L3 L4 (+ official door)
        ^                                                                              |
        |   JSON answer: the verdict + the "ladder"                                     | HTTP GET (and, if asked, one browser)
        +-------------------------------------------------------------------------------+
                                                                                        v
                                                      demo/shop.py (port 8800)   or   a real website
```

Plain words:

* `demo/shop.py` is a small fake web shop on your own computer. The tool is tested against it.
* `demo/ui.py` is a small web server that serves a page and one action, `/run`.
* `demo/page.html` is that page: buttons, a guided tour, and the picture of the "ladder".
* `tests/`, `benchmark/` prove that the tool works.
* `Dockerfile`, `docker-compose.yml` and `.github/workflows/tests.yml` package the tool and run the proofs automatically.

### 0.2 Words you must know (one line each)

| Word | Meaning |
|---|---|
| HTTP | The language a browser and a website use to talk. The browser sends a *request*, the site sends a *response*. |
| HTTP server | A program that waits for requests and answers them. Python has one built in: `http.server`. |
| GET | A request that only *asks to read* something. It must not change anything. |
| POST | A request that *sends data* to the server. It can change things (buy, log in, delete). This tool never sends POST to a site. |
| Header | An extra line in a request or response, for example `Host`, `Origin`, `Content-Type`. |
| Status code | The number of the answer: 200 = OK, 302 = redirect, 403 = forbidden, 404 = not found, 415 = wrong content type, 500 = server error, 503 = busy. |
| JSON | A text format for data, like `{"price": 1499}`. Easy for programs to read. |
| HTML | The text a page is written in. The browser turns it into what you see. |
| DOM | The page *as the browser holds it in memory*, a tree of elements. JavaScript can change it after the page loaded. This is why the raw HTML can differ from what you see. |
| Port | A number that picks one program on a computer. `127.0.0.1:8900` = "program number 8900 on this very computer". |
| 127.0.0.1 (localhost) | The address that means "this computer". Nothing outside can reach a server that listens only there. |
| Thread / lock | A thread is one line of work running at the same time as others. A lock lets only one thread enter a part of the code at a time. |
| needle | The value you look for on the page (for example `1499`). |
| pytest | The Python tool that finds and runs the tests. |
| Fixture | pytest code that prepares something for tests (for example "start a server"), then cleans up. |
| monkeypatch | A pytest tool that *temporarily replaces* a function during one test. |
| Headless browser | A real browser (Chrome) running without a visible window. |
| Selenium | A Python library that remote-controls a browser. |
| CI | Continuous Integration: a robot that runs the tests on a clean machine after every push. Here it is GitHub Actions. |
| Container | A sealed mini-environment that runs one program with only the things it needs. |
| Image | The frozen "template" a container is started from. The `Dockerfile` is the recipe that builds it. |
| Matrix (CI) | Run the same job several times with different settings (for example Linux and Windows). |

---

## 1. `demo/shop.py`: the local demo shop

### 1.1 What this is for

This file is a tiny web shop that runs on your own computer, on `127.0.0.1`. It sells one product, the *Oversized Polo*, price 1499.
The same price is shown in five different ways, one for each layer of the tool (L1, L2, L3, L4 and "refused").

Why a local shop is needed:

1. **Safety and law.** Nobody is harmed and no real website is touched. You can even test dangerous things (a Buy button, a bot wall, a login page).
2. **Always the same answer.** Real sites change their prices, their layout and their rules. The shop never changes, so the tests are repeatable.
3. **We can check what the tool did.** The shop writes down every path requested (`seen`) and every POST received (`posts`). Tests then prove "the tool never sent a POST" and "the forbidden page was never fetched".
4. **Free, fast and offline.** The tests and the CI run in seconds and need no internet.

### 1.2 Walk through the code

**The module docstring (lines 3-13) is the map of the shop:**

```python
One product (Oversized Polo, price 1499) shown in five ways, one per layer:

  /p/static       price written in the HTML                                   -> L1
  /p/embedded     price only inside JSON-LD, the visible page has no price    -> L2
  /p/hidden       JavaScript calls /api/product/42 and draws the price        -> L3
  /p/browseronly  JavaScript computes the price, no API at all                -> L4
  /private/page   disallowed by robots.txt                                    -> refused
  /rss.xml        the shop's own RSS feed (the 'official door' when a page is closed)

/api/product/42 answers 403 unless the request has the header  X-Requested-With: fetch  (the page sends it).
That gives the tool something to find: the MINIMAL headers the API needs.
```

L1 = the value is in the raw HTML. L2 = it is in JSON embedded in the page. L3 = a hidden API gives it. L4 = only a real browser can compute it.

**Imports and the product (lines 15-20):**

```python
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PRODUCT = {"id": 42, "title": "Oversized Polo", "price": 1499, "currency": "INR", "stock": {"S": 3, "M": 0}}
```

* `json` turns Python data into JSON text. `os` is used once, to detect Windows. `threading` runs the server in the background.
* `BaseHTTPRequestHandler` is the Python class that *handles one request*. `ThreadingHTTPServer` is the server that gives every request its own thread.
* `PRODUCT` is the data the hidden API will return. `stock` has size S = 3 and size M = 0.

**The pages are plain Python strings (lines 22-35):**

```python
STATIC = "<html><body><h1>Oversized Polo</h1><span class='price'>₹ 1,499</span></body></html>"
EMBEDDED = ("<html><body><h1>Oversized Polo</h1><p>Price on request.</p>"
            '<script type="application/ld+json">' + json.dumps(
                {"@type": "Product", "name": "Oversized Polo", "offers": {"price": "1499", "priceCurrency": "INR"}})
            + "</script></body></html>")
HIDDEN = """<html><body><h1 id="t">Loading...</h1><span id="p"></span>
<script>
setTimeout(() => fetch('/api/product/42', {headers: {'X-Requested-With': 'fetch'}})
  .then(r => r.json()).then(d => { document.getElementById('t').textContent = d.title;
                                   document.getElementById('p').textContent = '₹ ' + d.price; }), 400);
</script></body></html>"""
BROWSER_ONLY = """<html><body><h1>Oversized Polo</h1><span id="p"></span>
<script>setTimeout(() => { document.getElementById('p').textContent = '₹ ' + ['14', '99'].join(''); }, 300);</script>
</body></html>"""
```

* `STATIC`: the price is written in the HTML inside `<span class='price'>`. A plain download (`requests`) sees it. This is **L1**.
* `EMBEDDED`: the visible text says "Price on request." The real price hides in a `<script type="application/ld+json">` block (JSON-LD is a standard way to describe a product for search engines). `json.dumps` builds that JSON. This is **L2**.
* `HIDDEN`: the HTML says "Loading...". After 400 ms, JavaScript calls `fetch('/api/product/42', ...)` with the header `X-Requested-With: fetch`, reads the JSON, and writes the title and the price into the page. `setTimeout(..., 400)` simulates the delay of a real site. The raw HTML has *no price*. A browser sees the call in its network log. This is **L3**.
* `BROWSER_ONLY`: JavaScript builds the price from pieces: `['14', '99'].join('')` is `"1499"`. There is no API call, so only a real browser that runs the script sees the price. This is **L4**.

**The "behind a click" page, the bot wall and the terms pages (lines 39-54):**

```python
BLOCKED = ("<html><head><title>Just a moment...</title></head><body><div id='cf-browser-verification'>"
           "Checking your browser before accessing the site.</div></body></html>")
CLICK = """<html><body><h1>Oversized Polo</h1><p>Price hidden until you open the price tab.</p>
<button id="show" onclick="fetch('/api/product/42', {headers: {'X-Requested-With': 'fetch'}}).then(r => r.json()).then(d => { document.getElementById('p').textContent = '\u20b9 ' + d.price; })">Show price</button>
<button id="buy" onclick="fetch('/api/buy', {method: 'POST'})">Buy now</button>
<a id="nav" href="/private/page">Details page</a><span id="p"></span></body></html>"""
WITH_TERMS = ("<html><body><h1>Oversized Polo</h1><span class='price'>1499</span>"
              "<footer><a href='/privacy'>Privacy</a> <a href='/terms'>Terms of use</a></footer></body></html>")
TERMS = ("<html><body><h1>Terms of use</h1><p>Welcome to the shop. Prices may change at any time.</p>"
         "<p>You may not use any robot, spider, scraper or other automated means to access the Service "
         "without our prior written permission.</p><p>Our public API is described on the developer page.</p></body></html>")
```

* `BLOCKED` imitates a Cloudflare "Just a moment..." challenge page. The title and the id `cf-browser-verification` are the markers the tool's `finder/blocks.py` looks for.
* `CLICK` has three things to click. `#show` is harmless (it loads the price). `#buy` sends a **POST** to `/api/buy` (it "buys"). `#nav` is a link to `/private/page` (a page robots.txt forbids). The tool must click `#show` and must refuse `#buy` and `#nav`.
* `WITH_TERMS` is a page whose footer links to a Terms page. `TERMS` contains the sentence "You may not use any robot, spider, scraper..." which the terms reader must find and quote. (`\u20b9` is the code for the rupee sign.)

**The RSS feed (lines 67-71):**

```python
FEED = ("<?xml version='1.0' encoding='UTF-8'?><rss version='2.0'><channel><title>Demo shop news</title>"
        "<item><title>Oversized Polo is back</title><link>http://127.0.0.1/p/static</link>"
        "<description>The Oversized Polo is on sale at INR 1,499 this week.</description></item>"
        "<item><title>New hoodies</title><link>http://127.0.0.1/p/many</link><description>Three colours.</description>"
        "</item></channel></rss>")
```

RSS is a standard XML format a site publishes so programs can read its news. Here the feed contains "INR 1,499". It is the "official door" the tool finds when the page itself is closed.

**The routing tables (lines 73-81):**

```python
PAGES = {"/p/split": SPLIT, "/p/login": LOGIN, "/p/withterms": WITH_TERMS, "/terms": TERMS, "/cgu": TERMS_FR,
         ...
         "/p/click": CLICK, "/p/many": MANY, "/p/static": STATIC, "/p/embedded": EMBEDDED, "/p/hidden": HIDDEN, "/p/browseronly": BROWSER_ONLY,
         "/private/page": STATIC}
ROBOTS = "User-agent: *\nDisallow: /private\n"

REDIRECTS = {"/go-login": "/login", "/go-ok": "/p/static", "/go-private": "/private/page", "/loop": "/loop"}    # real HTTP redirects, for tests
```

(The `...` replaces some lines of the real dictionary.)

* `PAGES` is a dictionary: **path -> HTML**. To add a page you add one line.
* `"/private/page": STATIC`: the page is the same as `/p/static`. What makes it special is `ROBOTS`.
* `ROBOTS` is the shop's `robots.txt`: `User-agent: *` (for every robot) and `Disallow: /private` (do not go under `/private`). A prefix rule: `/private/page` and `/private/terms` are both covered.
* `REDIRECTS` are real HTTP redirects (status 302). `/loop` redirects to itself forever, to test that the tool does not follow it for ever.

**The request handler (lines 84-102):**

```python
class Handler(BaseHTTPRequestHandler):
    seen: list = []                                      # every path requested (tests check what was NOT fetched)
    posts: list = []                                     # every POST received: tests check the tool never sends one
    flaky_calls = 0                                      # /p/flaky answers 503 once, then works

    def log_message(self, *args):                       # keep the demo output clean
        pass

    def _send(self, status, body, content_type):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        Handler.posts.append(self.path)
        self._send(200, json.dumps({"ok": True}), "application/json")
```

* Python calls `do_GET` for a GET and `do_POST` for a POST. The names are fixed by the library.
* `seen` and `posts` are **class attributes** (shared lists). Tests read `shop.Handler.seen` and `shop.Handler.posts`.
* `log_message` is overridden with `pass` so the server does not print one line per request.
* `_send` builds an answer: status line, two headers, an empty line (`end_headers`), then the body as bytes (`wfile.write`). `Content-Length` tells the client how many bytes follow.
* `do_POST` records the path and answers `{"ok": true}`. It does *nothing else*: a POST is only *recorded*. If the tool ever clicked Buy, `posts` would contain `/api/buy` and the test would fail.

**`do_GET`, the router (lines 104-150), shown in three pieces:**

```python
    def do_GET(self):
        path = self.path.split("?")[0]
        Handler.seen.append(path)
        if path in REDIRECTS:
            self.send_response(302)
            self.send_header("Location", REDIRECTS[path])
            self.send_header("Content-Length", "0")
            self.end_headers()
        elif path == "/robots.txt":
            self._send(200, ROBOTS, "text/plain")
```

`self.path` is what the client asked for, including `?query`. `split("?")[0]` keeps only the path. The path is recorded in `seen` *before* anything else, so every request counts, even a 404.

```python
        elif path == "/rss.xml":
            self._send(200, FEED, "application/rss+xml")
        elif path == "/p/blocked":
            self._send(403, BLOCKED, "text/html; charset=utf-8")
        elif path == "/p/flaky":
            Handler.flaky_calls += 1
            if Handler.flaky_calls == 1:
                self._send(503, "busy", "text/plain")
            else:
                self._send(200, STATIC, "text/html; charset=utf-8")
```

* `/rss.xml` returns the feed with the RSS content type.
* `/p/blocked` answers **403** *and* the wall page. A real wall also uses 403 or 503.
* `/p/flaky` answers 503 ("busy") the first time and 200 after that. It tests the tool's retry.

```python
        elif path in PAGES:
            self._send(200, PAGES[path], "text/html; charset=utf-8")
        elif path == "/api/product/42":
            if self.headers.get("X-Requested-With") == "fetch":
                self._send(200, json.dumps(PRODUCT), "application/json")
            else:
                self._send(403, json.dumps({"error": "missing X-Requested-With header"}), "application/json")
        else:
            self._send(404, "not found", "text/plain")
```

* Any path found in `PAGES` returns its HTML.
* `/api/product/42` is the **hidden API**. Without the header `X-Requested-With: fetch` it answers 403. With it, it answers the JSON. This lets the tool prove it can find the *minimal* headers an API needs (`headers == ["X-Requested-With"]` in a test).
* Everything else is 404.

Other routes in `do_GET` that exist for other tests: `/api/list?page=N&limit=M` (paging), `/api/cents` (price 2490 = 24.90 in cents), `/api/keys` (a GitHub-like JSON), `/api/secret` (401), `/ajax/fragment` (HTML fragment), `/file.pdf`, `/p/many`, `/p/split`, `/p/login`, `/login`, `/p/cents`, `/p/hidden-cents`, the French and "silent" terms pages.

**The server starter (lines 153-171):**

```python
def start(port: int = 0):
    """Start the shop in a background thread. Returns (server, base_url). Stop it with server.shutdown()."""
    class QuietServer(ThreadingHTTPServer):
        # On Windows SO_REUSEADDR lets a SECOND server bind a port that is already in use (an old copy keeps answering
        # with old code). Without it the second start fails and we pick the next port.
        allow_reuse_address = os.name != "nt"

        def handle_error(self, request, client_address):     # browsers drop connections: not worth a traceback
            pass

    server = QuietServer(("127.0.0.1", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"
```

* `port=0` means "operating system, give me any free port". Tests use it so they never collide. Run by hand (`python -m demo.shop`), the last lines use `start(8800)`.
* `("127.0.0.1", port)`: the shop listens **only on this computer**.
* `allow_reuse_address = os.name != "nt"`: on Linux/macOS this lets you restart a server quickly. On Windows (`nt`) the same option has a nasty side effect (two servers on one port), so it is switched off.
* `handle_error` is overridden with `pass`: when a browser closes a connection early, Python would print an ugly error. We ignore it.
* `threading.Thread(..., daemon=True).start()` runs `serve_forever` in the background. A *daemon* thread dies when the main program ends.
* `server.server_address[1]` is the real port number. The function returns the server (to call `.shutdown()`) and the base URL.

```python
if __name__ == "__main__":
    server, url = start(8800)
    print(f"Demo shop on {url}  (Ctrl+C to stop)")
    threading.Event().wait()
```

`__name__ == "__main__"` is true only when you run the file directly. `threading.Event().wait()` makes the main thread sleep for ever, so the background server keeps living until Ctrl+C.

### 1.3 Route table: what each route simulates

| Route | Status | What it simulates | Expected verdict |
|---|---|---|---|
| `/p/static` | 200 | A normal page: price in the HTML (`<span class='price'>`) | **L1** |
| `/p/embedded` | 200 | A page that says "Price on request" but carries the price in JSON-LD | **L2** |
| `/p/hidden` | 200 | A page that loads the price with `fetch('/api/product/42')` after 400 ms | **L3** (needs the browser once) |
| `/p/browseronly` | 200 | A page that computes the price in JavaScript, no API | **L4** |
| `/p/click` | 200 | The price appears only after clicking "Show price"; also a Buy button (POST) and a link to a forbidden page | **L3** if you give `#show`; Buy and link are refused |
| `/p/blocked` | **403** | A bot-protection wall ("Just a moment...") | **blocked**; with doors: **official_feed** |
| `/private/page` | 200 | A page that is fine technically but `robots.txt` says `Disallow: /private` | **refused** (never downloaded) |
| `/rss.xml` | 200 | The shop's own RSS feed that contains "INR 1,499": the *official door* | read when the page is closed |
| `/p/withterms` (+ `/terms`) | 200 | A page that is allowed, but its Terms forbid robots | warning: terms **prohibit** |
| `/robots.txt` | 200 | The shop's robots rules | - |
| `/api/product/42` | 403 / 200 | The hidden API; needs `X-Requested-With: fetch` | - |
| `/go-login` | 302 | A real redirect to `/login` (a form with a password field) | **login_wall** |
| `/p/flaky` | 503 then 200 | A busy server (tests the retry) | L1 after one retry |

**The one thing the shop never does:** it does not sell anything. `/api/buy` only records the POST.

### 1.4 How to run and test it (PowerShell)

Open PowerShell in the project folder and activate the virtual environment once:

```powershell
cd "C:\Users\khadi\OneDrive\Desktop\WebScraping\WebScraping-project"
.\.venv\Scripts\Activate.ps1
```

(If PowerShell refuses to run the script, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` first, or call `.\.venv\Scripts\python.exe` directly.)

Start the shop (keep this window open):

```powershell
python -m demo.shop
```

It prints `Demo shop on http://127.0.0.1:8800  (Ctrl+C to stop)`. In a **second** PowerShell window, ask it questions. Use `curl.exe` (with `.exe`: plain `curl` in PowerShell is a different command):

```powershell
curl.exe -i http://127.0.0.1:8800/p/static
curl.exe -i http://127.0.0.1:8800/api/product/42
curl.exe -i -H "X-Requested-With: fetch" http://127.0.0.1:8800/api/product/42
curl.exe -i http://127.0.0.1:8800/p/blocked
curl.exe -i http://127.0.0.1:8800/robots.txt
curl.exe -i -X POST http://127.0.0.1:8800/api/buy
```

You should see: 200 with the price; **403** without the header; **200 + JSON** with it; **403** with the "Just a moment..." page; the robots rules; and `{"ok": true}` for the POST.

Run the tool against each page (the second command opens a browser once, a few seconds):

```powershell
apifinder http://127.0.0.1:8800/p/static --needle 1499
apifinder http://127.0.0.1:8800/p/hidden --needle 1499 --browser
apifinder http://127.0.0.1:8800/private/page --needle 1499
```

### 1.5 Questions the professor may ask

* **Why don't you just test on real websites?** Real sites change, can block you, and it is not polite to hit them in every test. The local shop gives a stable, free, legal target and lets us *prove negatives* (no POST sent, forbidden page never fetched) by reading `Handler.seen` and `Handler.posts`.
* **How does the shop make a "hidden API"?** The page contains JavaScript that calls `/api/product/42` after 400 ms. The raw HTML has no price, but the browser network log shows the call. The API also demands a header, so the tool can find the minimal headers.
* **Why `port=0`?** The operating system picks a free port. Several tests can start their own shop at once without clashing. By hand we use 8800 so the address is predictable.
* **Why is the server bound to `127.0.0.1`?** Only this computer can reach it. The shop contains deliberate "traps" and must not be exposed to the network.

---

## 1b. `demo/run_demo.py`: the checkpoint demo

### What this is for

One command that runs the whole tool on the shop, one page per layer, then prints a table and the Markdown report of the L3 case. It was made for the course checkpoint.

### Walk through the code

```python
CASES = [
    ("L1 expected", "/p/static"),
    ("L2 expected", "/p/embedded"),
    ("L3 expected", "/p/hidden"),
    ("L4 expected", "/p/browseronly"),
    ("refused expected", "/private/page"),
]
```

A list of (label, path) pairs: the five pages and what each *should* give.

```python
def main() -> int:
    server, base = shop.start()
    print(f"Local demo shop: {base}   needle: 1499\n")
    results = []
    try:
        for label, path in CASES:
            print(f"... {path}", flush=True)
            results.append((label, path, triage(base + path, "1499", use_browser=True)))
    finally:
        server.shutdown()
```

* `shop.start()` starts the shop on a free port (no argument means port 0).
* For each case it calls `triage(base + path, "1499", use_browser=True)`: the full engine, with the browser allowed.
* `try ... finally: server.shutdown()` guarantees the shop is stopped even if something crashes.

```python
    print(f"\n{'page':18} {'expected':18} {'got':9} {'requests':9} detail")
    for label, path, v in results:
        detail = f"{v.speedup:.0f}x faster than the browser" if v.speedup else ""
        print(f"{path:18} {label:18} {v.layer:9} {v.requests_used:<9} {detail}")
    hidden = next(v for _, p, v in results if p == "/p/hidden")
    print("\n" + "=" * 70 + "\n" + report.to_markdown(hidden))
    expected = ["L1", "L2", "L3", "L4", "refused"]
    return 0 if [v.layer for _, _, v in results] == expected else 1
```

* The f-string formats print a neat table: `{path:18}` means "pad to 18 characters".
* `v.speedup` is how many times faster the direct API call was than the browser (only for L3).
* `next(... if p == "/p/hidden")` picks the L3 verdict, and `report.to_markdown` prints its report.
* The return value is the program's **exit code**: 0 if the five layers came out exactly as expected, 1 otherwise. `sys.exit(main())` at the bottom passes it to the system.

### How to run and test it

```powershell
python -m demo.run_demo
```

It needs Chrome or Edge installed (Selenium may download the driver once). It is not instant: the tool pauses politely between requests and starts a browser for some pages. Check the exit code afterwards:

```powershell
$LASTEXITCODE        # 0 = all five layers as expected
```

### Questions the professor may ask

* **What does the exit code mean?** 0 = the five pages gave L1, L2, L3, L4 and refused. 1 = at least one differed.
* **Why `try/finally`?** So the background server is always shut down, even after an error.

---

## 2. `demo/ui.py`: the web interface server

### 2.1 What this is for

This file starts a small web server on your computer (port 8900). It does three things: serves the page (`/`), tells the page the version (`/version`), and runs the tool when the page asks (`POST /run`). It also starts the demo shop. It turns the command-line tool into a clickable interface, for presentations.

### 2.2 Walk through the code

**Imports and the "ladder" vocabulary (lines 10-24):**

```python
from demo import shop
from finder import config, l3_network
from finder.triage import triage

LABELS = [("L0", "robots.txt gate"), ("L1", "Raw HTML"), ("L2", "Embedded JSON"),
          ("L3", "Hidden API (browser network log)"), ("L4", "A browser is needed")]
DOOR_LABEL = ("Door", "Official door: the site's own feed or API")
```

* The UI *imports the engine*: `triage` is the main function. The UI does no scraping itself.
* `LABELS` are the five steps of the **ladder** (cheapest first). `DOOR_LABEL` is an optional sixth step.

**The states of the ladder (lines 26-43):**

```python
# For each verdict: the state of L0..L4. found = this is the answer, miss = looked, not there, ok = passed,
# stop = refused, skip = not reached or not needed.
STATES = {
    "refused":   ["stop", "skip", "skip", "skip", "skip"],
    "blocked":   ["stop", "skip", "skip", "skip", "skip"],
    "official_feed": ["stop", "skip", "skip", "skip", "skip"],       # the page said no; the door (6th step) is the answer
    "login_wall": ["stop", "skip", "skip", "skip", "skip"],
    "api_forbidden": ["ok", "miss", "miss", "stop", "skip"],
    "api_direct": ["ok", "skip", "skip", "found", "skip"],
    "error":     ["ok", "skip", "skip", "skip", "skip"],
    "L1":        ["ok", "found", "skip", "skip", "skip"],
    "L2":        ["ok", "miss", "found", "skip", "skip"],
    "L3":        ["ok", "miss", "miss", "found", "skip"],
    "L3_post":   ["ok", "miss", "miss", "found", "skip"],
    "L4":        ["ok", "miss", "miss", "miss", "found"],
    "not_found": ["ok", "miss", "miss", "miss", "miss"],
    "L3_L4":     ["ok", "miss", "miss", "skip", "skip"],       # the browser was not used
}
```

Read each row as five lights, for L0 to L4. Example, `"L3"`: L0 `ok` (robots.txt allowed it), L1 `miss` (not in the HTML), L2 `miss` (not in embedded JSON), L3 `found` (the answer), L4 `skip` (not needed). `"refused"`: L0 `stop`, nothing else was reached. `"api_forbidden"`: the page was allowed but the hidden API is forbidden by its robots.txt, so L3 shows `stop`. `"L3_L4"`: the browser was not used, so L3 and L4 were never looked at.

**Constants (lines 44-46):**

```python
SHOP_URL = "http://127.0.0.1:8800"            # where the local demo shop really runs (set by main(), may differ)
GOOD = ["L1", "L2", "L3", "L3_post", "L4", "api_direct", "official_feed"]
MAX_CLICK_LINES = 6
```

`SHOP_URL` is a default; the real address is set at start-up (see below). `MAX_CLICK_LINES` limits how many click selectors the UI accepts.

**`ladder()` (lines 49-55): the builder:**

```python
def ladder(layer: str, door: str | None = None) -> list[dict]:
    """The steps L0..L4, plus a sixth 'official door' step when the tool looked for one after a stop."""
    states = STATES.get(layer, STATES["error"])
    rows = [{"id": i, "label": label, "state": state} for (i, label), state in zip(LABELS, states)]
    if door:
        rows.append({"id": DOOR_LABEL[0], "label": DOOR_LABEL[1], "state": door})
    return rows
```

* `STATES.get(layer, STATES["error"])`: look up the five states for this verdict. If the verdict is unknown, use the `error` row (a safe default, never a crash).
* `zip(LABELS, states)` pairs each label with its state. The list comprehension makes one dictionary per step: `{"id": "L3", "label": "Hidden API ...", "state": "found"}`. That list is exactly what the page draws.
* If `door` is given (`"found"` or `"miss"`), a sixth row `Door` is added.

**`_clean_clicks()` (lines 58-60):**

```python
def _clean_clicks(raw) -> list[str]:
    lines = raw if isinstance(raw, list) else str(raw or "").splitlines()
    return [str(line).strip()[:200] for line in lines if str(line).strip()][:MAX_CLICK_LINES]
```

The click box in the page is one text field with one CSS selector per line. This turns it into a clean list: split into lines, strip spaces, drop blank lines, cut each to 200 characters, keep at most 6. (The browser layer itself clicks at most 3 elements; `MAX_CLICKS = 3` in `finder/l3_network.py`.)

**`run_triage()` (lines 63-81): the heart:**

```python
def run_triage(payload: dict) -> tuple[int, dict]:
    url, needle = str(payload.get("url", "")).strip(), str(payload.get("needle", "")).strip()
    if not url.startswith(("http://", "https://")):
        return 400, {"error": "The URL must start with http:// or https://"}
    match = "key" if payload.get("match") == "key" else "value"
    clicks = _clean_clicks(payload.get("clicks"))
    show = bool(payload.get("show"))
```

* `payload` is the dictionary the page sent. It returns a pair `(HTTP status, body)`.
* The URL must start with `http://` or `https://`. This blocks `file:///etc/passwd` and similar. Status **400** = "bad request".
* `match` is `"key"` (the needle is a *field name* in JSON) or `"value"`. Anything else becomes `"value"`.

```python
    try:
        verdict = triage(url, needle, use_browser=bool(payload.get("browser")) or bool(clicks),
                         capture_fn=lambda u, n: l3_network.capture(u, n, headless=not show, mode=match, clicks=clicks),
                         match=match, clicks=clicks, check_terms=bool(payload.get("terms")),
                         find_doors=bool(payload.get("doors")))
    except ValueError as error:
        return 400, {"error": f"Bad needle: {error}"}
    except Exception as error:                                   # never leave the page waiting forever
        return 500, {"error": f"Unexpected error: {type(error).__name__}: {error}"}
```

* `use_browser=... or bool(clicks)`: if you ask for clicks, a browser is needed, so it is switched on.
* `capture_fn=lambda u, n: ...` hands `triage` a tiny function that opens the browser. `headless=not show`: if the "Show the browser window" box is ticked, the window is visible.
* `ValueError` is what `triage` raises for a risky needle (empty, too short, e.g. `"19"`). It becomes **400** "Bad needle".
* Any other error becomes **500** with the error name. The comment says why: otherwise the page would wait for ever.

```python
    door = "found" if verdict.layer == "official_feed" else (
        ("miss" if verdict.doors else None) if payload.get("doors") and verdict.layer in ("blocked", "refused") else None)
    return 200, {**asdict(verdict), "ladder": ladder(verdict.layer, door)}
```

The nested expression, step by step:

1. If the verdict is `official_feed`, the door state is `"found"`.
2. Otherwise, if the user asked for doors **and** the verdict is `blocked` or `refused`: the state is `"miss"` when the tool listed doors but none had the value, or `None` when it listed none.
3. In every other case: `None` (no sixth step).

`asdict(verdict)` turns the `Verdict` dataclass into a plain dictionary. `{**asdict(verdict), "ladder": ...}` copies all its fields into a new dictionary and adds the `ladder` key. That is the JSON the page receives.

**The page text and the request handler (lines 84-107):**

```python
PAGE = (Path(__file__).with_name("page.html")).read_text(encoding="utf-8")       # the whole interface lives in page.html


class Handler(BaseHTTPRequestHandler):
    lock = threading.Lock()                       # one browser at a time
```

* `PAGE` reads `page.html` **once**, when the module is loaded. `Path(__file__).with_name("page.html")` means "the file named page.html next to this file".
* `lock` is shared by all requests. It makes sure only one tool run happens at a time (the server is multi-threaded, and two browsers at once would be heavy and impolite).

```python
    def do_GET(self):
        if self.path == "/":
            self._send(200, PAGE.replace("__SHOP__", SHOP_URL), "text/html; charset=utf-8")
        elif self.path == "/version":
            self._send(200, json.dumps({"version": config.VERSION}), "application/json")
        else:
            self._send(404, "not found", "text/plain")
```

* `/` sends the page after replacing the placeholder `__SHOP__` with the real shop address (the shop may run on another port if 8800 was busy).
* `/version` returns `{"version": "0.4.0"}`. The page shows it in the header.
* Anything else: 404.

**`do_POST`: the only action, with its guards (lines 109-126):**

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
        with self.lock:
            status, body = run_triage(payload)
        self._send(status, json.dumps(body, ensure_ascii=False), "application/json")
```

Step by step:

1. Only the path `/run` is accepted for POST.
2. `hosts` is the list of **allowed Host values**: `127.0.0.1:<port>` and `localhost:<port>`, using the real port of this server.
3. **Host check.** The `Host` header must be one of those. *Why:* a trick called **DNS rebinding** lets a hostile website make the browser think `evil.example` is your computer. The browser would then send `Host: evil.example`, which is refused here.
4. **Origin check.** Browsers add an `Origin` header to POST requests started by *another website's* page. If `Origin` exists and is not `http://127.0.0.1:<port>` or `http://localhost:<port>`, the answer is **403 "forbidden origin"**. *Why:* without this, any web page you visit could secretly send `POST /run` to your computer and make it fetch URLs for it (a *cross-site request*). The comment in the code says exactly that.
5. **Content-Type check.** It must start with `application/json`, else **415**. *Why:* a web page can send a simple `text/plain` POST to another address without asking permission. A JSON POST from another site forces the browser to send a permission question first (a *CORS preflight*, an `OPTIONS` request). This server does not answer `OPTIONS` (Python answers 501), so the browser blocks it. The test comment says "forces a CORS preflight in browsers".
6. Read the body: `Content-Length` says how many bytes; `json.loads` parses them. A broken body gives **400**. `or b"{}"` makes an empty body a harmless empty object.
7. `with self.lock:` runs `run_triage` while holding the lock.
8. Send the status and body as JSON. `ensure_ascii=False` keeps characters such as `₹` and `£` readable.

**Starting the server (lines 129-150):**

```python
def start(port: int = 8900):
    class QuietServer(ThreadingHTTPServer):
        ...
    server = QuietServer((os.environ.get("UI_BIND", "127.0.0.1"), port), Handler)   # UI_BIND=0.0.0.0 only inside Docker
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"
```

(`...` stands for the same `QuietServer` class as in `shop.py`.)

* The address to listen on comes from the environment variable `UI_BIND`, with default **`127.0.0.1`**. Only Docker sets it to `0.0.0.0` (see section 5).

```python
def _first_free(starter, first_port: int):
    """Start a server on the first free port from first_port (an old copy may still hold the usual one)."""
    for port in range(first_port, first_port + 10):
        try:
            return starter(port)
        except OSError:
            continue
    raise OSError(f"no free port between {first_port} and {first_port + 9}")
```

Try ports 8900, 8901, ... up to 10 ports. `OSError` means "port already used", so try the next. If none is free, raise an error.

**The main block (lines 153-160):**

```python
if __name__ == "__main__":
    global_shop, SHOP_URL = _first_free(shop.start, 8800)
    print(f"Demo shop on {SHOP_URL}")
    server, url = _first_free(start, 8900)
    print(f"Hidden API Finder on {url}   (Ctrl+C to stop)", flush=True)
    if not os.environ.get("UI_NO_BROWSER"):
        webbrowser.open(url)
    threading.Event().wait()
```

1. Start the shop on the first free port from 8800. The assignment to `SHOP_URL` happens at module level, so it replaces the default constant that `do_GET` reads.
2. Start the interface from 8900.
3. Open the page in your default browser, *unless* `UI_NO_BROWSER` is set (Docker sets it: a container has no screen).
4. Sleep for ever; Ctrl+C stops everything.

### 2.3 Why `127.0.0.1` only?

* This server can **make your computer download any URL** you give it, and open a browser. If it listened on all interfaces, anybody on your Wi-Fi could use your machine to fetch pages (an *open proxy*).
* Listening on `127.0.0.1` means only programs on the same computer can connect.
* But your own browser is also "on the same computer", and it opens websites from the whole internet. That is why `do_POST` also checks `Host` and `Origin` and requires JSON: a malicious *web page* in your browser cannot use `/run`.
* Inside Docker the story changes: see section 5.

**A small rough edge to know about (honest limit).** If someone POSTs valid JSON that is not an object (for example `[1,2]`), `run_triage` crashes on `payload.get`, and the server just drops the connection (no 400). It is harmless because it is local only, but a stricter version would check `isinstance(payload, dict)`.

### 2.4 How to run and test it (PowerShell)

```powershell
python -m demo.ui
```

It prints the shop address and `Hidden API Finder on http://127.0.0.1:8900` and opens your browser. To start without opening the browser:

```powershell
$env:UI_NO_BROWSER = "1"; python -m demo.ui
```

In a second window, try the guards (replace `8900` if the program printed another port):

```powershell
curl.exe -s http://127.0.0.1:8900/version
curl.exe -i -X POST http://127.0.0.1:8900/run -H "Content-Type: application/json" -H "Origin: http://evil.example" -d "{}"
curl.exe -i -X POST http://127.0.0.1:8900/run -H "Content-Type: text/plain" -d "{}"
curl.exe -i -X OPTIONS http://127.0.0.1:8900/run
```

Expected: `{"version": "0.4.0"}`; then **403** `forbidden origin`; then **415** `JSON only`; then **501** (the server does not support OPTIONS).

A real run, with the answer shown as a table (use the shop address printed at start-up):

```powershell
$body = '{"url":"http://127.0.0.1:8800/p/static","needle":"1499"}'
$r = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8900/run -ContentType "application/json" -Body $body
$r | Select-Object layer, requests_used, recommendation | Format-List
$r.ladder | Format-Table
```

You should see `layer : L1` and a ladder `ok, found, skip, skip, skip`.

Automatic tests for this file:

```powershell
python -m pytest -q tests/test_ui.py
```

### 2.5 Questions the professor may ask

* **Why do you check `Origin` and `Host`?** To stop other websites from using your local server. `Origin` catches a cross-site request; `Host` catches DNS rebinding. Both are tested in `test_another_website_cannot_use_the_tool`.
* **What is the lock for?** The server handles each request in a thread. The lock makes runs happen one after another: one browser at a time, and never two parallel crawls.
* **What does `ladder()` return and who uses it?** A list of steps `{id, label, state}`. The page draws them as coloured boxes. A test checks that every verdict of the engine has a row in `STATES`.
* **Why does `run_triage` return `(status, body)` instead of sending the answer?** So it can be tested without a server: `test_options_are_passed_to_the_triage` calls it directly.

---

## 3. `demo/page.html`: the page you see

### 3.1 What this is for

One single file that contains the whole interface: the design (CSS), the structure (HTML) and the behaviour (JavaScript), about 400 lines. It has three tabs: a **Guided tour** of ten scenes for a presentation, a **Lab** where you type a URL and a value, and a **Scoreboard**. After each run it shows a banner, the ladder, four tiles, a "compliance receipt", and ready-to-copy code.

### 3.2 Walk through the code

#### a) The structure of the page (HTML)

The page is built from these blocks, top to bottom:

| Block | What is in it |
|---|---|
| `<header>` | Logo, version, "Presentation mode" button, tagline, **the six rules**, the three **tabs** (`<nav>`) |
| `<section id="tour">` | The guided tour: progress dots, title of the scene, Back / Run / Next buttons |
| `<section id="lab">` | The form: URL, needle, options, click box, Run button, example buttons |
| `<section id="score">` | The scoreboard and history |
| `<div id="out">` | **The result area**, shared by all tabs: banner, ladder, tiles, receipt, facts, code, warnings |
| `<details class="advanced">` | "What do the layers mean?" help |
| `<footer>` | "runs only on your computer (127.0.0.1)" |
| `<script>` | All the JavaScript |

#### b) The six rules (lines 103-110)

```html
 <ol class="rules">
  <li class="rule"><b>1</b>Read robots.txt before any page</li>
  <li class="rule"><b>2</b>Say who we are (honest User-Agent)</li>
  <li class="rule"><b>3</b>No login, no cookies</li>
  <li class="rule"><b>4</b>A captcha is a no, not a puzzle</li>
  <li class="rule"><b>5</b>Read only: GET, safe clicks</li>
  <li class="rule"><b>6</b>Slow down, small request budget</li>
 </ol>
```

`<ol>` is an ordered list. These six rules are the *ethics of the tool*, always visible. Where each lives in the code:

1. **robots.txt first**: the L0 gate (`finder/legal.py`). `/private/page` shows it.
2. **Honest User-Agent**: `config.USER_AGENT` is `Mozilla/5.0 (compatible; ApiFinder/0.4.0; CONTACT)`: it names the tool and a contact. The browser gets the same one.
3. **No login, no cookies**: a login wall is recognised and the tool stops (`login_wall`); it never types a password.
4. **A captcha is a no**: a bot wall is recognised (`blocked`) and left alone, never solved.
5. **Read only**: the tool only does GET; a POST API is reported but *never replayed* (`L3_post`); risky clicks are refused.
6. **Slow down**: `config.DELAY_SECONDS = 2` between requests (never below `MIN_DELAY = 1.0`), and `MAX_REQUESTS = 30` per run.

CSS shows them in 3 columns: `.rules{display:grid;grid-template-columns:repeat(3,1fr);...}`. On a narrow screen (`@media(max-width:820px)`) they become one column.

#### c) The CSS in short (lines 5-97)

You do not need to know every line. The ideas:

* **Variables** in `:root{--ink:...;--green:...;--red:...}`: colours defined once, used everywhere with `var(--green)`.
* **Outcome colours.** The result banner takes a class that picks its colours:

```css
.banner.good{background:var(--greenbg);border-color:#a9c5a0}.banner.good .t,.banner.good .ic{color:var(--green)}
.banner.door{background:var(--tealbg);border-color:#9ec4c6}.banner.door .t,.banner.door .ic{color:var(--teal)}
.banner.stop{background:var(--redbg);border-color:#dbb0a6}.banner.stop .t,.banner.stop .ic{color:var(--red)}
.banner.neutral{background:var(--amberbg);border-color:#dcc98f}.banner.neutral .t,.banner.neutral .ic{color:var(--amber)}
```

  Green = found, teal = found by an official door, red = stopped on purpose, amber = not found / not decided.
* **Ladder boxes.** Each step is a `.st` box that starts invisible and slightly lower: `opacity:0;transform:translateY(6px);transition:all .35s`. Adding the class `.in` makes it fade in. State classes give the colour: `.st.found` green, `.st.miss` amber, `.st.stop` red, `.st.skip` dim, `.st.door` teal.
* **`.hidden{display:none}`**: the one class used to show or hide tabs and the result area.
* **`body.present{font-size:19px}`** and **`body.present .advanced{display:none}`**: the whole "presentation mode".

#### d) The tabs (lines 227-233)

```javascript
function tab(name) {
  for (const t of ["tour", "lab", "score"]) { $("#" + t).classList.toggle("hidden", t !== name); $("#t-" + t).classList.toggle("on", t === name); }
  if (name === "score") drawScore();
}
$("#t-tour").onclick = () => tab("tour"); $("#t-lab").onclick = () => tab("lab"); $("#t-score").onclick = () => tab("score");
```

* `$` (line 173) is a short name for `document.querySelector`: find an element by CSS selector.
* `classList.toggle("hidden", t !== name)` adds the class `hidden` when the section is **not** the chosen one, and removes it when it is. So exactly one section shows.
* The button of the chosen tab gets the class `on` (underlined).
* When you open the Scoreboard it is redrawn.

#### e) The helper that builds elements (line 174)

```javascript
function el(tag, text, cls, parent) { const e = document.createElement(tag); if (text !== undefined && text !== null) e.textContent = text; if (cls) e.className = cls; if (parent) parent.appendChild(e); return e; }
```

`el("div", "hello", "tile", box)` creates `<div class="tile">hello</div>` and puts it in `box`. **Important for security:** the text is set with `textContent`, never `innerHTML`. `textContent` treats the text as plain text, so a hostile web page title that contains `<script>` is shown as text and never executed. The file contains no `innerHTML` at all (checked).

#### f) Vocabulary: how a verdict becomes words (lines 178-196)

```javascript
const HEAD = {
  L1: ["good", "found", "Found in the raw HTML (Layer 1)"], L2: ["good", "found", "Found in data embedded in the page (Layer 2)"],
  ...
  refused: ["stop", "stop", "Stopped on purpose: robots.txt says no"], blocked: ["stop", "stop", "Stopped on purpose: a bot-protection wall"],
  ...
};
const STOPS = ["refused", "blocked", "login_wall", "api_forbidden"];
const GOOD = ["L1", "L2", "L3", "L3_post", "L4", "api_direct", "official_feed"];
const MARK = {found: "the answer", miss: "looked, not there", stop: "stopped", ok: "passed", skip: "not needed"};
```

* `HEAD` maps a verdict to three things: the **banner colour class** (`good`, `door`, `stop`, `neutral`), a short **icon word** (`found`, `feed`, `stop`, `open`, `error`), and the **title**.
* `WHY` (not shown) holds a paragraph for each stop verdict, for example for `refused`: "robots.txt is the owner's public sign saying 'no robots here'. The tool read it BEFORE touching the page and downloaded nothing from the forbidden path."
* `STOPS` and `GOOD` are used to count the scoreboard.
* `MARK` turns a state into words shown inside each ladder box.

#### g) The `SCENES` array: the guided tour (lines 199-221)

```javascript
const SCENES = [
 {kind: "local", title: "The easy case: the value is in the HTML", url: LOCAL + "/p/static", needle: "1499", opts: {},
  why: "Most pages stop at the cheapest layer.", say: ["One request, no browser: requests + BeautifulSoup.", "You get a ready-to-run script with a CSS selector verified against the page."]},
 ...
```

`SCENES` is a list of objects. Each has: `kind` (`local`, `real` or `stop`: gives a coloured badge), `title`, `url`, `needle`, `opts` (which options to switch on), `why` (one line shown under the title) and `say` (talking points for the presenter). `LOCAL` is the shop address (`const LOCAL = "__SHOP__";`, replaced by the server).

The ten scenes:

| # | Kind | Page | Option | What the audience learns |
|---|---|---|---|---|
| 1 | local | `/p/static` | none | **L1**: one request, no browser |
| 2 | local | `/p/embedded` | none | **L2**: price in embedded JSON |
| 3 | local | `/p/hidden` | `browser` | **L3**: the tool watches the browser once, then replays the API without a browser |
| 4 | local | `/p/click` | `clicks: "#buy\n#show"` | Buy is **refused**; the safe "Show price" click works |
| 5 | local | `/private/page` | none | **refused** by robots.txt: a stop is a correct result |
| 6 | local | `/p/blocked` | `doors` | Bot wall left alone, then the shop's RSS feed has the value |
| 7 | real | nytimes.com | `doors` | Captcha wall recognised, not solved; the publisher's RSS gives the headline |
| 8 | stop | google.com/search | `doors` | Refused at L0; the official door needs a key of your own |
| 9 | local | `/p/withterms` | `terms` | Terms forbid robots: amber warning, "not legal advice" |
| 10 | real | books.toscrape.com | none | L1 on a real practice site, 2 requests |

Scenes 7, 8 and 10 touch real websites (kind `real` / `stop`); the others are safe and local.

The functions that draw and move through the tour (lines 236-257):

```javascript
function drawScene() {
  const s = SCENES[scene];
  const badge = $("#sbadge"); badge.textContent = ""; el("span", s.kind === "local" ? "safe local demo" : s.kind === "real" ? "real website" : "real website · must stop", ...
  ...
  $("#prev").disabled = scene === 0; $("#next").disabled = scene === SCENES.length - 1;
  ...
}
$("#prev").onclick = () => { if (scene > 0) { scene--; drawScene(); } };
$("#next").onclick = () => { if (scene < SCENES.length - 1) { scene++; drawScene(); } };
$("#runscene").onclick = async () => {
  const s = SCENES[scene];
  await run({url: s.url, needle: s.needle, browser: !!s.opts.browser, clicks: s.opts.clicks || "", key: !!s.opts.key, terms: !!s.opts.terms, doors: !!s.opts.doors, show: false}, s);
  done.add(scene); drawScene();
};
```

* `scene` is the number of the current scene; `done` is a `Set` of scenes already run. The progress **dots** show the current one (blue), done ones (light blue), and are clickable.
* `describe(opts)` writes the line "Address ... Needle ... Options: browser, official doors".
* Back is disabled on scene 1, Next on the last.
* `!!s.opts.browser` turns a value like `1` or `undefined` into `true` / `false`.
* `await run(...)` waits for the answer before marking the scene done.

#### h) The `EXAMPLES` array and the Lab (lines 260-299)

```javascript
const EXAMPLES = [
 ["Local demo shop (safe: nothing real is touched)", [
  ["L1: price in the HTML", LOCAL + "/p/static", "1499", {}],
  ["L2: price in embedded JSON", LOCAL + "/p/embedded", "1499", {}],
  ["L3: hidden API", LOCAL + "/p/hidden", "1499", {browser: 1}],
  ...
```

Three groups of example buttons: **14 local shop examples**, **8 real sites that allow polite access** (books.toscrape.com, quotes.toscrape.com, github API, PokeAPI, BBC, Wikipedia...), **4 real sites where the tool must stop** (NYTimes, Google search, lobste.rs, a Cloudflare test page). Each example is `[label, url, needle, options]`.

```javascript
function fill(url, needle, o) {
  $("#url").value = url; $("#needle").value = needle; $("#browser").checked = !!o.browser; $("#doors").checked = !!o.doors;
  $("#key").checked = !!o.key; $("#terms").checked = !!o.terms; $("#clicks").value = o.clicks || ""; $("#show").checked = false;
}
```

Clicking an example **fills the form** (it does not run). The small self-running function after it builds the buttons with a loop. Then press Run:

```javascript
$("#run").onclick = () => run({url: $("#url").value, needle: $("#needle").value, browser: $("#browser").checked, show: $("#show").checked, match: $("#key").checked ? "key" : "value", terms: $("#terms").checked, doors: $("#doors").checked, clicks: $("#clicks").value}, null);
```

It reads every form field and calls `run`. The Lab options (checkboxes): open a browser if needed (on by default), look for an official feed if the site says no (on by default), "I typed a field name" (`key`), read the terms, show the browser window; plus the click box.

#### i) `run()`: talking to the server (lines 302-314)

```javascript
async function run(payload, sceneInfo) {
  const buttons = [$("#run"), $("#runscene")]; const old = buttons.map(b => b.textContent);
  buttons.forEach(b => { b.disabled = true; b.textContent = ""; el("span", "", "spin", b); b.append("Working…"); });
  $("#out").classList.add("hidden");
  const started = performance.now(); let data;
  try {
    const res = await fetch("/run", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({...payload, match: payload.match || (payload.key ? "key" : "value")})});
    data = await res.json();
  } catch (e) { data = {error: "Could not reach the local server: " + e}; }
  const seconds = (performance.now() - started) / 1000;
  buttons.forEach((b, i) => { b.disabled = false; b.textContent = old[i]; });
  show(data, seconds, sceneInfo, payload);
}
```

1. Both Run buttons are disabled and show a spinner and "Working…" (so you cannot start two runs).
2. The old result is hidden.
3. `performance.now()` starts a stopwatch.
4. `fetch("/run", {method: "POST", ...})` sends the form as JSON to the local server (`demo/ui.py`). `await` waits for the answer. The header `Content-Type: application/json` is what the server's check requires. The browser itself adds `Host` (and `Origin` if needed): they pass the server's check because the page was served by that same server.
5. If the server cannot be reached, `data` becomes `{error: ...}`: the page shows a message instead of freezing.
6. The stopwatch result (`seconds`) is the "time" tile. Buttons come back. `show()` draws the answer.

#### j) `show()`: from a verdict to banner, ladder, tiles and chips (lines 321-387)

Start: if the server answered with an error, show a red banner "Could not run", clear every panel and stop:

```javascript
  if (d.error) {
    const b = el("div", "", "banner stop", banner); el("div", "error", "ic", b); const t = el("div", "", "", b); el("p", "Could not run", "t", t); el("div", d.error, "", t);
    ["steps", "tiles", "receipt", ...].forEach(i => $("#" + i).textContent = ""); return;
  }
```

**1. Banner.**

```javascript
  const [cls, icon, title] = HEAD[d.layer] || ["neutral", "open", d.layer];
  const b = el("div", "", "banner " + cls, banner); el("div", icon, "ic", b); const t = el("div", "", "", b);
  el("p", title, "t", t); el("div", d.recommendation, "", t);
```

`HEAD[d.layer]` gives the class, icon and title. If the layer is unknown the fallback is a neutral banner with the raw name. The second line is `d.recommendation`: the plain-English advice written by the engine.

**2. Score and history.**

```javascript
  score.runs++; score.requests += d.requests_used || 0;
  if (d.layer === "official_feed") score.doors++; else if (GOOD.includes(d.layer)) score.found++;
  if (STOPS.includes(d.layer) || d.stopped_by) score.stopped++;
  history.unshift({title: sceneInfo ? sceneInfo.title : "Lab", url: d.url, layer: d.layer, requests: d.requests_used, seconds});
```

Counters for the Scoreboard. Note: an `official_feed` result counts as a door *and*, because `d.stopped_by` is set (the page itself was refused or blocked), also as "stopped on purpose". `history.unshift` puts the newest first.

**3. The ladder, revealed step by step.**

```javascript
  (d.ladder || []).forEach((s, i) => {
    const e = el("div", "", "st " + s.state + (s.id === "Door" && s.state === "found" ? " door" : ""), steps);
    el("div", s.id, "n", e); el("div", s.label, "l", e); el("div", MARK[s.state] || s.state, "s", e);
    setTimeout(() => e.classList.add("in"), 140 + i * 230);
  });
```

For each step from the server (`{id, label, state}`): create a box with class `st found` (or `st miss`...), put in the id ("L3"), the label, and the words from `MARK`. `setTimeout(..., 140 + i * 230)` adds the class `in` a little later for each step (140 ms, 370 ms, 600 ms...). The CSS transition then fades each box in one after the other: it looks like the tool *climbing the ladder*. A found `Door` also gets the class `door` (teal).

**4. The four tiles.**

```javascript
  tile(String(d.requests_used ?? "-"), "HTTP requests used"); tile(seconds.toFixed(1) + " s", "time");
  tile(d.speedup ? Math.round(d.speedup) + "x" : "n/a", "faster than a browser"); tile(String((d.warnings || []).length), "warnings");
```

Requests used (from the engine), time (the stopwatch), speed-up of a direct API call over the browser (only if the engine measured it), and the number of warnings. `??` means "if null or undefined use the next value".

**5. The compliance receipt (chips).**

```javascript
  ["robots.txt read first", "honest User-Agent", "no login, no cookies", "no captcha solved", "no POST sent", (d.requests_used || 0) + " requests, paused between each"].forEach(x => el("span", x, "chip", rc));
```

Six small "chips" (CSS draws a green `+` before each). **Be precise when you present it:** the first five are fixed sentences. They are not measured per run; they describe what the tool is *built* to do, and tests enforce them (no POST sent: `Handler.posts == []`). Only the last chip uses real data (the number of requests).

**6. The other panels.**

* *Why it stopped*: `WHY[d.layer]` (or `WHY[d.stopped_by]`) in a red box.
* *Official doors*: for each door in `d.doors`: a tag (`found`, `needs key`, `off limits`...), kind (FEED/API), label, URL, a note and up to three sample headlines.
* *Facts*: the hidden API (`d.method + " " + d.endpoint`), the headers needed besides the User-Agent, the CSS selector (L1), the JSON path (L2).
* *Evidence*: a list of the proofs the engine collected.
* *Speed*: `Browser: X s · direct call: Y s (about N× faster)`.
* *Terms*: the verdict (`prohibits`, `mentions`, `silent`, `unread`, `no_link`) and the quoted sentences, red if `prohibits`, amber otherwise, followed by "This is not legal advice: a person must read the terms."
* *Hints and warnings*: alternatives (feeds, sitemaps), paging parameters, warnings.
* Last line: `$("#out").scrollIntoView({behavior: "smooth", block: "start"})` scrolls the page to the result.

#### k) Copy buttons (lines 315-320, 381-382)

```javascript
function codeBlock(parent, title, text) {
  const head = el("div", "", "codehead", parent); el("b", title, "", head);
  const b = el("button", "Copy", "", head); b.type = "button"; b.onclick = () => { navigator.clipboard.writeText(text); b.textContent = "Copied"; setTimeout(() => b.textContent = "Copy", 1500); };
  el("pre", text, "code", parent);
}
```

It makes a header with a title and a **Copy** button, then a `<pre>` block (dark box, text kept as it is). Clicking Copy calls `navigator.clipboard.writeText(text)` and for 1.5 seconds the button says "Copied". It is used twice: the ready-to-run Python script (`d.python_code`) and the same call with curl (`d.curl`). The clipboard works because `127.0.0.1` is treated by browsers as a secure origin.

#### l) Presentation mode (line 233)

```javascript
$("#present").onclick = () => { document.body.classList.toggle("present"); $("#present").textContent = document.body.classList.contains("present") ? "Normal mode" : "Presentation mode"; };
```

Toggles the class `present` on `<body>`. The CSS then makes the text bigger (`19px` instead of `16px`) and hides the "What do the layers mean?" help box (`body.present .advanced{display:none}`). The button text flips between "Presentation mode" and "Normal mode". Handy on a projector.

#### m) Keyboard (lines 254-257)

```javascript
document.addEventListener("keydown", e => {
  if (/INPUT|TEXTAREA/.test(document.activeElement.tagName) || $("#tour").classList.contains("hidden")) return;
  if (e.key === "ArrowRight") $("#next").click(); else if (e.key === "ArrowLeft") $("#prev").click(); else if (e.key.toLowerCase() === "r") $("#runscene").click();
});
```

* Right arrow = Next, Left arrow = Back, **R** = Run the scene.
* It does nothing while you type in a text field (otherwise typing "r" in the URL box would start a run) or when the tour tab is not visible.
* The shortcut simply *clicks the button*, so a disabled button stays disabled.

#### n) Scoreboard and start-up (lines 390-399)

`drawScore()` builds five tiles (runs, answers found, found via an official door, stopped on purpose, total HTTP requests) and the last 30 history lines. The last two lines of the file:

```javascript
fetch("/version").then(r => r.json()).then(v => $("#ver").textContent = "v" + v.version).catch(() => {});
drawScene();
```

Ask the server for the version and show `v0.4.0` in the header (errors ignored), then draw scene 1.

### 3.3 How to run and test it (PowerShell)

```powershell
python -m demo.ui
```

Then in the browser:

1. **Guided tour**: click *Run this scene* on scene 1. Watch the ladder appear step by step. Press the right arrow key, then **R**.
2. Click *Presentation mode* and see the text grow.
3. Click *Try it yourself*, press an example such as "L3: hidden API", then *Run*.
4. After a run, click **Copy** and paste into a file: it is a ready-to-run Python script.
5. Open the Scoreboard tab.
6. Press **F12**, open the *Network* tab, run a scene, and click the `run` request to see the JSON the page sent and received.

Scenes 7, 8 and 10 contact real sites (a handful of polite requests). Skip them if you do not need them.

Automatic checks of the page content (no browser needed): `python -m pytest -q tests/test_ui.py` (they look for `id="clicks"`, "Guided tour", "no captcha solved", and at least ten `kind: "` scenes).

### 3.4 Questions the professor may ask

* **Why is everything in one HTML file?** It is simple to ship and to read: the Python server reads one file. There is no build step and no framework.
* **How does the page get the shop address?** The file contains the placeholder `__SHOP__`. `ui.py` replaces it with the real address when it sends the page.
* **Is the compliance receipt computed?** Mostly it is fixed text describing the tool's built-in rules (backed by tests). Only the request count is measured.
* **Could a hostile website inject code in your page?** All data from the server or from sites is written with `textContent`, never `innerHTML`, so it can never run as script.

---

## 4. The tests: pytest, the benchmark and the live campaign

There are three levels of proof, from fastest to slowest:

| Level | Where | Needs internet? | Needs a browser? | Time |
|---|---|---|---|---|
| Unit and local-shop tests | `tests/` | no | no | seconds |
| Real-browser tests (opt-in) | `tests/test_demo_integration.py` | no | yes | slower (a browser starts) |
| Accuracy benchmark | `benchmark/evaluate.py` | no | no | a second |
| Live campaign on 184 real URLs | `benchmark/live_test.py` | **yes** | for 12 rows | about 30 minutes |

### 4A. The pytest suite in `tests/`

#### What this is for

Tests are small programs that check that the tool still does what it should, every time you change something. If a test fails you know *what* broke.

#### Walk through

**How the tests are organised.** `pyproject.toml` configures pytest:

```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]
```

`testpaths` says "look in `tests/`". `pythonpath = ["."]` puts the project folder on Python's path, so `from demo import shop` and `from finder import ...` work. Today pytest collects **244 tests**: 229 pass and 10 are skipped (the browser ones) in about 7 seconds.

| File | What it checks | How (no internet) |
|---|---|---|
| `test_needle.py` | How a needle matches: `1499` equals `1,499.00` or `₹ 1 499`, but not look-alikes (`14.99`, `21499`); dangerous needles (empty, too short) raise `ValueError` | direct calls |
| `test_l1_l2.py` | L1 (HTML search) and L2 (embedded JSON) | HTML strings |
| `test_l3.py`, `test_l4.py` | L3 (read a saved browser network log) and L4 (replay), plus the browser layers inside the triage | a fake driver and a saved log |
| `test_legal.py` | The legal gate: robots.txt parsing and rules | a fake session |
| `test_triage.py` | The whole triage, layer by layer | a fake session that answers by URL |
| `test_fetch_and_fixes.py` | Encoding, redirects, JSON URLs, attributes, script text | mixed |
| `test_realworld.py` | Bot-wall detection, retry, generated scripts (they are *executed*), feeds, batch mode, the command line | **real HTTP** to the local shop |
| `test_limits.py` | Clicks, login walls, field names, cents, terms: the "former limits" solved the legal way | real HTTP to the local shop |
| `test_real_redirects.py` | Real 302 redirects | real HTTP to the local shop |
| `test_ui.py` | The web interface (below) | the UI server on a free port |
| `test_benchmark.py` | Runs the offline benchmark and asserts all rows are right | fixtures |
| `test_demo_integration.py` | The real browser on the shop (below) | **opt-in** |

Three techniques you will see:

* **Fake session.** The tool takes a `session` argument (the thing that downloads). A test passes a fake one that answers from memory. No network, instant, fully controlled.
* **Local shop.** When a test needs *real* HTTP, it starts `demo/shop.py` on a free port.
* **Fixtures.** `@pytest.fixture` marks a setup function. With `scope="module"` it runs once per file.

#### `RUN_BROWSER_TESTS`: the opt-in switch

At the top of `tests/test_demo_integration.py`:

```python
pytestmark = pytest.mark.skipif(os.environ.get("RUN_BROWSER_TESTS") != "1", reason="set RUN_BROWSER_TESTS=1 (needs Chrome or Edge)")
```

* `pytestmark` applies a mark to *every* test of the file.
* `skipif(condition, reason=...)`: if the environment variable `RUN_BROWSER_TESTS` is not exactly `"1"`, all tests in the file are **skipped** (shown as `s`, not as failures).
* *Why opt-in:* these tests open a real Chrome or Edge, which is slow and does not exist on every machine. The default `python -m pytest` must work anywhere.

What they check:

```python
@pytest.mark.parametrize("path, layer", [("/p/static", "L1"), ("/p/embedded", "L2"), ("/p/hidden", "L3"),
                                         ("/p/browseronly", "L4"), ("/private/page", "refused")])
def test_each_page_lands_in_its_layer(base, path, layer):
    assert triage(base + path, "1499", use_browser=True).layer == layer
```

`parametrize` runs the same test five times (5 tests). Others check: the hidden API details (`endpoint` ends with `/api/product/42`, the only header needed is `X-Requested-With`, a speed-up above 1), a read-only click finds the price, **the Buy button and the navigating link are never clicked** (`shop.Handler.posts == []` and `/private/page` not in `shop.Handler.seen`), cents in a hidden API (`24.90` found as 2490), and `match="key"`.

#### `tests/test_ui.py` in detail

Setup (lines 18-33):

```python
@pytest.fixture(scope="module")
def base():
    server, url = ui.start(0)
    yield url
    server.shutdown()


def post(base, payload, headers=None):
    request = urllib.request.Request(base + "/run", json.dumps(payload).encode(), method="POST",
                                     headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(request) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)
```

* The `base` fixture starts the UI on a free port, `yield`s its address to the tests, and shuts it down after the last test. (`yield` marks the split between setup and cleanup.)
* `post()` sends a JSON POST to `/run` and returns `(status, body)`, also for errors (a 403 raises `HTTPError`, so it is caught and read).

The 12 tests:

| Test | What it proves |
|---|---|
| `test_ladder_states` | `ladder("L1")` is `ok, found, skip, skip, skip`; an unknown layer still gives 5 rows |
| `test_page_is_served` | `GET /` returns 200 and contains "Hidden API Finder" |
| `test_another_website_cannot_use_the_tool` | Wrong `Origin` = 403; wrong `Host` = 403; `text/plain` = 415 |
| `test_an_unexpected_error_gives_a_500_not_a_hanging_page` | A crash inside `triage` becomes a 500 with the message |
| `test_bad_inputs_are_refused_without_any_network` | `file:///etc/passwd` = 400; needle `"19"` = 400 "Bad needle" |
| `test_every_option_is_in_the_page_...` | The page has the controls (`id="clicks"`, `id="key"`, ...) and at least 12 uses of the local shop address (scenes and examples) |
| `test_options_are_passed_to_the_triage` | The options reach `triage` (see below) |
| `test_the_ladder_knows_every_verdict_...` | Every verdict the engine can produce has a row in `STATES` |
| `test_a_full_run_through_the_interface_with_the_local_shop` | Real runs: L1 with `span.price` in the code; `api_direct` with `release.tag_name`; terms `prohibits`; `login_wall` |
| `test_the_page_has_the_tour_the_lab_and_the_doors_option` | The page contains the tour, scoreboard, "no captcha solved", and at least ten scenes |
| `test_doors_option_reaches_the_triage_and_...` | `doors` reaches `triage` as `find_doors`, and the ladder gets a 6th step |
| `test_blocked_page_then_feed_through_the_interface` | `/p/blocked` with doors = `official_feed`, without = `blocked` |

The most instructive test uses **monkeypatch**:

```python
def test_options_are_passed_to_the_triage(monkeypatch):
    seen = {}

    def fake(url, needle, **kwargs):
        seen.update(kwargs)
        raise RuntimeError("stop here")
    monkeypatch.setattr(ui, "triage", fake)
    ui.run_triage({"url": "http://127.0.0.1:1/x", "needle": "tag_name", "match": "key", "terms": True,
                   "clicks": "#a\n\n  #b  \n#c\n#d\n#e\n#f\n#g"})
    assert seen["match"] == "key" and seen["check_terms"] is True and seen["use_browser"] is True
    assert seen["clicks"] == ["#a", "#b", "#c", "#d", "#e", "#f"]       # blank lines dropped, at most 6 lines
```

* `monkeypatch.setattr(ui, "triage", fake)` temporarily replaces `ui.triage` with a spy. The spy stores the arguments, then raises an error so nothing real runs (the UI turns it into a 500; the test ignores that).
* The test then checks the arguments: the click text was cleaned (7 non-empty lines cut to 6, spaces removed) and asking for clicks switched the browser on.

#### How to run and test it (PowerShell)

```powershell
python -m pytest -q                                   # everything offline: 229 passed, 10 skipped
python -m pytest -q tests/test_ui.py                  # one file
python -m pytest -q -k "origin or ladder"             # tests whose name contains these words
python -m pytest -q -x                                # stop at the first failure
```

The browser tests (needs Chrome or Edge):

```powershell
$env:RUN_BROWSER_TESTS = "1"
python -m pytest -q tests/test_demo_integration.py
Remove-Item Env:RUN_BROWSER_TESTS
```

Force a browser (this is what CI does):

```powershell
$env:APIFINDER_BROWSER = "edge"     # or "chrome"
```

#### Questions the professor may ask

* **How do you test without internet?** Fake sessions for logic; the local shop for real HTTP. Only the live campaign uses the internet, and it is a separate manual command.
* **What does `RUN_BROWSER_TESTS` do?** It switches on the 10 tests that drive a real browser. Without it they are skipped, so the normal test run is fast and works on any machine.
* **How do you test that the tool never clicks Buy?** The shop records every POST in `Handler.posts`. After the run the test asserts the list is empty, and that the forbidden link was not requested (`seen`).
* **What is monkeypatch?** A temporary replacement of a function inside one test; it is undone automatically afterwards.

### 4B. `benchmark/evaluate.py`: accuracy on saved pages

#### What this is for

A small "exam" for the tool. `truth.csv` lists saved HTML pages and the layer the tool *should* find. The script runs the triage on each and prints the accuracy. It uses no network.

#### Walk through

```python
class _FixtureSession:
    """Answers robots.txt with "allow all" and every page with its saved file. No network."""
    def get(self, url, timeout=None, headers=None, **kwargs):
        if url.endswith("/robots.txt"):
            return _Response(200, "User-agent: *\nAllow: /\n")
        return _Response(200, (HERE / "fixtures" / url.rsplit("/", 1)[1]).read_text(encoding="utf-8"))
```

* A fake download session. For `/robots.txt` it answers "everything allowed". For any other URL it takes the **last part of the address** (`url.rsplit("/", 1)[1]`, for example `visible_price.html`) and returns that file from `benchmark/fixtures/`. `_Response` is a tiny stand-in with `status_code` and `text`, like a real response.

```python
def evaluate() -> list[dict]:
    rows = []
    with open(HERE / "truth.csv", newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            verdict = triage(f"{BASE}/{row['file']}", row["needle"], _FixtureSession(), sleep=lambda s: None)
            rows.append({**row, "got": verdict.layer, "ok": verdict.layer == row["expected"]})
    return rows
```

For every row of `truth.csv` (`file, needle, expected`): call the real `triage` with the fake session. `sleep=lambda s: None` removes the polite pause (nothing real is contacted). Store `got` and whether it equals `expected`.

`main()` prints a table, `accuracy: 8/8 = 100%`, lists the differences with a `Counter`, and returns 0 if all rows are right, else 1 (so CI fails). The 8 rows include traps. `lookalike_trap.html` is `Was 14.99, now 14999 points, ref 21499, 1499.50 cm`: the digits 1499 never appear as a real value, so the right answer is **not** to claim a match (expected `L3_L4`). `cents_trap.html` stores `{"price": 2490}` while we search `24.90`: the tool must understand whole cents (expected `L2`). `js_shell.html` is an empty `<div id="root">` filled by a script: the value is not in the HTML (expected `L3_L4`: a browser is needed).

#### How to run and test it

```powershell
python -m benchmark.evaluate
$LASTEXITCODE          # 0 = all right
```

#### Questions the professor may ask

* **What is a "trap" row?** A page where a careless tool would give a wrong answer, for example `14999` or `1499.50` next to a search for `1499`. The tool must refuse to claim a match rather than guess.
* **Why does CI run this and the tests?** The tests check code behaviour; the benchmark checks the *overall accuracy* on realistic pages. Both must stay green.

### 4C. `benchmark/live_test.py`: the live campaign (184 URLs)

#### What this is for

The offline tests use pages we wrote ourselves. The live campaign proves the tool also behaves on **real websites**: practice sandboxes, public APIs, and big commercial sites (where the correct result is usually "refused" or "blocked"). It writes a report you can show.

#### Walk through

**The input file `benchmark/live_sites.csv`** has the columns `id,url,needle,browser,expected,note,match,click,terms,doors`:

```text
id,url,needle,browser,expected,note,match,click,terms,doors
1,http://books.toscrape.com/,£51.77,0,L1,scraping sandbox; pound sign (encoding),,,,
7,http://quotes.toscrape.com/js/,process of our thinking,0,L2,data in a script variable,,,,
9,http://quotes.toscrape.com/scroll,process of our thinking,1,L3,infinite scroll = hidden API,,,,
10,https://quotes.toscrape.com/api/quotes?page=1,process of our thinking,0,api_direct,the API URL itself,,,,
```

* `browser` is `1` when the row needs the browser. `expected` is the layer; several are joined with `|` ("any of these is fine"), and `?` means unknown: it is shown but **not scored**. `match`, `click`, `terms`, `doors` switch on the same options as the interface.

**Constants and helpers (lines 20-42):**

```python
PAUSE_BETWEEN_SITES = 3
SESSION = make_session()          # shared: the robots.txt of a site is read once per run
```

```python
def run_generated_code(code: str, needle: str, match: str = "value") -> str:
    """Run the script the tool produced (one more polite request) and check that it really prints the value."""
    time.sleep(2)
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            exec(compile(code, "<generated>", "exec"), {"__name__": "generated"})
    except Exception as error:
        return f"FAIL {type(error).__name__}"
    printed = out.getvalue()
    if match == "key":                                           # the script prints the VALUE stored under the field name
        return "ok" if printed.strip() else "FAIL no value"
    return "ok" if Needle(needle).search(printed) else "FAIL no value"
```

This is a second test on top of the first: the tool does not only *say* where the value is, it also **writes a ready-to-run Python script**. Here the script is actually run (`exec`), its printed output is captured (`redirect_stdout` into a `StringIO` text buffer), and we check that the value is in it. Results: `ok`, `FAIL <ErrorName>` or `FAIL no value`. A pause of 2 s keeps it polite. (Running generated code is fine here because it is the tool's own output in a controlled test.)

**`run_one()` (lines 45-67):**

```python
verdict = triage(row["url"], row["needle"], session=SESSION, use_browser=row["browser"] == "1",
                 match=(row.get("match") or "value"), clicks=clicks, check_terms=(row.get("terms") or "") == "1",
                 find_doors=(row.get("doors") or "") == "1")
...
except ValueError as error:                                 # a needle the tool refuses is a bad row, not a bug
    got, requests_used, detail, extra = "BADROW", 0, str(error)[:110], ""
except Exception as error:                                  # a crash is a bug in the tool: record it
    got, requests_used, detail, extra = "CRASH", 0, f"{type(error).__name__}: {error}"[:110], ""
expected = row["expected"]
ok = None if expected == "?" else got in expected.split("|")
```

* Each row runs the **full triage** (robots gate, honest User-Agent, pauses).
* A refused needle is a `BADROW` (a mistake in the CSV). Any other exception is a `CRASH` (a bug in the tool). Neither stops the campaign.
* `ok` is `None` (not scored) when expected is `?`; otherwise it is true when the result is one of the accepted layers.

**The report writer** `write_markdown` makes the header (counts, "By kind": practice sandboxes versus real production sites, and how many ended as refused / blocked / login wall) and one table row per URL. `is_sandbox()` decides the kind by checking the host against `SANDBOX_HOSTS` (toscrape.com, httpbin.org, ...). `cell()` protects the table by escaping `|`.

**`main()`:** options `--only 1,5,9` (just those ids), `--skip-browser`, `--no-code` (do not run the generated scripts), `--csv`, `--out`. It loops over rows, prints one line each, and sleeps `PAUSE_BETWEEN_SITES` (3 s) between sites. It writes the Markdown report and prints a summary. It always returns 0: it is a *report*, not a pass/fail test.

#### How to read `live_results`

There are two report files because the campaign grew in rounds: `benchmark/live_results.md` (URLs 1-124) and `benchmark/live_results_v0.3.md` (URLs 125-184). Together: **184 URLs**.

Columns: `# | URL | needle | expected | got | ok | code | req | s | detail`.

| Column | Meaning |
|---|---|
| `#` | Row id in `live_sites.csv` |
| `expected` | What we predicted (`a|b` = either is fine, `?` = not scored) |
| `got` | What the tool returned (`L1`, `L2`, `L3`, `api_direct`, `refused`, `blocked`, `official_feed`, `error`, `not_found`...) |
| `ok` | `yes` = got is one of the expected; `**NO**` = different; `?` = not scored |
| `code` | `ok` = the generated script ran and printed the value; `FAIL ...` = it did not; `-` = no script for this layer |
| `req` | HTTP requests used (a browser page load counts as 1) |
| `s` | Seconds the row took |
| `detail` | Evidence (CSS selector, JSON path, "Stopped: disallowed by robots.txt.", ...) |

Real rows:

```text
| 17 | https://webscraper.io/test-sites/scroll/x | Computers | refused | refused | yes | - | 1 | 0 | Stopped: disallowed by robots.txt. |
| 15 | https://www.scrapethissite.com/pages/ajax-javascript/ | Spotlight | ? | not_found | ? | - | 3 | 28 | 4 API call(s) recorded in edge, none contains the value. |
```

* Row 17: expected `refused`, got `refused`, `yes`, **1 request** (only robots.txt was fetched) and 0 s. **A refusal is a success**: the gate worked.
* Row 15: expected `?`, so it is not scored (at that time a known limit: it needs a click on a year).

**What the numbers say** (counted from the two files):

* **184 URLs**; **127 scored, all as expected (0 different)**; 57 shown but not scored (`?`: exploratory production sites with no single right answer).
* **412 HTTP requests** in total.
* Outcomes: L1 91, refused 38, api_direct 28, error 8, blocked 6, L3 4, not_found 4, L2 3, L3_L4 1, official_feed 1.
* **Generated scripts: 124 ran `ok`, 0 failed** (the other 60 rows have no script).
* The first file's header says 124 URLs and 115 scored; the second file's header text is an older snapshot ("55 URLs, 7 scored"): rows 180-184 (the official-door scenes: NYTimes, Google, lobste.rs, Le Monde, BBC) were added afterwards, so its table has 60 rows. If you quote totals, use 184 and 127.
* Cosmetic detail: in the `expected` column the `|` separating alternatives (`L1|official_feed`) is not escaped, so a Markdown viewer may shift the columns of those rows. Read it as "any of these".

#### How to run and test it (PowerShell)

**Warning:** without `--out` the script overwrites `benchmark/live_results.md`. For a try-out always give another output file, and only a few polite rows:

```powershell
python -m benchmark.live_test --only 1,2,3 --no-code --out "$env:TEMP\live_try.md"
Get-Content "$env:TEMP\live_try.md"
```

With the browser rows skipped:

```powershell
python -m benchmark.live_test --only 1,4,13,17,21 --skip-browser --out "$env:TEMP\live_try.md"
```

The full campaign (184 sites, 412 real requests; the reports add up to about 23 minutes of row time, plus 3 seconds of pause between sites) should be run rarely. Read `docs/TESTING_REAL_WEBSITES.md` first.

#### Questions the professor may ask

* **Is it ethical to run 184 sites?** One URL per run, a 3-second pause between sites, the shared session reads each site's robots.txt once, and big commercial sites are in the list *only* to prove the gate refuses them (1 request). The tool never loops over one site.
* **What does "127 as expected" mean?** Of the 184 rows, 127 had a prediction; for all of them the tool's answer was one of the accepted ones. The other 57 were just observed.
* **Why are refusals counted as good?** The goal of the tool is to find the cheapest *legal* way. When robots.txt says no, stopping is the correct answer, and it costs one request.
* **What is the `code` column?** A second proof: the script the tool generates really runs and prints the value.

---

## 5. Docker: `Dockerfile`, `docker-compose.yml`, `.dockerignore`

### 5.1 What this is for

Docker packs the tool, the demo shop, the interface and a Chromium browser into one **image**. Anyone can then start it with one command, on any computer, without installing Python or Chrome. A **container** is a running copy of the image: an isolated mini-environment. The `Dockerfile` is the recipe. `docker-compose.yml` is a short file that stores the run options.

### 5.2 Walk through the code

#### `Dockerfile` (24 lines)

```dockerfile
# Hidden API Finder in a container: the web interface, the demo shop and a headless Chromium for layer 3.
FROM python:3.12-slim
```

* `FROM` chooses the starting image: Linux (Debian) with Python 3.12 installed. `slim` means a reduced version, smaller to download.

```dockerfile
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    UI_BIND=0.0.0.0 UI_NO_BROWSER=1 APIFINDER_NO_SANDBOX=1
```

`ENV` sets environment variables inside the container (the `\` continues the line).

| Variable | Why |
|---|---|
| `PYTHONUNBUFFERED=1` | Python prints at once instead of keeping text in a buffer, so `docker logs` shows messages right away. |
| `PIP_NO_CACHE_DIR=1` | `pip` does not keep downloaded files: smaller image. |
| `UI_BIND=0.0.0.0` | The interface listens on **all** network addresses *inside* the container (read by `demo/ui.py`). See 5.3. |
| `UI_NO_BROWSER=1` | Do not call `webbrowser.open`: a container has no screen. |
| `APIFINDER_NO_SANDBOX=1` | Chromium is started with `--no-sandbox` (read by `finder/l3_network.py`). See 5.3. |

```dockerfile
# Chromium + its driver (layers 3 and 4 need a real browser, the rest does not)
RUN apt-get update \
 && apt-get install -y --no-install-recommends chromium chromium-driver fonts-liberation \
 && rm -rf /var/lib/apt/lists/*
```

* `RUN` executes a command while building. `apt-get` is Debian's package installer.
* `chromium` is the browser; `chromium-driver` is the program (chromedriver) Selenium uses to remote-control it; `fonts-liberation` are basic fonts so pages draw text normally.
* `--no-install-recommends` skips optional extras: smaller image. `rm -rf /var/lib/apt/lists/*` deletes the package lists afterwards, also to keep the image small. It is done in the *same* `RUN` so the deleted files never enter the image.
* This slow step is placed **before** the code is copied: Docker caches each step, so changing your Python code does not reinstall Chromium.
* **Why Chromium at all?** Layers 0-2 only need `requests`. Layers 3 and 4 need a *real browser* to watch the network traffic and to run JavaScript. The tool looks for it with `shutil.which("chromium")` among others.

```dockerfile
WORKDIR /app
COPY pyproject.toml requirements.txt README.md ./
COPY finder ./finder
COPY demo ./demo
RUN pip install .
```

* `WORKDIR /app` makes `/app` the working folder.
* `COPY` copies files from your project into the image: the package description (`README.md` is needed because `pyproject.toml` says `readme = "README.md"`), the engine `finder/` and the `demo/` folder. Tests, benchmark and docs are **not** copied (and are also blocked by `.dockerignore`).
* `pip install .` installs the tool and its dependencies (`requests`, `beautifulsoup4`, `lxml`, `selenium`) and creates the `apifinder` command. `pyproject.toml` lists `packages = ["finder"]`, so `demo` is *not* installed as a package; it works because the program runs from `/app`, where the `demo` folder is.

```dockerfile
# not root: a browser should not run as root, and the tool never needs it
RUN useradd --create-home finder
USER finder
```

* `useradd` creates a normal user named `finder`. `USER finder` makes all later commands and the container itself run as that user.
* **Why non-root:** root inside a container has too much power. If a malicious page ever exploited the browser, the damage would be limited to an ordinary user. A browser should not run as root; the tool does not need root.

```dockerfile
EXPOSE 8900
# The interface (8900) and the demo shop (8800) both start here. Use the CLI with: docker run --rm IMAGE apifinder URL --needle VALUE
CMD ["python", "-m", "demo.ui"]
```

* `EXPOSE 8900` is only a **note** saying the program uses port 8900. It does not open anything.
* `CMD` is the default command when the container starts: `python -m demo.ui`, which starts the shop (8800) and the interface (8900). You can replace it: `docker run --rm IMAGE apifinder URL --needle VALUE` runs the command-line tool once.

#### `docker-compose.yml` (9 lines)

```yaml
# docker compose up --build     then open http://127.0.0.1:8900
# Published on 127.0.0.1 only: the interface is not reachable from other machines.
services:
  finder:
    build: .
    ports:
      - "127.0.0.1:8900:8900"
    shm_size: "512m"          # Chromium needs more than the default 64 MB of shared memory
    restart: "no"
```

* `services:` lists the containers. Here one, called `finder`.
* `build: .` means "build the image from the Dockerfile in this folder".
* `ports: "127.0.0.1:8900:8900"` has the form `host address : host port : container port`. Traffic that arrives at *your computer's* `127.0.0.1:8900` is sent to port 8900 inside the container.
* `shm_size: "512m"` gives the container 512 MB of shared memory (`/dev/shm`). Docker's default is only 64 MB, and Chromium uses shared memory for its tabs, so with 64 MB it crashes on heavy pages. (`finder/l3_network.py` also adds the Chrome flag `--disable-dev-shm-usage`: two safeguards for the same problem.)
* `restart: "no"` means "do not restart automatically". The quotes matter: in YAML a bare `no` would be read as the boolean `false`.

#### `.dockerignore` (10 lines)

```text
.venv
.git
__pycache__
*.pyc
.pytest_cache
api_finder.egg-info
tests
benchmark
docs
.env
```

Files listed here are **not sent to Docker** when it builds. This keeps the build fast and small, and makes sure secrets (`.env`) and history (`.git`) never end up in an image, even by mistake.

### 5.3 The three "why" questions

**Why `127.0.0.1` in the port mapping?** The interface can make the machine fetch any URL, so it must not be reachable from the network. `127.0.0.1:8900:8900` publishes the port **only on the host's loopback**. Without the `127.0.0.1:` prefix, Docker would publish on all interfaces (`0.0.0.0`) and anyone on your Wi-Fi could reach it.

**Why `UI_BIND=0.0.0.0` inside, if the goal is to be private?** Docker forwards the published port to the container's *own* network address, not to the container's loopback. A server listening only on `127.0.0.1` *inside* the container would not receive it. So inside we listen on everything (`0.0.0.0`), and the privacy is enforced at the **door**, the port mapping. The shop (`shop.py`) keeps its hard-coded `127.0.0.1`: it is only used from inside the container, so only port 8900 needs to be published.

A consequence (by reading the code): the Host check in `ui.py` accepts `127.0.0.1:<port>` where `<port>` is the port the server listens on (8900). That is why the mapping uses the *same* number on both sides. If you mapped `9000:8900`, the browser would send `Host: 127.0.0.1:9000` and `/run` would answer 403.

**Why `APIFINDER_NO_SANDBOX=1`?** Chromium normally protects itself with a built-in *sandbox* (an isolation layer around web pages). In a container that sandbox often cannot be created, and Chromium refuses to start (it also refuses to start as root without the flag). The code in `finder/l3_network.py`:

```python
    if (hasattr(os, "geteuid") and os.geteuid() == 0) or os.environ.get("APIFINDER_NO_SANDBOX"):
        # Chrome refuses to start as root without this; in Docker the container itself is the sandbox (set in the Dockerfile)
        options.add_argument("--no-sandbox")
```

adds `--no-sandbox` only if the process is root **or** the variable is set. The Dockerfile sets it, so it exists *only inside Docker*; on your own Windows machine the sandbox stays on. The container (non-root user, isolated file system) plays the role of the sandbox. The Git history shows how this was found: three commits that print why the CI container check failed, then `77d8308 Docker: Chromium needs --no-sandbox inside a container (APIFINDER_NO_SANDBOX)`.

### 5.4 How to run and test it (PowerShell)

Start Docker Desktop first. Then:

```powershell
docker --version
docker compose up --build
```

Open `http://127.0.0.1:8900`. Stop with Ctrl+C, then `docker compose down`.

Step by step, as the CI does:

```powershell
docker build -t apifinder .
docker run -d --name finder -p 127.0.0.1:8900:8900 --shm-size=512m apifinder
docker ps                                   # shows 127.0.0.1:8900->8900/tcp
curl.exe -s http://127.0.0.1:8900/version
docker exec finder whoami                   # prints: finder   (not root)
docker exec finder printenv UI_BIND         # prints: 0.0.0.0
docker logs finder
docker rm -f finder
```

The command-line tool inside a container (no web interface):

```powershell
docker run --rm apifinder apifinder --version
docker run --rm apifinder apifinder http://books.toscrape.com/ --needle 51.77
```

### 5.5 Questions the professor may ask

* **Why do you need Docker?** Reproducibility: it runs the same everywhere with Chromium included, and CI proves it. Also isolation: the browser runs as a non-root user in a sealed container.
* **What is the difference between an image and a container?** The image is the frozen template (built once from the Dockerfile). A container is a running instance of it. You can start many containers from one image.
* **Why a non-root user?** Least privilege: if the browser were exploited, the attacker would be an ordinary user inside a sealed container, not root.
* **Is `--no-sandbox` dangerous?** It removes Chromium's own isolation, so it is used only inside the container, where the container is the isolation. The tool only visits URLs the user typed, after the robots.txt gate, headless and with images off.

---

## 6. The GitHub Actions workflow: `.github/workflows/tests.yml`

### 6.1 What this is for

**CI** (Continuous Integration) is a robot that, after every push to GitHub, builds the project on clean machines and runs the tests. If something fails, the commit gets a red cross. This file tells GitHub Actions what to do. It has **three jobs**: `pytest`, `real-browsers` and `docker`. Jobs run in parallel, each on a fresh virtual machine ("runner").

### 6.2 Walk through the code

**The trigger (lines 1-6):**

```yaml
name: tests

on:
  push:
    branches: [main]
  pull_request:
```

The workflow is called `tests`. It runs on every push to `main` and on every pull request (a proposed change).

#### Job 1: `pytest` (lines 9-26)

```yaml
  pytest:
    # Fast, offline tests on Linux and Windows.
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-latest, windows-latest]
    runs-on: ${{ matrix.os }}
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
          cache: pip
      - run: pip install -r requirements.txt
      - run: pip install -e .
      - run: apifinder --version
      - run: python -m pytest -q
      - run: python -m benchmark.evaluate
```

* `strategy.matrix.os` makes **two copies** of the job: Ubuntu Linux and Windows. The tool must work on both (the project is developed on Windows, and Docker is Linux).
* `fail-fast: false`: if one copy fails, the other still finishes, so you see the whole picture.
* `runs-on: ${{ matrix.os }}`: the machine type comes from the matrix.
* Steps, in order:
  1. `actions/checkout@v4`: download the repository code onto the runner.
  2. `actions/setup-python@v5`: install Python 3.12. `cache: pip` saves the downloaded packages between runs, so later runs are faster.
  3. `pip install -r requirements.txt`: install the libraries (requests, beautifulsoup4, lxml, selenium, pytest).
  4. `pip install -e .`: install the project itself in "editable" mode. This also creates the `apifinder` command.
  5. `apifinder --version`: a smoke test that the installed command really starts.
  6. `python -m pytest -q`: all the offline tests (browser tests are skipped because `RUN_BROWSER_TESTS` is not set).
  7. `python -m benchmark.evaluate`: the accuracy benchmark. It exits with code 1 if any row is wrong, which fails the job.

#### Job 2: `real-browsers` (lines 28-50)

```yaml
  real-browsers:
    # The same real-browser tests (hidden API, clicks, cents) with each browser that is on the runner:
    # Chrome on Linux, Chrome and Edge on Windows. This is the evidence that the tool does not only work with Edge.
    strategy:
      fail-fast: false
      matrix:
        include:
          - {os: ubuntu-latest, browser: chrome}
          - {os: windows-latest, browser: chrome}
          - {os: windows-latest, browser: edge}
    runs-on: ${{ matrix.os }}
```

`include` lists the exact combinations, so there are **3 copies**: Linux + Chrome, Windows + Chrome, Windows + Edge. GitHub runners come with these browsers installed.

```yaml
      - run: python -m pytest -q tests/test_demo_integration.py
        env:
          RUN_BROWSER_TESTS: "1"
          APIFINDER_BROWSER: ${{ matrix.browser }}
```

(The checkout, Python and pip steps are the same as in job 1.) Here only the real-browser file is run. `env:` sets two environment variables **for this step**: `RUN_BROWSER_TESTS=1` switches the tests on, and `APIFINDER_BROWSER` is read by `make_driver` in `finder/l3_network.py` to **force** Chrome or Edge. The point, as the comment says, is the evidence that the tool is not tied to one browser.

#### Job 3: `docker` (lines 52-71)

```yaml
  docker:
    # The container builds, starts, serves the interface, and the tool runs inside it (including its Chromium).
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: docker build -t apifinder .
      - run: docker run -d --name finder -p 127.0.0.1:8900:8900 --shm-size=512m apifinder
```

Only Linux (Docker is preinstalled on it). It builds the image and starts the container exactly like your own commands: `-d` detached (in the background), `--name finder`, the port bound to `127.0.0.1`, 512 MB shared memory.

```yaml
      - run: |
          for i in $(seq 1 20); do curl -fs http://127.0.0.1:8900/version && break; sleep 1; done
          curl -fs http://127.0.0.1:8900/ | grep -q "Hidden API"
```

* The `for` loop **waits for the server**: up to 20 tries, one per second. `curl -fs` is silent (`-s`) and fails on HTTP errors (`-f`). As soon as `/version` answers, `&& break` leaves the loop.
* The next line downloads the main page and `grep -q "Hidden API"` checks the page contains that text. If the server never came up, this line fails and so does the job.

```yaml
      - name: CLI inside the container, local demo shop, hidden API with the container browser
        run: |
          docker exec finder python -c "
          import json, urllib.request
          from demo import shop
          srv, base = shop.start(0)
          from finder.triage import triage
          v = triage(base + '/p/hidden', '1499', use_browser=True)
          import dataclasses; print({k: x for k, x in dataclasses.asdict(v).items() if k not in ('python_code', 'ladder', 'doors')})
          assert v.layer == 'L3', v.layer
          "
```

* `docker exec finder python -c "..."` runs a short Python program **inside the running container**. (In a YAML `|` block the common indentation is removed, so the Python lines start at the left edge.)
* It starts the demo shop on a free port, then calls the real `triage` on `/p/hidden` with `use_browser=True`. That makes the **container's Chromium** open the page, watch the network log, and find the hidden API.
* It prints the verdict (without the long fields, to keep the log readable) and `assert v.layer == 'L3', v.layer` fails the job if the result is not L3. This is the proof that the whole chain works in the container: Python, Selenium, chromedriver, Chromium with `--no-sandbox`, the non-root user.

Per push this makes **6 runner jobs**: 2 (pytest) + 3 (real-browsers) + 1 (docker).

### 6.3 How to run and test it

The workflow runs on GitHub, but you can see it and reproduce each part.

See the results (needs the GitHub CLI `gh`):

```powershell
gh run list --limit 5
gh run view --log-failed
```

Or open the **Actions** tab of the repository on GitHub.

Reproduce each job locally:

```powershell
# job 1
pip install -r requirements.txt
pip install -e .
apifinder --version
python -m pytest -q
python -m benchmark.evaluate

# job 2 (your own browser)
$env:RUN_BROWSER_TESTS = "1"; $env:APIFINDER_BROWSER = "chrome"
python -m pytest -q tests/test_demo_integration.py
Remove-Item Env:RUN_BROWSER_TESTS, Env:APIFINDER_BROWSER

# job 3: the docker commands of section 5.4
```

### 6.4 Questions the professor may ask

* **What does the CI prove that your own machine does not?** That the project works on a *clean* machine, on Linux and Windows, with Chrome and Edge, and in a container. "It works on my computer" is not enough.
* **What is a matrix?** A way to run the same job with several settings. Here operating system (2 for the tests) and browser (3 combinations).
* **What does `fail-fast: false` do?** One failing combination does not cancel the others, so you see every result.
* **How do you know the container really works?** The last job runs the tool *inside* it against the local shop and asserts it finds the hidden API (L3). That requires Chromium to start in the container.

---

## 7. One-page summary to memorise

* **Shop (`shop.py`)**: a fake local shop with one product shown five ways (L1, L2, L3, L4, refused), plus a bot wall, a click page, terms pages, an RSS feed. It records every path (`seen`) and every POST (`posts`). The hidden API needs `X-Requested-With: fetch`.
* **Server (`ui.py`)**: `/` page, `/version`, `POST /run`. Guards: Host, Origin, JSON only. One run at a time (lock). Listens on 127.0.0.1 (0.0.0.0 only in Docker). `ladder()` turns a verdict into five (or six) coloured steps.
* **Page (`page.html`)**: six rules, three tabs, ten scenes, 26 examples, `run()` posts to `/run`, `show()` draws banner, ladder, tiles, receipt chips and copy buttons. Text is written with `textContent`. Keys: right, left, R.
* **Tests**: 244 collected (234 pass, 10 browser tests skipped unless `RUN_BROWSER_TESTS=1`); benchmark 8/8; live campaign 184 URLs, 127 scored, all as expected, 412 requests, 124 generated scripts ran fine.
* **Docker**: Python 3.12 slim + Chromium, non-root user `finder`, port mapped only on `127.0.0.1`, `shm_size` 512 MB, `UI_BIND=0.0.0.0` inside, `APIFINDER_NO_SANDBOX=1`.
* **CI**: 3 jobs (offline tests on Linux and Windows; real browsers Chrome and Edge; Docker build, start, and a real L3 run inside the container).
