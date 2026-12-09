"""Official doors: when a site says "no robots on this page", look for the doors it opens for robots on purpose.

A bot wall or a robots.txt refusal is a decision of the owner. We never fight it (no captcha solving, no proxies, no
disguise). But many publishers ALSO publish a machine-readable door: an RSS/Atom feed, or an official API with a free
key. Those are the legal, stable and polite way to get the same information, so after a stop the tool:

  1. looks at the doors the publisher is known to offer (a small curated table) and at conventional feed addresses,
  2. checks robots.txt for EACH door (a feed on another host has its own rules),
  3. downloads at most MAX_FETCHES feeds, with the usual polite pause, and searches the needle in titles, links and
     descriptions,
  4. lists API pages that need a key of your own: it never registers, never uses a key it was not given.
"""
import time
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from . import config, fetch, legal
from .needle import Needle, snippet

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
    "theguardian.com": [
        ("feed", "https://www.theguardian.com/world/rss", "The Guardian's RSS feed (World)"),
        ("api", "https://open-platform.theguardian.com/", "Guardian Open Platform API: free developer key"),
    ],
    "lemonde.fr": [("feed", "https://www.lemonde.fr/rss/une.xml", "Le Monde's own RSS feed (Une)")],
    "bbc.com": [("feed", "https://feeds.bbci.co.uk/news/rss.xml", "BBC News RSS feed")],
    "bbc.co.uk": [("feed", "https://feeds.bbci.co.uk/news/rss.xml", "BBC News RSS feed")],
    "reddit.com": [("api", "https://support.reddithelp.com/hc/en-us/articles/14945211791892",
                    "Reddit's official Data API terms: registration required")],
    "x.com": [("api", "https://developer.x.com/", "X's official API: paid plans, your own key")],
    "twitter.com": [("api", "https://developer.x.com/", "X's official API: paid plans, your own key")],
}
CONVENTIONAL = ("/rss.xml", "/feed", "/rss")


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


def _host(url: str) -> str:
    return (urlsplit(url).hostname or "").lower()


def known_for(url: str) -> list[tuple[str, str, str]]:
    host = _host(url)
    for suffix, doors in KNOWN.items():
        if host == suffix or host.endswith("." + suffix):
            return doors
    return []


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
