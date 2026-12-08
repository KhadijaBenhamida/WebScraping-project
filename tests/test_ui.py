import json
import urllib.error
import urllib.request

import pytest

from demo import ui


def test_ladder_states():
    states = lambda layer: [s["state"] for s in ui.ladder(layer)]
    assert states("L1") == ["ok", "found", "skip", "skip", "skip"]
    assert states("L3") == ["ok", "miss", "miss", "found", "skip"]
    assert states("refused")[0] == "stop"
    assert len(ui.ladder("anything-else")) == 5


@pytest.fixture(scope="module")
def base():
    server, url = ui.start(0)
    yield url
    server.shutdown()


def post(base, payload):
    request = urllib.request.Request(base + "/run", json.dumps(payload).encode(), method="POST")
    try:
        with urllib.request.urlopen(request) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)


def test_page_is_served(base):
    with urllib.request.urlopen(base + "/") as response:
        assert response.status == 200 and b"Hidden API Finder" in response.read()


def test_bad_inputs_are_refused_without_any_network(base):
    assert post(base, {"url": "file:///etc/passwd", "needle": "1499"})[0] == 400
    status, body = post(base, {"url": "http://127.0.0.1:1/x", "needle": "19"})
    assert status == 400 and "Bad needle" in body["error"]
