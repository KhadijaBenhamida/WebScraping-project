"""The campaign analysis: it only reads the saved tables, it never sends a request."""
import xml.etree.ElementTree as ET

from benchmark import analyse

TABLE = """| # | URL | needle | expected | got | ok | code | req | s | detail |
|---|---|---|---|---|---|---|---|---|---|
| 1 | http://books.toscrape.com/ | 51.77 | L1 | L1 | yes | ok | 2 | 6 | CSS selector: p.price_color |
| 2 | https://www.google.com/search?q=x | x | refused | refused | yes | - | 1 | 1 | robots.txt disallows /search |
| 3 | https://shop.example/p | 1499 | L3|L4|not_found | L3 | yes | ok | 5 | 24 | Headers: none | extra |
| 4 | https://news.example/ | Trump | ? | blocked | ? | - | 2 | 3 | captcha |
"""


def test_columns_are_found_even_when_the_expected_cell_contains_a_pipe():
    rows = analyse.parse_results(TABLE)
    assert [r["got"] for r in rows] == ["L1", "refused", "L3", "blocked"]
    assert rows[2]["expected"] == "L3|L4|not_found" and rows[2]["requests"] == 5 and rows[2]["code"] == "ok"


def test_summary_counts_families_and_real_sites():
    s = analyse.summarise(analyse.parse_results(TABLE))
    assert s["urls"] == 4 and s["practice"] == 1 and s["real"] == 3        # books.toscrape.com is a practice site
    assert s["families"] == {"open": 1, "no": 2, "browser": 1}
    assert s["requests"] == 10 and s["refused_cost"] == {1: 1} and s["scripts_run"] == 2
    assert s["scored"] == 3 and s["as_expected"] == 3


def test_the_saved_campaign_is_read_completely():
    rows = analyse.load()
    assert len(rows) == 184 and [r["id"] for r in rows] == list(range(1, 185))
    assert sum(r["requests"] for r in rows) == 412
    assert all(r["got"] in analyse.OUTCOMES for r in rows)                 # every verdict has a plain-words label


def test_report_and_chart_are_written_from_the_numbers():
    s = analyse.summarise(analyse.load())
    report = analyse.to_markdown(s)
    assert "**184 URLs**" in report and "**412 HTTP requests**" in report
    svg = ET.fromstring(analyse.to_svg(s))                                  # valid XML
    assert svg.tag.endswith("svg") and "robots.txt says no" in analyse.to_svg(s)
