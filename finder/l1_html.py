"""Layer 1: is the needle in the raw HTML? Then requests + BeautifulSoup is enough.

Two places are searched, in this order:
1. the text of the page, including the <title> (not <script>, <style>, <noscript>, <template>);
2. only if the text has no match: attribute values such as data-price="1499" or <meta content="1499">, which many
   shops use. Links and ids are skipped (/product/1499 is not a price).
Text inside <script> belongs to layer 2. Limit: a value split by tags ("1<span>499</span>") is not found.
"""
from dataclasses import dataclass, field

from bs4 import BeautifulSoup, Comment

from .needle import Needle, snippet

_HIDDEN_PARENTS = {"script", "style", "noscript", "template"}      # <title> counts: BeautifulSoup reads it directly
_SKIP_ATTRIBUTES = {"href", "src", "srcset", "action", "class", "id", "style", "name", "for", "data-src", "poster",
                    "rel", "type", "lang", "charset", "http-equiv", "property", "itemprop"}
_MAX_ATTRIBUTE_LENGTH = 300
MAX_HITS = 20


@dataclass
class Hit:
    tag: str            # "span.price" for text, "meta[content]" for an attribute
    snippet: str        # the text around the match


@dataclass
class L1Result:
    found: bool
    hits: list[Hit] = field(default_factory=list)


def _describe(tag) -> str:
    classes = ".".join(tag.get("class", []) or [])
    return f"{tag.name}.{classes}" if classes else tag.name


def _text_hits(soup, needle: Needle) -> list[Hit]:
    hits: list[Hit] = []
    for node in soup.find_all(string=True):
        if isinstance(node, Comment) or node.parent is None or node.parent.name in _HIDDEN_PARENTS:
            continue
        text = str(node)
        for start, end in needle.search(text):
            hits.append(Hit(_describe(node.parent), snippet(text, start, end)))
            if len(hits) >= MAX_HITS:
                return hits
    return hits


def _attribute_hits(soup, needle: Needle) -> list[Hit]:
    hits: list[Hit] = []
    for tag in soup.find_all(True):
        if tag.name in ("script", "style"):
            continue
        for attribute, value in tag.attrs.items():
            if attribute.lower() in _SKIP_ATTRIBUTES:
                continue
            if isinstance(value, list):
                value = " ".join(value)
            if not isinstance(value, str) or len(value) > _MAX_ATTRIBUTE_LENGTH:
                continue
            for start, end in needle.search(value):
                hits.append(Hit(f"{tag.name}[{attribute}]", snippet(value, start, end)))
                if len(hits) >= MAX_HITS:
                    return hits
    return hits


def search_html(html: str, needle: Needle) -> L1Result:
    soup = BeautifulSoup(html, "lxml")
    hits = _text_hits(soup, needle) or _attribute_hits(soup, needle)
    return L1Result(bool(hits), hits)
