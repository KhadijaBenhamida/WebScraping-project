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


@dataclass
class Fetched:
    response: object
    url: str                                  # the address that finally answered
    requests_used: int
    refused: legal.Decision | None = None     # set when a redirect led somewhere robots.txt forbids


def fetch_page(session, url: str, sleep=time.sleep) -> Fetched:
    """GET `url`, following redirects by hand. Raises requests.RequestException on network errors."""
    used, current = 0, url
    for _ in range(MAX_REDIRECTS + 1):
        response = session.get(current, timeout=config.TIMEOUT, headers={"User-Agent": config.USER_AGENT},
                               allow_redirects=False)
        used += 1
        location = (getattr(response, "headers", None) or {}).get("Location")
        if response.status_code in REDIRECT_CODES and location:
            target = urljoin(current, location)
            decision = legal.check(target, session)
            used += 1
            if not decision.allowed:
                return Fetched(response, target, used, decision)
            sleep(max(config.DELAY_SECONDS, decision.crawl_delay or 0))
            current = target
            continue
        return Fetched(response, current, used)
    raise requests.TooManyRedirects(f"more than {MAX_REDIRECTS} redirects")
