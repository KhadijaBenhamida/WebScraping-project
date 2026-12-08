"""Free hints that cost no extra request: they only read what the tool already downloaded.

- alternatives(): feeds (RSS/Atom/JSON Feed), a declared JSON/oEmbed alternative, and the sitemaps listed in
  robots.txt. A feed or a sitemap is often a cleaner and more stable source than scraping the page.
- pagination(): query parameters of an API address that look like paging (page, offset, limit, cursor...), so the user
  knows which knob gets the next results.
"""
from urllib.parse import parse_qsl, urljoin, urlsplit

from bs4 import BeautifulSoup

_FEED_TYPES = ("application/rss+xml", "application/atom+xml", "application/feed+json", "application/json",
               "application/json+oembed")
_PAGING_NAMES = {"page", "p", "pg", "pagenumber", "page_number", "offset", "start", "skip", "from", "limit",
                 "per_page", "perpage", "page_size", "pagesize", "size", "count", "rows", "take", "cursor", "after",
                 "before", "next", "token", "next_token", "page_token", "since", "until"}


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


def pagination(url: str) -> list[str]:
    """Paging parameters present in an API address, with their current value."""
    names = [(name, value) for name, value in parse_qsl(urlsplit(url).query, keep_blank_values=True)
             if name.lower() in _PAGING_NAMES]
    return [f"{name}={value}" for name, value in names]
