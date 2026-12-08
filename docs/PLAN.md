# Roadmap

Each part below is one push to GitHub.

1. **Skeleton**: repo layout, README, plan, `.gitignore`, dependencies.
2. **Legal gate**: `config.py` (honest User-Agent, timeouts, limits, allowlist) and `legal.py` (`robots.txt`), with tests.
3. **Needle matching, L1 and L2**: find a visible value in the HTML text, then in embedded JSON (JSON path as evidence), with tests.
4. **Triage pipeline and CLI**: legal gate, then L1, then L2, then a report. `python -m finder <url> --needle 1499`.
5. **Benchmark and CI**: ground-truth table, evaluation script, GitHub Actions running the tests.
6. **L3, Chrome network log (Selenium + CDP)**: explicit waits, XHR/Fetch candidates, search the bodies for the needle, rank.
7. **L4, replay with `requests`**: minimal headers, compare body (not only status), measure speed against the browser.
8. **Report and script generator**: JSON and Markdown report, a starter extractor script.
9. **Evaluation and polish**: accuracy table, failure analysis, "what could break", demo.

## Design notes

- The **needle** idea: instead of guessing which field is the price, the user gives a value visible on the page and
  the tool finds where it lives. Prices are normalised (`1,499.00`, `1 499`, `1499`) but `14.99` never matches `1499`.
- Cheapest layer first. Every verdict carries **evidence** (a text snippet or a JSON path).
- Tests never touch the internet: they use small saved fixtures and a fake session.
