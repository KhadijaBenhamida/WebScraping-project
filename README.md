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

Work in progress, built part by part. See [docs/PLAN.md](docs/PLAN.md) for the full roadmap.

- [x] Project skeleton
- [x] Legal gate (`robots.txt`)
- [x] Needle matching, L1 (HTML) and L2 (embedded JSON)
- [x] Triage pipeline and CLI
- [ ] L3 (Chrome network log) and replay with `requests`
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

## Usage

```powershell
python -m finder https://shop.example/product/1 --needle 1499
python -m finder https://shop.example/product/1 --needle 1499 --json
```

Exit code: 0 found in L1/L2, 2 refused by robots.txt, 3 not found here or error, 64 bad needle.
L3 and L4 are not built yet: for now the tool says the value needs a closer look.
