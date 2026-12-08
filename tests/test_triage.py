"""The whole triage, offline: a fake session answers by URL."""
import json

import pytest
import requests

from finder import report
from finder.cli import main
from finder.triage import triage

ROBOTS_OK = "User-agent: *\nDisallow: /private\n"
VISIBLE = '<html><body><span class="price">₹ 1,499</span></body></html>'
EMBEDDED = '<html><body><script id="__NEXT_DATA__" type="application/json">{"p":{"price":1499}}</script></body></html>'
SHELL = '<html><body><div id="root"></div></body></html>'


class FakeResponse:
    def __init__(self, status_code=200, text=""):
        self.status_code, self.text = status_code, text


class FakeSession:
    """routes: url -> FakeResponse (or an exception to raise)."""
    def __init__(self, routes):
        self.routes, self.asked = routes, []

    def get(self, url, timeout=None, headers=None, **kwargs):
        self.asked.append(url)
        result = self.routes[url]
        if isinstance(result, Exception):
            raise result
        return result


def run(page_html=None, robots=None, page_status=200, url="https://shop.example/p/1", needle="1499"):
    routes = {"https://shop.example/robots.txt": robots or FakeResponse(200, ROBOTS_OK),
              url: FakeResponse(page_status, page_html or "")}
    session = FakeSession(routes)
    return triage(url, needle, session, sleep=lambda s: None), session


def test_layer_1_wins_first():
    verdict, session = run(VISIBLE)
    assert verdict.layer == "L1" and verdict.requests_used == 2
    assert session.asked == ["https://shop.example/robots.txt", "https://shop.example/p/1"]
    assert "span.price" in verdict.evidence[0]


def test_layer_2_when_only_embedded():
    verdict, _ = run(EMBEDDED)
    assert verdict.layer == "L2" and "p.price" in verdict.evidence[0]


def test_not_in_html_goes_to_next_layers():
    verdict, _ = run(SHELL)
    assert verdict.layer == "L3_L4"


def test_refused_by_robots_means_the_page_is_never_downloaded():
    verdict, session = run(VISIBLE, url="https://shop.example/private/p")
    assert verdict.layer == "refused"
    assert session.asked == ["https://shop.example/robots.txt"]


def test_block_is_a_stop_signal():
    verdict, _ = run("blocked", page_status=403)
    assert verdict.layer == "error" and "stop" in verdict.recommendation


def test_download_error_is_reported():
    routes = {"https://shop.example/robots.txt": FakeResponse(200, ROBOTS_OK),
              "https://shop.example/p/1": requests.Timeout()}
    verdict = triage("https://shop.example/p/1", "1499", FakeSession(routes), sleep=lambda s: None)
    assert verdict.layer == "error"


def test_warns_when_terms_not_reviewed():
    verdict, _ = run(VISIBLE)
    assert any("Terms of use" in w for w in verdict.warnings)


def test_polite_pause_before_the_page():
    pauses = []
    routes = {"https://shop.example/robots.txt": FakeResponse(200, "User-agent: *\nCrawl-delay: 5\n"),
              "https://shop.example/p/1": FakeResponse(200, VISIBLE)}
    triage("https://shop.example/p/1", "1499", FakeSession(routes), sleep=pauses.append)
    assert pauses == [5.0]


def test_dangerous_needle_raises():
    with pytest.raises(ValueError):
        triage("https://shop.example/p/1", "19", FakeSession({}), sleep=lambda s: None)


def test_reports():
    verdict, _ = run(EMBEDDED)
    assert "Layer 2" in report.to_markdown(verdict)
    assert json.loads(report.to_json(verdict))["layer"] == "L2"


def test_cli_bad_needle_exit_code(capsys):
    assert main(["https://shop.example/p/1", "--needle", "19"]) == 64
    assert "Bad needle" in capsys.readouterr().err
