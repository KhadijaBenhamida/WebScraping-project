"""Layer 3: open the page in a real browser, record the calls it makes (Chrome DevTools Protocol), and find the
one whose ANSWER contains the needle. That call is the hidden API: layer 4 then replays it without a browser.

Chrome and Edge are both Chromium: same protocol, same code. The browser is heavy for the site too, so: honest
User-Agent, images blocked, one page load, an explicit wait (no fixed sleep), `driver.quit()` in a finally.
We never hide that the browser is automated.
"""
import base64
import json
import os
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
    approx: str = ""                     # "cents" / "key": matched, but not as an exact value


@dataclass
class CaptureResult:
    candidates: list[Candidate] = field(default_factory=list)
    needle_in_rendered: bool = False
    seconds: float = 0.0
    browser: str = ""
    error: str | None = None
    blocked: str | None = None          # the rendered page is a bot-protection page (name of the protection)
    clicked: list[str] = field(default_factory=list)       # selectors that were really clicked
    click_notes: list[str] = field(default_factory=list)   # selectors refused (and why) or not found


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


def analyze_body(candidate: Candidate, body: str, needle: Needle, mode: str = "value") -> None:
    """Does the answer contain the needle? If it is JSON, where (JSON path)? Falls back to cents for a decimal price."""
    try:
        data = json.loads(body)
    except ValueError:
        candidate.body_has_needle = mode == "value" and bool(needle.search(body))
        return
    hits = find_in_json(data, needle, mode=mode)
    if not hits and mode == "value":
        hits = find_in_json(data, needle, mode="cents")          # 24.90 stored as 2490
    candidate.json_paths = [hit.path for hit in hits]
    candidate.approx = hits[0].approx if hits else ""
    candidate.body_has_needle = bool(hits)


def rank(candidates: list[Candidate]) -> list[Candidate]:
    """Best first: contains the needle, then GET (replayable), then JSON, then the shortest URL."""
    return sorted(candidates, key=lambda c: (not c.body_has_needle, bool(c.approx), c.method != "GET",
                                             "json" not in c.mime.lower(), len(c.url)))


# ---------- safe clicks: a person opens a tab or "show more"; the tool never buys, logs in or submits ----------

MAX_CLICKS = 3
_RISKY_WORDS = (
    "buy", "purchase", "order", "checkout", "check out", "pay", "cart", "basket", "bag", "delete", "remove", "cancel",
    "unsubscribe", "subscribe", "sign in", "signin", "sign up", "signup", "log in", "login", "logout", "log out",
    "register", "submit", "send", "confirm", "reserve", "book now", "donate", "vote", "follow", "post", "publish",
    "upload", "download", "install", "password", "accept all", "wishlist", "like",
    "acheter", "commander", "payer", "panier", "supprimer", "annuler", "valider", "connexion", "se connecter",
    "inscri", "envoyer", "r\u00e9server", "reserver", "t\u00e9l\u00e9charger", "telecharger", "abonner",
)
_SAFE_TAGS = {"a", "button", "div", "span", "li", "summary", "label", "details", "p", "h1", "h2", "h3", "h4", "td", "tr",
              "th", "img", "section", "article", "ul"}
_INFO_JS = """
const el = document.querySelector(arguments[0]); if (!el) return null;
const form = el.closest('form'); const r = el.getBoundingClientRect();
const label = [el.getAttribute('aria-label'), el.getAttribute('title'), el.id, el.getAttribute('name'),
               (el.className && el.className.toString()) || ''].filter(Boolean).join(' ');
return {tag: el.tagName.toLowerCase(), type: (el.getAttribute('type') || '').toLowerCase(),
        text: (el.innerText || el.value || '').slice(0, 80), label: label.slice(0, 160),
        href: el.getAttribute('href'), inForm: !!form, role: (el.getAttribute('role') || '').toLowerCase(),
        visible: r.width > 0 && r.height > 0};
"""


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


def _do_clicks(driver, selectors, result, sleep) -> None:
    """Click at most MAX_CLICKS elements; looks at 2x as many selectors so a refused one does not use up a click."""
    for selector in (selectors or [])[:MAX_CLICKS * 2]:
        if len(result.clicked) >= MAX_CLICKS:
            break
        info = driver.execute_script(_INFO_JS, selector)
        reason = click_refusal(info)
        if reason:
            result.click_notes.append(f"{selector}: not clicked, {reason}")
            continue
        driver.execute_script("document.querySelector(arguments[0]).click()", selector)
        result.clicked.append(selector)
        sleep(1.5)                                       # let the page ask its API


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
    if browser == "auto":                               # APIFINDER_BROWSER=chrome|edge forces a choice (used by the CI)
        browser = os.environ.get("APIFINDER_BROWSER", "auto")
    name = find_browser() if browser == "auto" else browser
    if name is None:
        raise RuntimeError("no Chrome or Edge found")
    options = webdriver.EdgeOptions() if name == "edge" else webdriver.ChromeOptions()
    if headless:
        options.add_argument("--headless=new")
    options.add_argument(f"--user-agent={config.USER_AGENT}")       # honest, in the browser too
    options.add_argument("--blink-settings=imagesEnabled=false")    # a browser is heavy: no images
    options.add_argument("--disable-gpu")
    options.add_argument("--disable-dev-shm-usage")                 # small /dev/shm in containers and CI
    if (hasattr(os, "geteuid") and os.geteuid() == 0) or os.environ.get("APIFINDER_NO_SANDBOX"):
        # Chrome refuses to start as root without this; in Docker the container itself is the sandbox (set in the Dockerfile)
        options.add_argument("--no-sandbox")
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
            driver_factory=None, sleep=time.sleep, mode: str = "value",
            clicks: list[str] | None = None) -> CaptureResult:
    """Load `url` once, wait until the needle is visible, return the calls ranked (needle-bearing first)."""
    started = time.perf_counter()
    result = CaptureResult()
    driver = None
    try:
        driver = (driver_factory or (lambda: make_driver(browser, headless)))()
        result.browser = getattr(driver, "_finder_browser", "browser")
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
        for candidate in candidates:
            body = _fetch_body(driver, candidate.request_id)
            if body is not None:
                analyze_body(candidate, body, needle, mode)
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
