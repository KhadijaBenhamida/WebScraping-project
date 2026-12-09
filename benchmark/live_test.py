"""Run the tool on many REAL websites, politely.   python -m benchmark.live_test [--only 1,5,9] [--skip-browser]

Reads live_sites.csv (url, needle, browser?, expected layer(s), note), runs the full triage on each (robots.txt gate,
honest User-Agent, pauses), prints a table and writes live_results.md.
expected: one layer, several joined by | (any is fine), or ? (unknown: shown, not scored).
Rules: one URL per run, a pause between sites, never in a loop over the same site. Big commercial sites are in the
list ONLY to prove the legal gate refuses them (1 request: their robots.txt).
"""
import argparse
import contextlib
import csv
import io
import sys
import time
from pathlib import Path

from finder.needle import Needle
from finder.triage import make_session, triage

HERE = Path(__file__).parent
PAUSE_BETWEEN_SITES = 3
SESSION = make_session()          # shared: the robots.txt of a site is read once per run


def load(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def run_generated_code(code: str, needle: str, match: str = "value") -> str:
    """Run the script the tool produced (one more polite request) and check that it really prints the value."""
    time.sleep(2)
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            exec(compile(code, "<generated>", "exec"), {"__name__": "generated"})
    except Exception as error:
        return f"FAIL {type(error).__name__}"
    printed = out.getvalue()
    if match == "key":                                           # the script prints the VALUE stored under the field name
        return "ok" if printed.strip() else "FAIL no value"
    return "ok" if Needle(needle).search(printed) else "FAIL no value"


def run_one(row: dict, run_code: bool = True) -> dict:
    started = time.perf_counter()
    code = "-"
    try:
        clicks = [c.strip() for c in (row.get("click") or "").split("|") if c.strip()]
        verdict = triage(row["url"], row["needle"], session=SESSION, use_browser=row["browser"] == "1",
                         match=(row.get("match") or "value"), clicks=clicks, check_terms=(row.get("terms") or "") == "1",
                         find_doors=(row.get("doors") or "") == "1")
        got, requests_used = verdict.layer, verdict.requests_used
        detail = (verdict.evidence[-1] if verdict.evidence else verdict.recommendation)[:110]
        extra = "; ".join(verdict.warnings[:2])
        if verdict.terms_verdict:
            detail = f"terms: {verdict.terms_verdict} | {detail}"
        if run_code and verdict.python_code:
            code = run_generated_code(verdict.python_code, row["needle"], row.get("match") or "value")
    except ValueError as error:                                 # a needle the tool refuses is a bad row, not a bug
        got, requests_used, detail, extra = "BADROW", 0, str(error)[:110], ""
    except Exception as error:                                  # a crash is a bug in the tool: record it
        got, requests_used, detail, extra = "CRASH", 0, f"{type(error).__name__}: {error}"[:110], ""
    expected = row["expected"]
    ok = None if expected == "?" else got in expected.split("|")
    return {**row, "got": got, "ok": ok, "requests": requests_used, "seconds": time.perf_counter() - started,
            "detail": detail, "warnings": extra, "code": code}


SANDBOX_HOSTS = ("toscrape.com", "scrapethissite.com", "webscraper.io", "scrapingcourse.com", "oxylabs.io",
                 "the-internet.herokuapp.com", "httpbin.org", "jsonplaceholder.typicode.com", "example.com", "example.org",
                 "fakestoreapi.com", "dummyjson.com", "127.0.0.1", "localhost", "nowsecure.nl")


def is_sandbox(url: str) -> bool:
    host = url.split("/")[2] if "//" in url else url
    return host.endswith(SANDBOX_HOSTS)


def write_markdown(results: list[dict], path: Path) -> None:
    scored = [r for r in results if r["ok"] is not None]
    good = sum(r["ok"] for r in scored)
    lines = [f"# Live test on real websites ({time.strftime('%Y-%m-%d')})", "",
             f"{len(results)} URLs, {len(scored)} scored: **{good} as expected**, {len(scored) - good} different. "
             f"{sum(r['requests'] for r in results)} HTTP requests in total (browser page loads count as 1).", "",
             f"By kind: {sum(is_sandbox(r['url']) for r in results)} practice sandboxes and test APIs, "
             f"{sum(not is_sandbox(r['url']) for r in results)} real production sites or APIs "
             f"(of which {sum((not is_sandbox(r['url'])) and r['got'] in ('refused', 'blocked', 'login_wall') for r in results)} "
             f"ended as refused / blocked / login wall).", "",
             "| # | URL | needle | expected | got | ok | code | req | s | detail |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in results:
        mark = "?" if r["ok"] is None else ("yes" if r["ok"] else "**NO**")
        cell = lambda text: str(text).replace("|", "\\|").replace("\n", " ")
        lines.append(f"| {r['id']} | {cell(r['url'][:70])} | {cell(r['needle'][:28])} | {r['expected']} | {r['got']} | "
                     f"{mark} | {r['code']} | {r['requests']} | {r['seconds']:.0f} | {cell(r['detail'])} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", help="comma-separated ids, e.g. 1,5,9")
    parser.add_argument("--skip-browser", action="store_true", help="skip the rows that open a browser")
    parser.add_argument("--no-code", action="store_true", help="do not run the generated scripts")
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
        result = run_one(row, run_code=not args.no_code)
        results.append(result)
        mark = "  ?" if result["ok"] is None else ("  ok" if result["ok"] else " NO!")
        print(f"{mark} #{row['id']:>2} expected {row['expected']:<14} got {result['got']:<13} req {result['requests']}"
              f" {result['seconds']:>4.0f}s code {result['code']:<14} {row['url'][:62]}", flush=True)
        if index < len(rows) - 1:
            time.sleep(PAUSE_BETWEEN_SITES)
    write_markdown(results, Path(args.out))
    scored = [r for r in results if r["ok"] is not None]
    bad_code = [r["id"] for r in results if r["code"].startswith("FAIL")]
    print(f"\n{sum(r['ok'] for r in scored)}/{len(scored)} as expected. Generated scripts that failed: "
          f"{bad_code or 'none'}. Report: {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
