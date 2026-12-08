"""Layer 3: open the page in a real browser, record the calls it makes (Chrome DevTools Protocol), and find the
one whose ANSWER contains the needle. That call is the hidden API: layer 4 then replays it without a browser.

Chrome and Edge are both Chromium: same protocol, same code. The browser is heavy for the site too, so: honest
User-Agent, images blocked, one page load, an explicit wait (no fixed sleep), `driver.quit()` in a finally.
We never hide that the browser is automated.
"""
import base64
import json
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import blocks, config
from .l2_embedded import find_in_json
from .needle import Needle

API_TYPES = {"XHR", "Fetch"}
MAX_BODY = 2_000_000                     # bytes: a bigger answer is not a product API


@dataclass
class Candidate:
    url: str
    method: str
    status: int
    mime: str
    request_id: str = ""
    request_headers: dict = field(default_factory=dict)
    post_data: str | None = None
    body_has_needle: bool = False
    json_paths: list[str] = field(default_factory=list)


@dataclass
class CaptureResult:
    candidates: list[Candidate] = field(default_factory=list)
    needle_in_rendered: bool = False
    seconds: float = 0.0
    browser: str = ""
    error: str | None = None
    blocked: str | None = None          # the rendered page is a bot-protection page (name of the protection)


# ---------- pure functions (tested offline) ----------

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


def analyze_body(candidate: Candidate, body: str, needle: Needle) -> None:
    """Does the answer contain the needle? If it is JSON, where (JSON path)?"""
    try:
        data = json.loads(body)
    except ValueError:
        candidate.body_has_needle = bool(needle.search(body))
        return
    hits = find_in_json(data, needle)
    candidate.json_paths = [hit.path for hit in hits]
    candidate.body_has_needle = bool(hits)


def rank(candidates: list[Candidate]) -> list[Candidate]:
    """Best first: contains the needle, then GET (replayable), then JSON, then the shortest URL."""
    return sorted(candidates, key=lambda c: (not c.body_has_needle, c.method != "GET",
                                             "json" not in c.mime.lower(), len(c.url)))


# ---------- the browser part ----------

def find_browser() -> str | None:
    """'chrome' or 'edge', whichever is installed (Chrome first)."""
    local = Path.home() / "AppData" / "Local"
    chrome = [shutil.which("chrome"), shutil.which("google-chrome"), shutil.which("chromium"),
              r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
              str(local / "Google" / "Chrome" / "Application" / "chrome.exe")]
    edge = [shutil.which("msedge"), r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"]
    if any(p and Path(p).exists() for p in chrome):
        return "chrome"
    if any(p and Path(p).exists() for p in edge):
        return "edge"
    return None


def make_driver(browser: str = "auto", headless: bool = True):
    from selenium import webdriver                      # imported here: layers 0-2 work without Selenium
    name = find_browser() if browser == "auto" else browser
    if name is None:
        raise RuntimeError("no Chrome or Edge found")
    options = webdriver.EdgeOptions() if name == "edge" else webdriver.ChromeOptions()
    if headless:
        options.add_argument("--headless=new")
    options.add_argument(f"--user-agent={config.USER_AGENT}")       # honest, in the browser too
    options.add_argument("--blink-settings=imagesEnabled=false")    # a browser is heavy: no images
    options.add_argument("--disable-gpu")
    options.page_load_strategy = "eager"                            # we wait for the value ourselves: do not wait for ads
    for key in ("goog:loggingPrefs", "ms:loggingPrefs"):
        options.set_capability(key, {"performance": "ALL"})
    driver = webdriver.Edge(options=options) if name == "edge" else webdriver.Chrome(options=options)
    driver.set_page_load_timeout(config.TIMEOUT)
    driver._finder_browser = name
    return driver


def _fetch_body(driver, request_id: str) -> str | None:
    try:
        result = driver.execute_cdp_cmd("Network.getResponseBody", {"requestId": request_id})
    except Exception:                                    # body evicted or not available
        return None
    body = result.get("body", "")
    if result.get("base64Encoded"):
        body = base64.b64decode(body).decode("utf-8", "replace")
    return body if len(body) <= MAX_BODY else None


def capture(url: str, needle: Needle, browser: str = "auto", headless: bool = True, wait_seconds: float = 15,
            driver_factory=None, sleep=time.sleep) -> CaptureResult:
    """Load `url` once, wait until the needle is visible, return the calls ranked (needle-bearing first)."""
    started = time.perf_counter()
    result = CaptureResult()
    driver = None
    try:
        driver = (driver_factory or (lambda: make_driver(browser, headless)))()
        result.browser = getattr(driver, "_finder_browser", "browser")
        driver.get(url)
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
        for candidate in candidates:
            body = _fetch_body(driver, candidate.request_id)
            if body is not None:
                analyze_body(candidate, body, needle)
        result.candidates = rank(candidates)
    except Exception as error:
        result.error = f"{type(error).__name__}: {str(error).splitlines()[0] if str(error) else ''}".strip()
    finally:
        if driver is not None:
            try:
                driver.quit()
            except Exception:
                pass
        result.seconds = time.perf_counter() - started
    return result
