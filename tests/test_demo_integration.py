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
