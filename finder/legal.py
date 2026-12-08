"""Layer 0, the legal gate: may we fetch this URL? Answered from robots.txt, before anything else.

robots.txt is a request from the site owner, not a lock: we obey it. If we cannot read it, we refuse (safe default),
except when the site says "no robots.txt here" (404), which means no rule.
Reading robots.txt is NOT reading the terms of use: that part is for a human (see ALLOWLIST in config.py).

The parser is our own because urllib.robotparser ignores the wildcards that real sites use (Disallow: /search*,
/*?sort=, /*.json$). Rules (same as Google's): the group for our robot name wins, else the "*" group; the LONGEST
matching rule wins; Allow wins a tie; `*` matches anything, `$` anchors the end; no matching rule = allowed.
"""
import re
from dataclasses import dataclass
from urllib.parse import urlsplit

import requests

from . import config

AGENT = "apifinder"                                      # our robot name as a robots.txt would write it


@dataclass
class Decision:
    allowed: bool
    reason: str
    crawl_delay: float | None = None
    terms_reviewed: bool = False


@dataclass
class Rules:
    rules: list[tuple[bool, str]]                        # (allow?, pattern)
    crawl_delay: float | None = None


def robots_url(url: str) -> str:
    """The robots.txt address of the site that serves `url`."""
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}/robots.txt"


def parse_robots(text: str, agent: str = AGENT) -> Rules:
    """The rules that apply to `agent`: its own group if there is one, else the "*" group."""
    groups: list[dict] = []                              # each: {"agents": [...], "rules": [...], "delay": None}
    current, in_rules = None, False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        field, value = (part.strip() for part in line.split(":", 1))
        field = field.lower()
        if field == "user-agent":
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
    own = [g for g in groups if agent in g["agents"]]
    chosen = own or [g for g in groups if "*" in g["agents"]]
    rules = [rule for g in chosen for rule in g["rules"]]
    delay = next((g["delay"] for g in chosen if g["delay"] is not None), None)
    return Rules(rules, delay)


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

    rules = parse_robots(response.text)
    if not is_allowed(rules, url):
        return Decision(False, "disallowed by robots.txt", terms_reviewed=reviewed)
    return Decision(True, "allowed by robots.txt", crawl_delay=rules.crawl_delay, terms_reviewed=reviewed)
