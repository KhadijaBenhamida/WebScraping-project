"""Layer 0, the legal gate: may we fetch this URL? Answered from robots.txt, before anything else.

robots.txt is a request from the site owner, not a lock: we obey it. If we cannot read it, we refuse (safe default),
except when the site says "no robots.txt here" (404), which means no rule.
Reading robots.txt is NOT reading the terms of use: that part is for a human (see ALLOWLIST in config.py).
"""
from dataclasses import dataclass
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import requests

from . import config


@dataclass
class Decision:
    allowed: bool
    reason: str
    crawl_delay: float | None = None
    terms_reviewed: bool = False


def robots_url(url: str) -> str:
    """The robots.txt address of the site that serves `url`."""
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}/robots.txt"


def _terms_reviewed(url: str) -> bool:
    return (urlsplit(url).hostname or "") in config.ALLOWLIST


def _valid_url(url: str) -> bool:
    parts = urlsplit(url)
    return parts.scheme in ("http", "https") and bool(parts.netloc)


def check(url: str, session=None, user_agent: str = config.USER_AGENT) -> Decision:
    """Decide whether `url` may be fetched. `session` is any object with .get(url, timeout=, headers=) (for tests)."""
    if not _valid_url(url):
        return Decision(False, "not a valid http(s) URL")
    reviewed = _terms_reviewed(url)
    session = session or requests.Session()
    try:
        response = session.get(robots_url(url), timeout=config.TIMEOUT, headers={"User-Agent": user_agent})
    except requests.RequestException as error:
        return Decision(False, f"robots.txt could not be read ({type(error).__name__}): refusing to be safe",
                        terms_reviewed=reviewed)

    if response.status_code == 404:
        return Decision(True, "no robots.txt (404): no rule published", terms_reviewed=reviewed)
    if response.status_code != 200:
        return Decision(False, f"robots.txt answered {response.status_code}: refusing to be safe",
                        terms_reviewed=reviewed)

    parser = RobotFileParser()
    parser.parse(response.text.splitlines())
    agent = "ApiFinder"                                  # our robot name, as a robots.txt would write it
    if not parser.can_fetch(agent, url):
        return Decision(False, "disallowed by robots.txt", terms_reviewed=reviewed)
    delay = parser.crawl_delay(agent)
    return Decision(True, "allowed by robots.txt", crawl_delay=float(delay) if delay is not None else None,
                    terms_reviewed=reviewed)
