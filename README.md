# Hidden API Finder

A triage tool for web scraping. Give it a **URL** and a **needle** (a value you can see on the page, such as a
price or a title). It tells you the **cheapest way** to get that data, trying the layers from cheapest to most
expensive and stopping at the first one that works.

| Layer | Where the needle is found | Verdict |
|---|---|---|
| L0 | Legal gate: `robots.txt` must allow the URL | stop if refused |
| L1 | In the raw HTML text | `requests` + BeautifulSoup is enough |
| L2 | In embedded data (JSON-LD, `__NEXT_DATA__`, ...) | parse this JSON blob |
| L3 | In a response to a call the page makes (Chrome network log) | call this API directly |
| L4 | Only in the rendered page | a real browser is needed |

The idea comes from the course rule: *check the cheapest source first, use a browser last.*

## Status

Work in progress, built part by part. **Checkpoint for review: [CHECKPOINT.md](CHECKPOINT.md)** and the [presentation guide](docs/PRESENTATION_GUIDE.md); to test real sites: [TESTING_REAL_WEBSITES.md](docs/TESTING_REAL_WEBSITES.md) (live demo: `python -m demo.run_demo`). See [docs/PLAN.md](docs/PLAN.md) for the full roadmap.

- [x] Project skeleton
- [x] Legal gate (`robots.txt`)
- [x] Needle matching, L1 (HTML) and L2 (embedded JSON)
- [x] Triage pipeline and CLI
- [x] L3 (browser network log) and L4 (replay with `requests`), demo shop
- [x] Benchmark (offline) and CI

## Rules this project follows

- Honest User-Agent, in the browser too. No stealth plugins, no CAPTCHA solving, no proxy tricks.
- A timeout on every request and a pause between requests.
- `robots.txt` is checked before anything else. Terms of use must be read by a human for each new site.
- Only sites that were reviewed are on the allowlist in `finder/config.py`.

## Setup

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m pytest
```

## Visual demo

```powershell
python -m demo.ui
```

Opens http://127.0.0.1:8900: type a URL and a value, click Run, and watch the layers light up (or use the demo-shop buttons).

## Usage

```powershell
python -m finder https://shop.example/product/1 --needle 1499
python -m finder https://shop.example/product/1 --needle 1499 --json
```

Exit code: 0 a layer found, 2 refused by robots.txt, 3 not found / error, 64 bad needle.
Add `--browser` to look for a hidden API (L3) and confirm with a replay (L4) when the value is not in the HTML.
