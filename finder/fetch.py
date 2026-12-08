"""Download a page safely: decode it correctly and follow redirects only if robots.txt allows each new address.

Two real problems this solves:
- requests decodes a page with no declared charset as ISO-8859-1, so "£" becomes "Â£" and a needle with £, € or
  accents silently misses. We try UTF-8 first.
- requests follows redirects silently. A redirect can lead to a page robots.txt forbids, or to another site.
  We follow them ourselves (max 5) and run the legal gate on every new address.
"""
import time
from dataclasses import dataclass
from urllib.parse import urljoin

import requests

from . import config, legal

MAX_REDIRECTS = 5
REDIRECT_CODES = {301, 302, 303, 307, 308}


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


@dataclass
class Fetched:
    response: object
    url: str                                  # the address that finally answered
    requests_used: int
    refused: legal.Decision | None = None     # set when a redirect led somewhere robots.txt forbids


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
