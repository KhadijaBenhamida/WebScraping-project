"""Layer 2: is the needle in data embedded in the HTML (JSON-LD, __NEXT_DATA__, window.__STATE__ = {...},
var data = [...])?

The evidence is a JSON path such as `offers.price` or `props.pageProps.product.price`: it is what you need
to write the extractor. Note: some sites store prices in cents (149900): a Needle("1499") will not match those.
"""
import json
import re
from dataclasses import dataclass, field
from typing import Any

from bs4 import BeautifulSoup

from .needle import Needle, snippet

MAX_HITS = 50
MAX_DEPTH = 40
_JSON_TYPES = {"application/ld+json", "application/json"}
_ASSIGNMENT = re.compile(r"window\.(__\w+__)\s*=\s*")
# `var data = [...]`, `let state = {...}`, `const x = {...}`: only when the value starts like JSON ({ or [)
_JS_VARIABLE = re.compile(r"\b(?:var|let|const)\s+([A-Za-z_$][\w$]*)\s*=\s*(?=[\[{])")


@dataclass
class Blob:
    source: str         # "script[application/ld+json]", "script#__NEXT_DATA__", "window.__INITIAL_STATE__"
    data: Any


@dataclass
class JsonHit:
    source: str
    path: str
    value: Any
    markup: bool = False    # raw script hit that sits inside HTML written by the script (a template, maybe shown later)
    approx: str = ""        # "cents" (2490 for 24.90) or "key" (the needle is a field name): not an exact value match


@dataclass
class L2Result:
    found: bool
    hits: list[JsonHit] = field(default_factory=list)
    blobs_scanned: int = 0
    raw_only: bool = False          # True: found in script text, not as parseable JSON


def extract_blobs(html: str) -> list[Blob]:
    """Every JSON document embedded in the page that we know how to read."""
    soup = BeautifulSoup(html, "lxml")
    blobs: list[Blob] = []
    for script in soup.find_all("script"):
        kind = (script.get("type") or "").strip().lower()
        script_id = script.get("id") or ""
        text = (script.string or script.get_text() or "").strip()
        if not text:
            continue
        if kind in _JSON_TYPES or script_id == "__NEXT_DATA__":
            try:
                data = json.loads(text)
            except json.JSONDecodeError:
                continue
            source = f"script#{script_id}" if script_id else f"script[{kind}]"
            blobs.append(Blob(source, data))
            continue
        for match in _ASSIGNMENT.finditer(text):
            try:
                data, _ = json.JSONDecoder().raw_decode(text, match.end())
            except json.JSONDecodeError:
                continue
            blobs.append(Blob(f"window.{match.group(1)}", data))
        for match in _JS_VARIABLE.finditer(text):
            try:
                data, _ = json.JSONDecoder().raw_decode(text, match.end())
            except json.JSONDecodeError:            # JavaScript-only syntax (unquoted keys...): the raw search remains
                continue
            blobs.append(Blob(f"var {match.group(1)}", data))
    return blobs


def _short(value: Any) -> Any:
    """A key hit can point at a big object: keep the evidence readable."""
    if isinstance(value, (dict, list)):
        return ("{...}" if isinstance(value, dict) else "[...]") + f" ({len(value)} item(s))"
    return value


def find_in_json(data: Any, needle: Needle, source: str = "", mode: str = "value") -> list[JsonHit]:
    """Every JSON path that matches. mode: "value" (default), "cents" (2490 for 24.90) or "key" (a field name)."""
    hits: list[JsonHit] = []

    def walk(node: Any, path: str, depth: int) -> None:
        if len(hits) >= MAX_HITS or depth > MAX_DEPTH:
            return
        if isinstance(node, dict):
            for key, value in node.items():
                child = f"{path}.{key}" if path else str(key)
                if mode == "key" and needle.matches_key(key):
                    hits.append(JsonHit(source, child, _short(value), approx="key"))
                walk(value, child, depth + 1)
        elif isinstance(node, list):
            for index, value in enumerate(node):
                walk(value, f"{path}[{index}]", depth + 1)
        elif mode == "value" and needle.matches_scalar(node):
            hits.append(JsonHit(source, path, node))
        elif mode == "cents" and needle.matches_cents(node):
            hits.append(JsonHit(source, path, node, approx="cents"))

    walk(data, "", 0)
    return hits


def search_script_text(html: str, needle: Needle) -> list[JsonHit]:
    """Fallback: the needle is inside a <script> that is not clean JSON (`var data = {text: "..."}` with JavaScript
    syntax, escaped data streams).
    The value IS in the page source, so no browser is needed: extract it with a regular expression."""
    soup = BeautifulSoup(html, "lxml")
    hits: list[JsonHit] = []
    for script in soup.find_all("script"):
        text = script.string or script.get_text() or ""
        for start, end in needle.search(text):
            window = text[max(0, start - 80):end + 80]
            hit = JsonHit("script text (not clean JSON)", "", snippet(text, start, end))
            hit.markup = bool(re.search(r"<[a-zA-Z/][^<>]{0,120}>", window))      # HTML written inside the script
            hits.append(hit)
            if len(hits) >= MAX_HITS:
                return hits
    return hits


def search_embedded(html: str, needle: Needle, mode: str = "value") -> L2Result:
    blobs = extract_blobs(html)
    hits: list[JsonHit] = []
    for blob in blobs:
        hits.extend(find_in_json(blob.data, needle, blob.source, mode))
    if hits or mode != "value":                    # raw script text only makes sense for an exact value
        return L2Result(bool(hits), hits[:MAX_HITS], len(blobs))
    raw = search_script_text(html, needle)
    return L2Result(bool(raw), raw, len(blobs), raw_only=bool(raw))
