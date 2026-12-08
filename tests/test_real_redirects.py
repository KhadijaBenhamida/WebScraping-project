"""Real HTTP redirects (requests against the local demo shop, no fakes, no internet)."""
import pytest

from demo import shop
from finder.triage import triage


@pytest.fixture(scope="module")
def base():
    server, url = shop.start()
    yield url
    server.shutdown()


def run(base, path):
    shop.Handler.seen.clear()
    return triage(base + path, "1499", sleep=lambda s: None)


def test_redirect_to_an_allowed_page_is_followed(base):
    verdict = run(base, "/go-ok")
    assert verdict.layer == "L1"
    assert any("Redirected to" in w for w in verdict.warnings)
    assert shop.Handler.seen == ["/robots.txt", "/go-ok", "/p/static"]      # same site: robots.txt is read once


def test_redirect_to_a_forbidden_page_never_fetches_it(base):
    verdict = run(base, "/go-private")
    assert verdict.layer == "refused" and "redirects" in verdict.recommendation
    assert "/private/page" not in shop.Handler.seen


def test_redirect_loop_stops(base):
    assert run(base, "/loop").layer == "error"
    assert shop.Handler.seen.count("/loop") <= 7                   # first request + max 5 redirects, then it gives up
