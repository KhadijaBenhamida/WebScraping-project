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


NO_WAIT = lambda seconds: None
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
    assert not legal.check("https://shop.example/x", FakeSession(FakeResponse(503)), sleep=NO_WAIT).allowed
    assert not legal.check("https://shop.example/x", FakeSession(FakeResponse(403)), sleep=NO_WAIT).allowed


def test_network_error_refuses():
    decision = legal.check("https://shop.example/x", FakeSession(error=requests.ConnectionError()), sleep=NO_WAIT)
    assert not decision.allowed and "refusing" in decision.reason


class FlakySession:
    """Fails (or answers 503) the first `failures` times, then gives robots.txt."""
    def __init__(self, failures, how="timeout"):
        self.failures, self.how, self.asked = failures, how, 0

    def get(self, url, timeout=None, headers=None):
        self.asked += 1
        if self.asked <= self.failures:
            if self.how == "timeout":
                raise requests.Timeout()
            return FakeResponse(503)
        return FakeResponse(200, ROBOTS)


def test_one_timeout_is_retried_once_then_it_works():
    session = FlakySession(1)
    assert legal.check("https://shop.example/x", session, sleep=NO_WAIT).allowed
    assert session.asked == 2


def test_a_503_is_retried_once_but_two_failures_still_refuse():
    assert legal.check("https://shop.example/x", FlakySession(1, "503"), sleep=NO_WAIT).allowed
    session = FlakySession(5, "503")
    assert not legal.check("https://shop.example/x", session, sleep=NO_WAIT).allowed
    assert session.asked == 2                                           # never hammers: 1 try + 1 retry


def test_robots_is_read_once_per_site_per_session():
    session = FakeSession(FakeResponse(200, ROBOTS))
    assert legal.check("https://shop.example/a", session).allowed
    assert legal.check("https://shop.example/b", session).allowed
    assert not legal.check("https://shop.example/private/c", session).allowed       # same rules, no second download
    assert session.asked == ["https://shop.example/robots.txt"]
    legal.check("https://other.example/a", session)
    assert len(session.asked) == 2                                                  # another site: its own robots.txt


def test_sitemap_lines_are_collected():
    robots = "User-agent: *\nDisallow: /x\nSitemap: https://shop.example/sitemap.xml\n"
    decision = legal.check("https://shop.example/a", FakeSession(FakeResponse(200, robots)))
    assert decision.sitemaps == ["https://shop.example/sitemap.xml"]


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
