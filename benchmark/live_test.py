"""Run the tool on many REAL websites, politely.   python -m benchmark.live_test [--only 1,5,9] [--skip-browser]

Reads live_sites.csv (url, needle, browser?, expected layer(s), note), runs the full triage on each (robots.txt gate,
honest User-Agent, pauses), prints a table and writes live_results.md.
expected: one layer, several joined by | (any is fine), or ? (unknown: shown, not scored).
Rules: one URL per run, a pause between sites, never in a loop over the same site. Big commercial sites are in the
list ONLY to prove the legal gate refuses them (1 request: their robots.txt).
"""
import argparse
import csv
import sys
import time
from pathlib import Path

from finder.triage import triage

HERE = Path(__file__).parent
PAUSE_BETWEEN_SITES = 3


def load(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def run_one(row: dict) -> dict:
    started = time.perf_counter()
    try:
        verdict = triage(row["url"], row["needle"], use_browser=row["browser"] == "1")
        got, requests_used = verdict.layer, verdict.requests_used
        detail = (verdict.evidence[-1] if verdict.evidence else verdict.recommendation)[:110]
        extra = "; ".join(verdict.warnings[:2])
    except Exception as error:                                  # a crash is a bug in the tool: record it
        got, requests_used, detail, extra = "CRASH", 0, f"{type(error).__name__}: {error}"[:110], ""
    expected = row["expected"]
    ok = None if expected == "?" else got in expected.split("|")
    return {**row, "got": got, "ok": ok, "requests": requests_used, "seconds": time.perf_counter() - started,
            "detail": detail, "warnings": extra}


def write_markdown(results: list[dict], path: Path) -> None:
    scored = [r for r in results if r["ok"] is not None]
    good = sum(r["ok"] for r in scored)
    lines = [f"# Live test on real websites ({time.strftime('%Y-%m-%d')})", "",
             f"{len(results)} URLs, {len(scored)} scored: **{good} as expected**, {len(scored) - good} different. "
             f"{sum(r['requests'] for r in results)} HTTP requests in total (browser page loads count as 1).", "",
             "| # | URL | needle | expected | got | ok | req | s | detail |", "|---|---|---|---|---|---|---|---|---|"]
    for r in results:
        mark = "?" if r["ok"] is None else ("yes" if r["ok"] else "**NO**")
        cell = lambda text: str(text).replace("|", "\\|").replace("\n", " ")
        lines.append(f"| {r['id']} | {cell(r['url'][:70])} | {cell(r['needle'][:28])} | {r['expected']} | {r['got']} | "
                     f"{mark} | {r['requests']} | {r['seconds']:.0f} | {cell(r['detail'])} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", help="comma-separated ids, e.g. 1,5,9")
    parser.add_argument("--skip-browser", action="store_true", help="skip the rows that open a browser")
    parser.add_argument("--csv", default=str(HERE / "live_sites.csv"))
    parser.add_argument("--out", default=str(HERE / "live_results.md"))
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    rows = load(Path(args.csv))
    if args.only:
        wanted = set(args.only.split(","))
        rows = [r for r in rows if r["id"] in wanted]
    if args.skip_browser:
        rows = [r for r in rows if r["browser"] != "1"]

    results = []
    for index, row in enumerate(rows):
        result = run_one(row)
        results.append(result)
        mark = "  ?" if result["ok"] is None else ("  ok" if result["ok"] else " NO!")
        print(f"{mark} #{row['id']:>2} expected {row['expected']:<14} got {result['got']:<13} req {result['requests']}"
              f" {result['seconds']:>4.0f}s  {row['url'][:62]}", flush=True)
        if index < len(rows) - 1:
            time.sleep(PAUSE_BETWEEN_SITES)
    write_markdown(results, Path(args.out))
    scored = [r for r in results if r["ok"] is not None]
    print(f"\n{sum(r['ok'] for r in scored)}/{len(scored)} as expected. Report: {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
