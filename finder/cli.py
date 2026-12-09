"""Command line.

  apifinder https://shop.example/p/1 --needle 1499            one page
  apifinder https://shop.example/p/1 --needle 1499 --browser  also look for a hidden API (opens Chrome or Edge)
  apifinder URL --needle 2015 --click ".year-link"            open a tab first (read-only click)
  apifinder URL --needle tag_name --match key                 find a FIELD NAME inside the JSON
  apifinder --batch pages.csv --out results.json              many pages (CSV: url,needle[,browser,match,click])
  python -m finder ...                                        the same without installing

Exit code: 0 = a way was found (L1, L2, api_direct, L3, L3_post, L4), 2 = stopped on purpose (robots.txt, a bot
wall, a forbidden API), 3 = not found / error / browser not used yet, 64 = bad arguments.
"""
import argparse
import sys

from . import __version__, batch, config, l3_network, report
from .triage import triage

EXIT = {"L1": 0, "L2": 0, "api_direct": 0, "official_feed": 0, "L3": 0, "L3_post": 0, "L4": 0, "refused": 2, "api_forbidden": 2,
        "blocked": 2, "login_wall": 2, "L3_L4": 3, "not_found": 3, "error": 3}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="apifinder", description="Which is the cheapest way to scrape this value? "
                                     "Checks robots.txt first, then tries the cheapest method.")
    parser.add_argument("url", nargs="?", help="the page to analyse (robots.txt is checked first)")
    parser.add_argument("--needle", help="a value visible on the page: a price (1499) or a title")
    parser.add_argument("--batch", metavar="FILE.csv", help="analyse many pages: a CSV with the columns url,needle[,browser]")
    parser.add_argument("--out", metavar="FILE", help="batch: write the results to FILE (.json, .csv or .md)")
    parser.add_argument("--browser", action="store_true",
                        help="if the value is not in the HTML, open a browser to look for a hidden API (heavier)")
    parser.add_argument("--click", action="append", metavar="SELECTOR", default=[],
                        help="read-only click before looking at the network (a tab, 'show more'); up to 3, repeatable. "
                             "The tool refuses to click anything that buys, logs in, deletes or submits a form")
    parser.add_argument("--match", choices=["value", "key"], default="value",
                        help="value (default): the needle is a value you see. key: it is a field name inside the JSON")
    parser.add_argument("--doors", action="store_true",
                        help="if the site stops the tool (robots.txt or a bot wall), look for the site's own RSS feed or "
                             "official API pages and read the feeds robots.txt allows. The wall itself is never touched")
    parser.add_argument("--check-terms", action="store_true",
                        help="also find and read the site's terms of use (one more request) and quote what they say "
                             "about scraping / automated access. Not legal advice")
    parser.add_argument("--browser-name", choices=["auto", "chrome", "edge"], default="auto")
    parser.add_argument("--show", action="store_true", help="show the browser window (default: headless)")
    parser.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    parser.add_argument("--contact", help="your URL or email, written in the User-Agent so site owners can reach you "
                                          "(or set APIFINDER_CONTACT)")
    parser.add_argument("--delay", type=float, metavar="SECONDS", help=f"pause between requests (minimum {config.MIN_DELAY})")
    parser.add_argument("--timeout", type=float, metavar="SECONDS", help="timeout of every request")
    parser.add_argument("--max-requests", type=int, metavar="N", help="request budget of one page")
    parser.add_argument("--version", action="version", version=f"apifinder {__version__}")
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):                       # pages contain £ € ₹ accents: never crash on printing
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if bool(args.batch) == bool(args.url):
        print("Give either a URL with --needle, or --batch FILE.csv.", file=sys.stderr)
        return 64
    if args.url and not args.needle:
        print("--needle is required with a URL.", file=sys.stderr)
        return 64
    try:
        config.configure(contact=args.contact, delay=args.delay, timeout=args.timeout, max_requests=args.max_requests)
    except ValueError as error:
        print(f"Bad option: {error}", file=sys.stderr)
        return 64

    def capture(url, needle):
        return l3_network.capture(url, needle, browser=args.browser_name, headless=not args.show, mode=args.match,
                                  clicks=args.click)

    if args.batch:
        return _run_batch(args, capture)
    try:
        verdict = triage(args.url, args.needle, use_browser=args.browser or bool(args.click), capture_fn=capture,
                         match=args.match, clicks=args.click, check_terms=args.check_terms, find_doors=args.doors)
    except ValueError as error:
        print(f"Bad needle: {error}", file=sys.stderr)
        return 64
    print(report.to_json(verdict) if args.json else report.to_markdown(verdict))
    return EXIT[verdict.layer]


def _run_batch(args, capture) -> int:
    try:
        rows = batch.read_rows(args.batch)
        if args.out:
            batch.write(args.out, [])                            # fail now on a bad extension, not after 20 minutes
    except (OSError, ValueError) as error:
        print(f"Bad batch: {error}", file=sys.stderr)
        return 64

    def progress(index, total, verdict):
        print(f"[{index}/{total}] {verdict.layer:<13} {verdict.url[:80]}", file=sys.stderr, flush=True)

    verdicts = batch.run(rows, browser_default=args.browser, capture_fn=None, progress=progress,
                         browser_name=args.browser_name, headless=not args.show,
                         check_terms=args.check_terms)
    if args.out:
        batch.write(args.out, verdicts)
        print(f"Wrote {len(verdicts)} result(s) to {args.out}", file=sys.stderr)
    print(batch.to_markdown(verdicts))
    return 0 if any(EXIT[v.layer] == 0 for v in verdicts) else 3


if __name__ == "__main__":
    raise SystemExit(main())
