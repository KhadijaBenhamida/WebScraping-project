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


def allowed(robots, url):
    return legal.is_allowed(legal.parse_robots(robots), url)


def test_wildcard_rules_are_understood():
    robots = "User-agent: *\nDisallow: /search*\nDisallow: /*?sort=\nDisallow: /*.json$\n"
    assert not allowed(robots, "https://s.example/search/shoes")
    assert not allowed(robots, "https://s.example/p?sort=price")
    assert not allowed(robots, "https://s.example/data/x.json")
    assert allowed(robots, "https://s.example/data/x.json.html")       # "$" anchors the end
    assert allowed(robots, "https://s.example/product/1")


def test_longest_rule_wins_and_allow_wins_a_tie():
    robots = "User-agent: *\nDisallow: /shop\nAllow: /shop/public\n"
    assert allowed(robots, "https://s.example/shop/public/a")
    assert not allowed(robots, "https://s.example/shop/private")
    tie = "User-agent: *\nDisallow: /x\nAllow: /x\n"
    assert allowed(tie, "https://s.example/x")


def test_specific_group_beats_star_group_and_groups_are_separate():
    robots = ("User-agent: *\nDisallow: /a\n\nUser-agent: ApiFinder\nDisallow: /b\n\n"
              "User-agent: Other\nDisallow: /c\n")
    assert allowed(robots, "https://s.example/a") and not allowed(robots, "https://s.example/b")
    assert allowed(robots, "https://s.example/c")                      # the "Other" group is not ours


def test_several_user_agent_lines_share_one_group():
    robots = "User-agent: Bot1\nUser-agent: ApiFinder\nDisallow: /secret\n"
    assert not allowed(robots, "https://s.example/secret/1")


def test_empty_disallow_comments_and_crawl_delay():
    robots = "User-agent: *   # everyone\nDisallow:\nCrawl-delay: 4\n"
    assert allowed(robots, "https://s.example/anything")
    assert legal.parse_robots(robots).crawl_delay == 4.0


def test_disallow_everything():
    assert not allowed("User-agent: *\nDisallow: /\n", "https://s.example/")


def test_terms_reviewed_only_for_allowlisted_hosts():
    ok = FakeSession(FakeResponse(200, ""))
    assert legal.check("http://127.0.0.1:8000/products", ok).terms_reviewed
    assert not legal.check("https://shop.example/x", ok).terms_reviewed
