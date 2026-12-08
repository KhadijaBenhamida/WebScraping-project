"""Layer 4 (replay) and the browser layers inside the triage, offline."""
from finder import l4_replay
from finder.l3_network import CaptureResult, Candidate
from finder.needle import Needle
from finder.triage import triage

NEEDLE = Needle("1499")
BROWSER_HEADERS = {"User-Agent": "x", "Accept": "application/json", "X-Requested-With": "fetch", "Referer": "http://s/p",
                   "Cookie": "secret=1", "Authorization": "Bearer t", "sec-ch-ua": "x", "Accept-Encoding": "gzip"}


class R:
    def __init__(self, status_code=200, text=""):
        self.status_code, self.text = status_code, text


class ApiSession:
    """An API that answers 200 only if every header in `required` is sent."""
    def __init__(self, required=(), body='{"price": 1499}', fail_status=403):
        self.required, self.body, self.fail_status, self.calls = set(required), body, fail_status, []

    def get(self, url, timeout=None, headers=None, **kwargs):
        self.calls.append(dict(headers))
        if self.required <= set(headers):
            return R(200, self.body)
        return R(self.fail_status, "denied")


def candidate(method="GET", headers=None):
    return Candidate("http://s/api/p/42", method, 200, "application/json", request_headers=headers or BROWSER_HEADERS)


def run_replay(session, **kw):
    return l4_replay.replay(candidate(**kw), NEEDLE, session, sleep=lambda s: None, delay=0)


def test_works_with_only_the_honest_user_agent():
    session = ApiSession()
    result = run_replay(session)
    assert result.ok and result.headers == {} and result.requests_used == 1
    assert list(session.calls[0]) == ["User-Agent"]


def test_finds_the_minimal_headers():
    result = run_replay(ApiSession(required={"X-Requested-With"}))
    assert result.ok and list(result.headers) == ["X-Requested-With"]


def test_never_replays_cookies_tokens_or_browser_internals():
    session = ApiSession(required={"X-Requested-With"})
    run_replay(session)
    sent = {name.lower() for call in session.calls for name in call}
    assert not sent & {"cookie", "authorization", "sec-ch-ua", "accept-encoding"}


def test_needs_state_is_reported_not_forced():
    result = run_replay(ApiSession(required={"X-Secret-Token"}))
    assert not result.ok and "browser path" in result.note
    assert result.requests_used == 2                              # bare + browser's headers, then stop


def test_429_stops_at_once():
    session = ApiSession(required={"X"}, fail_status=429)
    result = run_replay(session)
    assert not result.ok and len(session.calls) == 1 and "429" in result.note


def test_a_200_without_the_value_is_not_a_success():
    assert not run_replay(ApiSession(body='{"price": 1}')).ok


def test_post_is_not_replayed():
    session = ApiSession()
    assert not run_replay(session, method="POST").ok and session.calls == []


def test_budget_is_respected():
    session = ApiSession(required={"X-Requested-With"})
    result = l4_replay.replay(candidate(), NEEDLE, session, sleep=lambda s: None, max_requests=2, delay=0)
    assert result.requests_used <= 3 and result.ok                # stops pruning; remaining headers still work


# ----- the browser layers inside the triage -----

PAGE_ROBOTS = "User-agent: *\nAllow: /\n"
SHELL = '<html><body><div id="root"></div></body></html>'


class PageSession:
    def get(self, url, timeout=None, headers=None, **kwargs):
        return R(200, PAGE_ROBOTS if url.endswith("robots.txt") else SHELL)


def go(capture, replay=None):
    return triage("https://shop.example/p/1", "1499", PageSession(), sleep=lambda s: None, use_browser=True,
                  capture_fn=lambda u, n: capture, replay_fn=replay)


def good_candidate():
    c = candidate()
    c.body_has_needle, c.json_paths = True, ["price"]
    return c


def test_triage_l3_with_speedup():
    capture = CaptureResult([good_candidate()], True, 4.0, "edge")
    verdict = go(capture, lambda c, n, s, sl, m: l4_replay.ReplayResult(True, 200, 0.05, {"X-Requested-With": "fetch"}, 3))
    assert verdict.layer == "L3" and verdict.endpoint == "http://s/api/p/42"
    assert verdict.headers == {"X-Requested-With": "fetch"} and round(verdict.speedup) == 80
    assert verdict.requests_used == 2 + 1 + 1 + 3                 # robots, page, browser, API robots, replay


def test_api_forbidden_by_its_own_robots_is_never_called():
    class Session:
        def get(self, url, timeout=None, headers=None, **kwargs):
            if url == "https://shop.example/robots.txt":
                return R(200, "User-agent: *\nAllow: /\n")
            if url == "http://s/robots.txt":                       # the API lives on another host with its own rules
                return R(200, "User-agent: *\nDisallow: /api\n")
            return R(200, SHELL)

    def must_not_replay(*args):
        raise AssertionError("the forbidden API was called")

    capture = CaptureResult([good_candidate()], True, 3.0, "edge")
    verdict = triage("https://shop.example/p/1", "1499", Session(), sleep=lambda s: None, use_browser=True,
                     capture_fn=lambda u, n: capture, replay_fn=must_not_replay)
    assert verdict.layer == "api_forbidden" and verdict.endpoint == "http://s/api/p/42"
    assert any("NOT called" in e for e in verdict.evidence)


def test_replay_never_carries_cookies():
    from requests.cookies import RequestsCookieJar

    class CookieSession(ApiSession):
        def __init__(self):
            super().__init__()
            self.cookies = RequestsCookieJar()
            self.cookies.set("sid", "secret", domain="s")
            self.cookies_at_call = []

        def get(self, url, timeout=None, headers=None, **kwargs):
            self.cookies_at_call.append(len(self.cookies))
            return super().get(url, timeout, headers)

    session = CookieSession()
    assert run_replay(session).ok
    assert session.cookies_at_call == [0]


def test_triage_l4_when_only_the_rendered_page_has_it():
    verdict = go(CaptureResult([], True, 3.0, "edge"))
    assert verdict.layer == "L4"


def test_triage_l4_when_replay_fails_but_keeps_the_evidence():
    capture = CaptureResult([good_candidate()], True, 3.0, "edge")
    verdict = go(capture, lambda c, n, s, sl, m: l4_replay.ReplayResult(False, 403, note="needs a token", requests_used=2))
    assert verdict.layer == "L4" and any("needs a token" in e for e in verdict.evidence)


def test_triage_not_found_anywhere():
    assert go(CaptureResult([], False, 3.0, "edge")).layer == "not_found"


def test_triage_browser_error_is_an_error_verdict():
    assert go(CaptureResult(error="RuntimeError: no Chrome or Edge found")).layer == "error"


def test_browser_is_never_started_without_the_flag():
    def boom(u, n):
        raise AssertionError("browser started")
    verdict = triage("https://shop.example/p/1", "1499", PageSession(), sleep=lambda s: None, capture_fn=boom)
    assert verdict.layer == "L3_L4"
