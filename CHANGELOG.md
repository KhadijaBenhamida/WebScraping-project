# Changelog

## 0.2.0 - from a course project to a usable tool

Added
- Ready-to-run Python script for every useful verdict (L1, L2, API), plus a `curl` line for APIs. The scripts are
  executed in the test-suite and in the live campaign, not only generated.
- L1 gives a CSS selector that was checked against the page (and says how many elements it selects).
- `blocked` verdict: a Cloudflare / captcha / Akamai-style page is recognised (HTTP answer or rendered page) and the
  run stops. The browser is not opened against a wall.
- `L3_post`: a hidden POST API is reported with its script but never sent.
- Paging parameters of an API address, feeds (RSS/Atom/JSON) and robots.txt sitemaps as free hints.
- Batch mode (`--batch file.csv --out results.json|csv|md`).
- Command `apifinder` (pip-installable), `--version`, `--contact`, `--delay`, `--timeout`, `--max-requests`.
- robots.txt is read once per site per session; one polite retry after a timeout / 502 / 503 / 504 (`Retry-After`
  honoured, max 30 s).
- Browser step: eager page load, one scroll to the bottom for lazy lists.
- MIT licence.

Changed
- The User-Agent now carries the version and a contact (`+project URL`, or yours).
- `<title>` counts as page text in L1 (example.com writes its heading with JavaScript).

## 0.1.0
First version: legal gate, L1, L2, L3, L4, benchmark, local demo shop, visual page, CI.
