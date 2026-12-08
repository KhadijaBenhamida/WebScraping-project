"""Accuracy of the triage on saved pages (offline).   python -m benchmark.evaluate

Each row of truth.csv says which layer SHOULD be found. Rows marked L3_L4 include traps (prices in cents,
look-alike numbers): the right answer is to NOT claim a match. Add your own rows when you test a new site
(save the HTML in fixtures/, only for pages you are allowed to keep).
"""
import csv
import sys
from collections import Counter
from pathlib import Path

from finder.triage import triage

HERE = Path(__file__).parent
BASE = "https://bench.example"


class _Response:
    def __init__(self, status_code, text=""):
        self.status_code, self.text = status_code, text


class _FixtureSession:
    """Answers robots.txt with "allow all" and every page with its saved file. No network."""
    def get(self, url, timeout=None, headers=None, **kwargs):
        if url.endswith("/robots.txt"):
            return _Response(200, "User-agent: *\nAllow: /\n")
        return _Response(200, (HERE / "fixtures" / url.rsplit("/", 1)[1]).read_text(encoding="utf-8"))


def evaluate() -> list[dict]:
    rows = []
    with open(HERE / "truth.csv", newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            verdict = triage(f"{BASE}/{row['file']}", row["needle"], _FixtureSession(), sleep=lambda s: None)
            rows.append({**row, "got": verdict.layer, "ok": verdict.layer == row["expected"]})
    return rows


def main() -> int:
    rows = evaluate()
    print(f"{'file':28} {'needle':12} {'expected':9} {'got':9} ok")
    for r in rows:
        print(f"{r['file']:28} {r['needle']:12} {r['expected']:9} {r['got']:9} {'yes' if r['ok'] else 'NO'}")
    good = sum(r["ok"] for r in rows)
    print(f"\naccuracy: {good}/{len(rows)} = {good / len(rows):.0%}")
    wrong = Counter((r["expected"], r["got"]) for r in rows if not r["ok"])
    for (expected, got), count in wrong.items():
        print(f"  expected {expected}, got {got}: {count}")
    return 0 if good == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
