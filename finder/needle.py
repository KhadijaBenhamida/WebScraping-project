"""The needle: a value you can see on the page (a price, a title) that we look for in every layer.

Prices are written in many ways: 1499, 1,499.00, 1 499,00 €, ₹ 1499. A Needle("1499") matches all of them.
But it must NOT match 14.99, 14999 or 1499.50: a wrong match would send you to the wrong layer.
"""
import re
from typing import Any

_SEP = r"[ ,.  ]"                       # thousands separators seen in the wild
_NUMBER = re.compile(r"(\d{1,3}(?:[ ,.  ]\d{3})+|\d+)(?:[.,](\d{1,2}))?")
_CURRENCY = re.compile(r"[€$£₹¥]|\b(?:EUR|USD|GBP|INR|Rs)\b\.?", re.IGNORECASE)


def _number_regex(int_digits: str, decimals: str | None) -> re.Pattern:
    digits = int_digits.lstrip("0") or "0"
    chunks = []
    while len(digits) > 3:                         # 1499 -> ["1", "499"]
        chunks.insert(0, digits[-3:])
        digits = digits[:-3]
    chunks.insert(0, digits)
    body = (_SEP + "?").join(chunks)
    if decimals and int(decimals) != 0:
        decimals = decimals.rstrip("0")            # 19.90 is stored as 19.9 by many sites
        body += r"[.,]" + decimals + "0?"
    else:
        body += r"(?:[.,]0{1,2})?"                 # 1499 also matches 1499.00
    return re.compile(r"(?<![\d.,])" + body + r"(?!\d|[.,]\d)")


def _squash(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


class Needle:
    def __init__(self, raw: str):
        raw = (raw or "").strip()
        if not raw:
            raise ValueError("the needle is empty")
        self.raw = raw
        self.cents: int | None = None
        cleaned = _CURRENCY.sub("", raw).strip()
        match = _NUMBER.fullmatch(cleaned)
        if match:
            self.kind = "number"
            int_digits = re.sub(r"\D", "", match.group(1))
            if len(int_digits.lstrip("0")) < 3 and not match.group(2):
                raise ValueError("number too short: it would match by accident. Use 3+ digits or a decimal (19.99)")
            self._regex = _number_regex(int_digits, match.group(2))
            # a decimal price (24.90) may be stored as whole cents (2490) by an API: the value in cents, else None
            decimals = (match.group(2) or "").ljust(2, "0")
            self.cents = int(int_digits) * 100 + int(decimals) if match.group(2) and int(match.group(2)) else None
        else:
            self.kind = "text"
            text = " ".join(raw.split())
            if len(text) < 3:
                raise ValueError("text too short: it would match by accident (3+ characters)")
            self._regex = re.compile(re.escape(text).replace(r"\ ", r"\s+"), re.IGNORECASE)

    def search(self, text: str) -> list[tuple[int, int]]:
        """Every (start, end) where the needle appears in `text`."""
        return [(m.start(), m.end()) for m in self._regex.finditer(text)]

    def matches_scalar(self, value: Any) -> bool:
        """Does a JSON value (string, int, float) contain the needle? Booleans and None never match."""
        if isinstance(value, bool) or value is None:
            return False
        if isinstance(value, (int, float, str)):
            return bool(self._regex.search(str(value)))
        return False

    def matches_cents(self, value: Any) -> bool:
        """Is this JSON value the needle written in cents (2490 for 24.90)? Only for decimal needles, only integers."""
        if self.cents is None or isinstance(value, bool):
            return False
        if isinstance(value, int):
            return value == self.cents
        return isinstance(value, str) and value.strip().isdigit() and int(value) == self.cents

    def matches_key(self, key: Any) -> bool:
        """Is this JSON key the needle? 'tag_name', 'tagName' and 'Tag Name' are the same key."""
        return _squash(str(key)) == _squash(self.raw) and len(_squash(self.raw)) >= 3

    def __repr__(self) -> str:
        return f"Needle({self.raw!r}, {self.kind})"


def snippet(text: str, start: int, end: int, width: int = 40) -> str:
    """A short piece of text around a match, on one line."""
    piece = text[max(0, start - width):end + width]
    return " ".join(piece.split())
