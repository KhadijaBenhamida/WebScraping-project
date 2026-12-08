"""Layer 0, the legal gate: may we fetch this URL? Answered from robots.txt, before anything else.

robots.txt is a request from the site owner, not a lock: we obey it. If we cannot read it, we refuse (safe default),
except when the site says "no robots.txt here" (404), which means no rule.
Reading robots.txt is NOT reading the terms of use: that part is for a human (see ALLOWLIST in config.py).

The parser is our own because urllib.robotparser ignores the wildcards that real sites use (Disallow: /search*,
/*?sort=, /*.json$). Rules (same as Google's): the group for our robot name wins, else the "*" group; the LONGEST
matching rule wins; Allow wins a tie; `*` matches anything, `$` anchors the end; no matching rule = allowed.
"""
import re
import time
from dataclasses import dataclass, field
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
    sitemaps: list[str] = field(default_factory=list)    # "Sitemap:" lines of robots.txt (free hints for the user)
    signals: str = ""                                    # "Content-Signal:" preferences (ai-train=no ...), if any


@dataclass
class Rules:
    rules: list[tuple[bool, str]]                        # (allow?, pattern)
    crawl_delay: float | None = None
    sitemaps: list[str] = field(default_factory=list)
    signals: str = ""


def robots_url(url: str) -> str:
    """The robots.txt address of the site that serves `url`."""
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}/robots.txt"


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
    own = [g for g in groups if agent in g["agents"]]
    chosen = own or [g for g in groups if "*" in g["agents"]]
    rules = [rule for g in chosen for rule in g["rules"]]
    delay = next((g["delay"] for g in chosen if g["delay"] is not None), None)
    return Rules(rules, delay, sitemaps[:5], signals)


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

    kind, rules = outcome
    if kind == "none":
        return Decision(True, "no robots.txt (404): no rule published", terms_reviewed=reviewed)
    if not is_allowed(rules, url):
        return Decision(False, "disallowed by robots.txt", terms_reviewed=reviewed, sitemaps=rules.sitemaps)
    return Decision(True, "allowed by robots.txt", crawl_delay=rules.crawl_delay, terms_reviewed=reviewed,
                    sitemaps=rules.sitemaps, signals=rules.signals)
