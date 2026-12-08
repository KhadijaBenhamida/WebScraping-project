"""Command line:  python -m finder <url> --needle 1499   [--browser] [--json]

Exit code: 0 = a layer was found (L1, L2, L3 or L4), 2 = refused (robots.txt), 3 = not found / error / browser not
used yet, 64 = bad arguments.
"""
import argparse
import sys

from . import l3_network, report
from .triage import triage

EXIT = {"L1": 0, "L2": 0, "api_direct": 0, "L3": 0, "L4": 0, "refused": 2, "api_forbidden": 2, "L3_L4": 3, "not_found": 3, "error": 3}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="finder", description="Which is the cheapest way to scrape this value?")
    parser.add_argument("url", help="the page to analyse (robots.txt is checked first)")
    parser.add_argument("--needle", required=True, help="a value visible on the page: a price (1499) or a title")
    parser.add_argument("--browser", action="store_true",
                        help="if the value is not in the HTML, open a browser to look for a hidden API (heavier)")
    parser.add_argument("--browser-name", choices=["auto", "chrome", "edge"], default="auto")
    parser.add_argument("--show", action="store_true", help="show the browser window (default: headless)")
    parser.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):                       # pages contain £ € ₹ accents: never crash on printing
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    def capture(url, needle):
        return l3_network.capture(url, needle, browser=args.browser_name, headless=not args.show)

    try:
        verdict = triage(args.url, args.needle, use_browser=args.browser, capture_fn=capture)
    except ValueError as error:
        print(f"Bad needle: {error}", file=sys.stderr)
        return 64
    print(report.to_json(verdict) if args.json else report.to_markdown(verdict))
    return EXIT[verdict.layer]


if __name__ == "__main__":
    raise SystemExit(main())
