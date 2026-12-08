"""Batch mode: triage many pages from a CSV file and get one table back.

Input CSV (header required):   url,needle[,browser,match,click]
  browser = 1 / yes / true to allow the browser step; match = value (default) or key;
  click = one or more CSS selectors separated by | (read-only clicks, implies the browser)
Output: .json (everything, including the ready-to-run code), .csv (one line per page) or .md (a table).

One requests.Session is shared, so the robots.txt of a site is read once however many of its pages are in the list;
the normal pauses still apply before every page. One bad row never stops the others.
"""
import csv
import json
import time
from dataclasses import asdict
from pathlib import Path

from . import l3_network
from . import triage as triage_module
from .report import TITLES
from .triage import Verdict

MAX_ROWS = 200
_YES = {"1", "yes", "y", "true", "browser"}
CSV_COLUMNS = ["url", "needle", "layer", "recommendation", "endpoint", "method", "selector", "json_path",
               "headers", "params", "requests_used"]


def read_rows(path: str | Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise ValueError("the file has no rows")
    if not {"url", "needle"} <= set(rows[0]):
        raise ValueError("the first line must be a header with at least: url,needle")
    if len(rows) > MAX_ROWS:
        raise ValueError(f"{len(rows)} rows: the limit is {MAX_ROWS} per run (be kind to the sites)")
    return rows


def run(rows: list[dict], *, session=None, sleep=time.sleep, browser_default: bool = False, capture_fn=None,
        progress=None, browser_name: str = "auto", headless: bool = True,
        check_terms: bool = False) -> list[Verdict]:
    session = session or triage_module.make_session()
    verdicts = []
    for index, row in enumerate(rows, 1):
        url, needle = (row.get("url") or "").strip(), (row.get("needle") or "").strip()
        use_browser = browser_default or (row.get("browser") or "").strip().lower() in _YES
        match = (row.get("match") or "value").strip().lower() or "value"
        clicks = [c.strip() for c in (row.get("click") or "").split("|") if c.strip()]
        capture = capture_fn or (lambda u, n, _m=match, _c=clicks: l3_network.capture(
            u, n, browser=browser_name, headless=headless, mode=_m, clicks=_c))
        try:
            verdict = triage_module.triage(url, needle, session=session, sleep=sleep, use_browser=use_browser,
                                           capture_fn=capture, match=match, clicks=clicks,
                                           check_terms=check_terms)
        except ValueError as error:
            verdict = Verdict(url, needle, "error", f"Bad row: {error}")
        except Exception as error:                              # a crash on one page must not lose the others
            verdict = Verdict(url, needle, "error", f"Unexpected error: {type(error).__name__}: {error}")
        verdicts.append(verdict)
        if progress:
            progress(index, len(rows), verdict)
    return verdicts


def to_markdown(verdicts: list[Verdict]) -> str:
    counts: dict[str, int] = {}
    for v in verdicts:
        counts[v.layer] = counts.get(v.layer, 0) + 1
    lines = [f"# Batch triage: {len(verdicts)} page(s)", "",
             "Summary: " + ", ".join(f"{TITLES.get(k, k)} = {n}" for k, n in sorted(counts.items())), "",
             "| # | URL | needle | verdict | how | requests |", "|---|---|---|---|---|---|"]
    for i, v in enumerate(verdicts, 1):
        how = v.selector or v.json_path or (f"{v.method} {v.endpoint}" if v.endpoint else "")
        cell = lambda text: str(text).replace("|", "\\|").replace("\n", " ")
        lines.append(f"| {i} | {cell(v.url[:70])} | {cell(v.needle[:28])} | {v.layer} | {cell(how[:70])} | "
                     f"{v.requests_used} |")
    return "\n".join(lines) + "\n"


def write(path: str | Path, verdicts: list[Verdict]) -> None:
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".json":
        path.write_text(json.dumps([asdict(v) for v in verdicts], indent=2, ensure_ascii=False), encoding="utf-8")
    elif suffix == ".csv":
        with open(path, "w", newline="", encoding="utf-8-sig") as handle:       # utf-8-sig: Excel shows £ € correctly
            writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
            writer.writeheader()
            for v in verdicts:
                row = asdict(v)
                row["headers"] = json.dumps(v.headers, ensure_ascii=False)
                row["params"] = ";".join(v.params)
                writer.writerow({k: row[k] for k in CSV_COLUMNS})
    elif suffix in (".md", ".markdown"):
        path.write_text(to_markdown(verdicts), encoding="utf-8")
    else:
        raise ValueError("the output file must end with .json, .csv or .md")
