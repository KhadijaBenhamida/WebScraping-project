"""Layer 1: is the needle in the visible text of the raw HTML? Then requests + BeautifulSoup is enough.

Text inside <script>, <style>, <noscript> and <template> is NOT visible text: a needle found only there belongs to
layer 2 (embedded data). Limit: a value split by tags ("1<span>499</span>") is not found.
"""
from dataclasses import dataclass, field

from bs4 import BeautifulSoup, Comment

from .needle import Needle, snippet

_HIDDEN_PARENTS = {"script", "style", "noscript", "template", "head", "title"}
MAX_HITS = 20


@dataclass
class Hit:
    tag: str            # e.g. "span.price"
    snippet: str        # the text around the match


@dataclass
class L1Result:
    found: bool
    hits: list[Hit] = field(default_factory=list)


def _describe(tag) -> str:
    classes = ".".join(tag.get("class", []) or [])
    return f"{tag.name}.{classes}" if classes else tag.name


def search_html(html: str, needle: Needle) -> L1Result:
    soup = BeautifulSoup(html, "lxml")
    hits: list[Hit] = []
    for node in soup.find_all(string=True):
        if isinstance(node, Comment) or node.parent is None or node.parent.name in _HIDDEN_PARENTS:
            continue
        text = str(node)
        for start, end in needle.search(text):
            hits.append(Hit(_describe(node.parent), snippet(text, start, end)))
            if len(hits) >= MAX_HITS:
                return L1Result(True, hits)
    return L1Result(bool(hits), hits)
