"""Tests of the legal gate. No internet: a fake session answers instead."""
import requests

from finder import legal


class FakeResponse:
    def __init__(self, status_code=200, text=""):
        self.status_code = status_code
        self.text = text


class FakeSession:
    def __init__(self, response=None, error=None):
        self.response, self.error, self.asked = response, error, []

    def get(self, url, timeout=None, headers=None):
        self.asked.append(url)
        if self.error:
            raise self.error
        return self.response


ROBOTS = "User-agent: *\nDisallow: /private\nCrawl-delay: 3\n"


def test_robots_url():
    assert legal.robots_url("https://shop.example/a/b?x=1") == "https://shop.example/robots.txt"


def test_allowed_path_and_crawl_delay():
    session = FakeSession(FakeResponse(200, ROBOTS))
    decision = legal.check("https://shop.example/product/1", session)
    assert decision.allowed and decision.crawl_delay == 3.0
    assert session.asked == ["https://shop.example/robots.txt"]


def test_disallowed_path():
    decision = legal.check("https://shop.example/private/page", FakeSession(FakeResponse(200, ROBOTS)))
    assert not decision.allowed and "disallowed" in decision.reason


def test_specific_agent_rule_is_obeyed():
    robots = "User-agent: ApiFinder\nDisallow: /\n"
    assert not legal.check("https://shop.example/x", FakeSession(FakeResponse(200, robots))).allowed


def test_missing_robots_means_no_rule():
    assert legal.check("https://shop.example/x", FakeSession(FakeResponse(404))).allowed


def test_server_error_refuses():
    assert not legal.check("https://shop.example/x", FakeSession(FakeResponse(503))).allowed
    assert not legal.check("https://shop.example/x", FakeSession(FakeResponse(403))).allowed


def test_network_error_refuses():
    decision = legal.check("https://shop.example/x", FakeSession(error=requests.ConnectionError()))
    assert not decision.allowed and "refusing" in decision.reason


def test_invalid_url_refuses_without_network():
    session = FakeSession(FakeResponse(200, ""))
    assert not legal.check("not a url", session).allowed
    assert not legal.check("ftp://shop.example/x", session).allowed
    assert session.asked == []


def test_terms_reviewed_only_for_allowlisted_hosts():
    ok = FakeSession(FakeResponse(200, ""))
    assert legal.check("http://127.0.0.1:8000/products", ok).terms_reviewed
    assert not legal.check("https://shop.example/x", ok).terms_reviewed
