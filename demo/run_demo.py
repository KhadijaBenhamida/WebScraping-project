"""The checkpoint demo.   python -m demo.run_demo        (needs Chrome or Edge, internet only once for the driver)

Runs the whole tool on the local demo shop, one page per layer, then prints the Markdown report of the L3 case.
"""
import sys

from demo import shop
from finder import report
from finder.triage import triage

CASES = [
    ("L1 expected", "/p/static"),
    ("L2 expected", "/p/embedded"),
    ("L3 expected", "/p/hidden"),
    ("L4 expected", "/p/browseronly"),
    ("refused expected", "/private/page"),
]


def main() -> int:
    server, base = shop.start()
    print(f"Local demo shop: {base}   needle: 1499\n")
    results = []
    try:
        for label, path in CASES:
            print(f"... {path}", flush=True)
            results.append((label, path, triage(base + path, "1499", use_browser=True)))
    finally:
        server.shutdown()

    print(f"\n{'page':18} {'expected':18} {'got':9} {'requests':9} detail")
    for label, path, v in results:
        detail = f"{v.speedup:.0f}x faster than the browser" if v.speedup else ""
        print(f"{path:18} {label:18} {v.layer:9} {v.requests_used:<9} {detail}")
    hidden = next(v for _, p, v in results if p == "/p/hidden")
    print("\n" + "=" * 70 + "\n" + report.to_markdown(hidden))
    expected = ["L1", "L2", "L3", "L4", "refused"]
    return 0 if [v.layer for _, _, v in results] == expected else 1


if __name__ == "__main__":
    sys.exit(main())
