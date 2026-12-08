"""Command line:  python -m finder <url> --needle 1499   [--json]

Exit code: 0 = found in L1 or L2, 2 = refused (robots.txt), 3 = not found here or error, 64 = bad arguments.
"""
import argparse
import sys

from . import report
from .triage import triage

EXIT = {"L1": 0, "L2": 0, "refused": 2, "L3_L4": 3, "error": 3}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="finder", description="Which is the cheapest way to scrape this value?")
    parser.add_argument("url", help="the page to analyse (robots.txt is checked first)")
    parser.add_argument("--needle", required=True, help="a value visible on the page: a price (1499) or a title")
    parser.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    args = parser.parse_args(argv)
    try:
        verdict = triage(args.url, args.needle)
    except ValueError as error:
        print(f"Bad needle: {error}", file=sys.stderr)
        return 64
    print(report.to_json(verdict) if args.json else report.to_markdown(verdict))
    return EXIT[verdict.layer]


if __name__ == "__main__":
    raise SystemExit(main())
