"""Layer 1: is the needle in the raw HTML? Then requests + BeautifulSoup is enough.

Two places are searched, in this order:
1. the text of the page, including the <title> (not <script>, <style>, <noscript>, <template>);
2. only if the text has no match: attribute values such as data-price="1499" or <meta content="1499">, which many
   shops use. Links and ids are skipped (/product/1499 is not a price).
Text inside <script> belongs to layer 2. A value split by inline tags ("1<span>499</span>") is found by joining the text of such elements.
"""
from dataclasses import dataclass, field

import soupsieve
from bs4 import BeautifulSoup, Comment

from .needle import Needle, snippet

_HIDDEN_PARENTS = {"script", "style", "noscript", "template"}      # <title> counts: BeautifulSoup reads it directly
_SKIP_ATTRIBUTES = {"href", "src", "srcset", "action", "class", "id", "style", "name", "for", "data-src", "poster",
                    "rel", "type", "lang", "charset", "http-equiv", "property", "itemprop"}
_MAX_ATTRIBUTE_LENGTH = 300
_INLINE = {"span", "b", "i", "em", "strong", "sup", "sub", "small", "a", "u", "font", "abbr", "mark", "bdi", "bdo", "s",
           "strike", "big", "tt", "code", "br"}
MAX_HITS = 20


@dataclass
class Hit:
    tag: str            # "span.price" for text, "meta[content]" for an attribute
    snippet: str        # the text around the match
    selector: str = ""      # a CSS selector that selects this element (checked against the page)
    matches: int = 0        # how many elements that selector selects (1 = unique; a product list gives many)
    attribute: str = ""     # set when the value sits in an attribute (data-price="1499"), else the element text


@dataclass
class L1Result:
    found: bool
    hits: list[Hit] = field(default_factory=list)


def _describe(tag) -> str:
    classes = ".".join(tag.get("class", []) or [])
    return f"{tag.name}.{classes}" if classes else tag.name


def _segment(tag) -> tuple[str, bool]:
    """One step of a selector: tag#id if it has an id, else tag.class1.class2. Returns (text, has_id)."""
    name = soupsieve.escape(tag.name)
    if tag.get("id"):
        return f"{name}#{soupsieve.escape(tag['id'])}", True
    classes = [soupsieve.escape(c) for c in (tag.get("class") or [])[:3]]
    return name + "".join(f".{c}" for c in classes), False


def _nth_path(tag) -> str:
    """Last resort: tag:nth-of-type chain from the root. Always selects exactly this element."""
    parts = []
    while tag is not None and tag.name != "[document]":
        position = 1 + sum(1 for sibling in tag.previous_siblings if getattr(sibling, "name", None) == tag.name)
        parts.insert(0, f"{soupsieve.escape(tag.name)}:nth-of-type({position})")
        tag = tag.parent
    return " > ".join(parts)


def css_selector(tag, soup) -> tuple[str, int]:
    """The shortest 'ancestor > ... > tag' selector that selects `tag`, stopping when it is unique or has an id.
    Returns (selector, number of elements it selects). Checked against the page, never guessed."""
    parts, node = [], tag
    for _ in range(5):
        if node is None or node.name in ("[document]", "html"):
            break
        segment, has_id = _segment(node)
        parts.insert(0, segment)
        selector = " > ".join(parts)
        try:
            selected = soup.select(selector)
        except Exception:                                    # an exotic class name the CSS engine rejects
            break
        if any(element is tag for element in selected) and (len(selected) == 1 or has_id):
            return selector, len(selected)
        node = node.parent
    try:
        selector = " > ".join(parts)
        selected = soup.select(selector) if parts else []
        if any(element is tag for element in selected):
            return selector, len(selected)
    except Exception:
        pass
    selector = _nth_path(tag)
    return selector, len(soup.select(selector))


def _text_hits(soup, needle: Needle, refs: list) -> list[Hit]:
    hits: list[Hit] = []
    for node in soup.find_all(string=True):
        if isinstance(node, Comment) or node.parent is None or node.parent.name in _HIDDEN_PARENTS:
            continue
        text = str(node)
        for start, end in needle.search(text):
            hits.append(Hit(_describe(node.parent), snippet(text, start, end)))
            refs.append(node.parent)
            if len(hits) >= MAX_HITS:
                return hits
    return hits


def _joined_hits(soup, needle: Needle, refs: list) -> list[Hit]:
    """A value split by inline tags ("1<span>499</span>", "$<b>24</b>.<small>90</small>"): the text of an element
    whose children are ALL inline tags. Cells of a table are never joined (14 | 99 is not 1499)."""
    hits: list[Hit] = []
    for tag in soup.find_all(True):
        if tag.name in _HIDDEN_PARENTS or tag.find(True) is None:
            continue
        if any(child.name not in _INLINE for child in tag.find_all(True)):
            continue
        text = tag.get_text("")
        if len(text) > 300:
            continue
        for start, end in needle.search(text):
            hits.append(Hit(_describe(tag), snippet(text, start, end)))
            refs.append(tag)
            break
        if len(hits) >= MAX_HITS:
            break
    return hits


def _attribute_hits(soup, needle: Needle, refs: list) -> list[Hit]:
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
                hits.append(Hit(f"{tag.name}[{attribute}]", snippet(value, start, end), attribute=attribute))
                refs.append(tag)
                if len(hits) >= MAX_HITS:
                    return hits
    return hits


def search_html(html: str, needle: Needle) -> L1Result:
    soup = BeautifulSoup(html, "lxml")
    refs: list = []
    hits = _text_hits(soup, needle, refs)
    if not hits:
        refs.clear()
        hits = _joined_hits(soup, needle, refs)
    if not hits:
        refs.clear()
        hits = _attribute_hits(soup, needle, refs)
    for hit, tag in list(zip(hits, refs))[:3]:               # selectors for the first matches only (cheap)
        hit.selector, hit.matches = css_selector(tag, soup)
    return L1Result(bool(hits), hits)
