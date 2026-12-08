"""Real browser, local demo shop. Opt-in:  $env:RUN_BROWSER_TESTS=1; python -m pytest tests/test_demo_integration.py"""
import os

import pytest

from demo import shop
from finder.triage import triage

pytestmark = pytest.mark.skipif(os.environ.get("RUN_BROWSER_TESTS") != "1", reason="set RUN_BROWSER_TESTS=1 (needs Chrome or Edge)")


@pytest.fixture(scope="module")
def base():
    server, url = shop.start()
    yield url
    server.shutdown()


@pytest.mark.parametrize("path, layer", [("/p/static", "L1"), ("/p/embedded", "L2"), ("/p/hidden", "L3"),
                                         ("/p/browseronly", "L4"), ("/private/page", "refused")])
def test_each_page_lands_in_its_layer(base, path, layer):
    assert triage(base + path, "1499", use_browser=True).layer == layer


def test_hidden_api_details(base):
    verdict = triage(base + "/p/hidden", "1499", use_browser=True)
    assert verdict.endpoint.endswith("/api/product/42")
    assert list(verdict.headers) == ["X-Requested-With"]
    assert verdict.speedup and verdict.speedup > 1


# ---------- the former limits, in a real browser ----------
def test_a_value_behind_a_click_is_found_with_a_read_only_click(base):
    shop.Handler.posts.clear()
    assert triage(base + "/p/click", "1499", use_browser=True).layer in ("L4", "not_found")      # without the click
    verdict = triage(base + "/p/click", "1499", clicks=["#show"])
    assert verdict.layer == "L3" and verdict.endpoint.endswith("/api/product/42")
    assert any(e.startswith("Clicked") for e in verdict.evidence)
    assert shop.Handler.posts == []


def test_the_buy_button_and_the_navigating_link_are_never_clicked(base):
    shop.Handler.posts.clear()
    shop.Handler.seen.clear()
    verdict = triage(base + "/p/click", "1499", clicks=["#buy", "#nav", "#show"])
    assert shop.Handler.posts == []                                   # nothing was bought
    assert "/private/page" not in shop.Handler.seen                   # the forbidden link was not followed
    assert verdict.layer == "L3"                                      # the safe click still worked
    notes = " ".join(verdict.warnings)
    assert "#buy: not clicked" in notes and "#nav: not clicked" in notes


def test_cents_in_a_hidden_api_are_found_in_a_real_browser(base):
    verdict = triage(base + "/p/hidden-cents", "24.90", use_browser=True)
    assert verdict.layer == "L3" and verdict.endpoint.endswith("/api/cents")
    assert any("WHOLE CENTS" in w for w in verdict.warnings)


def test_match_key_in_a_real_browser(base):
    verdict = triage(base + "/p/hidden-cents", "price", use_browser=True, match="key")
    assert verdict.layer == "L3" and verdict.endpoint.endswith("/api/cents")
