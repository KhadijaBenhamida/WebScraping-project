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


def post(base, payload, headers=None):
    request = urllib.request.Request(base + "/run", json.dumps(payload).encode(), method="POST",
                                     headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(request) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)


def test_page_is_served(base):
    with urllib.request.urlopen(base + "/") as response:
        assert response.status == 200 and b"Hidden API Finder" in response.read()


def test_another_website_cannot_use_the_tool(base):
    payload = {"url": "http://127.0.0.1:1/x", "needle": "1499"}
    assert post(base, payload, {"Origin": "http://evil.example"})[0] == 403        # cross-site request
    assert post(base, payload, {"Host": "evil.example"})[0] == 403                 # DNS-rebinding style
    assert post(base, payload, {"Content-Type": "text/plain"})[0] == 415           # forces a CORS preflight in browsers


def test_an_unexpected_error_gives_a_500_not_a_hanging_page(base, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("boom")
    monkeypatch.setattr(ui, "triage", broken)
    status, body = post(base, {"url": "http://127.0.0.1:1/x", "needle": "1499"})
    assert status == 500 and "boom" in body["error"]


def test_bad_inputs_are_refused_without_any_network(base):
    assert post(base, {"url": "file:///etc/passwd", "needle": "1499"})[0] == 400
    status, body = post(base, {"url": "http://127.0.0.1:1/x", "needle": "19"})
    assert status == 400 and "Bad needle" in body["error"]


# ---------- the options of the interface reach the tool ----------
def test_every_option_is_in_the_page_and_every_example_has_an_expected_shape(base):
    with urllib.request.urlopen(base + "/") as response:
        page = response.read().decode("utf-8")
    for control in ('id="clicks"', 'id="key"', 'id="terms"', 'id="browser"', "Click a button first"):
        assert control in page
    assert page.count("LOCAL +") >= 1                                  # the local L4 test page is still offered
    assert "Examples, in the order of the talk" in page and "Local demo shop (safe" not in page


def test_options_are_passed_to_the_triage(monkeypatch):
    seen = {}

    def fake(url, needle, **kwargs):
        seen.update(kwargs)
        raise RuntimeError("stop here")
    monkeypatch.setattr(ui, "triage", fake)
    ui.run_triage({"url": "http://127.0.0.1:1/x", "needle": "tag_name", "match": "key", "terms": True,
                   "clicks": "#a\n\n  #b  \n#c\n#d\n#e\n#f\n#g"})
    assert seen["match"] == "key" and seen["check_terms"] is True and seen["use_browser"] is True
    assert seen["clicks"] == ["#a", "#b", "#c", "#d", "#e", "#f"]       # blank lines dropped, at most 6 lines
    ui.run_triage({"url": "http://127.0.0.1:1/x", "needle": "1499", "match": "nonsense"})
    assert seen["match"] == "value" and seen["use_browser"] is False and not seen["clicks"]


def test_the_ladder_knows_every_verdict_the_tool_can_return():
    from finder import triage as triage_module
    for layer in list(triage_module.RECOMMENDATION) + ["refused", "error", "L1", "L2", "L3", "api_direct"]:
        if layer in ("L2_raw",):
            continue
        assert layer in ui.STATES, f"the interface has no ladder for {layer!r}"


def test_a_full_run_through_the_interface_with_the_local_shop(base, monkeypatch):
    from finder import config
    monkeypatch.setattr(config, "DELAY_SECONDS", 0)
    shop_server, shop_url = __import__("demo.shop", fromlist=["start"]).start()
    try:
        status, body = post(base, {"url": shop_url + "/p/static", "needle": "1499"})
        assert status == 200 and body["layer"] == "L1" and "span.price" in body["python_code"]
        status, body = post(base, {"url": shop_url + "/api/keys", "needle": "tag_name", "match": "key"})
        assert status == 200 and body["layer"] == "api_direct" and body["json_path"] == "release.tag_name"
        status, body = post(base, {"url": shop_url + "/p/withterms", "needle": "1499", "terms": True})
        assert status == 200 and body["terms_verdict"] == "prohibits"
        status, body = post(base, {"url": shop_url + "/go-login", "needle": "1499"})
        assert body["layer"] == "login_wall" and body["ladder"][0]["state"] == "stop"
    finally:
        shop_server.shutdown()


# ---------- version 0.4: official doors and the presentation page ----------
def test_the_page_is_the_lab_with_the_doors_option_and_no_tour_or_scoreboard(base):
    with urllib.request.urlopen(base + "/") as response:
        page = response.read().decode("utf-8")
    for needle in ('id="doors"', "nytimes.com", "no captcha solved", "official door"):
        assert needle in page
    for gone in ("Guided tour", "Scoreboard", 'id="tour"', "SCENES", "runscene"):
        assert gone not in page                                        # removed on purpose


def test_doors_option_reaches_the_triage_and_the_ladder_gets_a_sixth_step(monkeypatch):
    seen = {}

    def fake(url, needle, **kwargs):
        seen.update(kwargs)
        raise RuntimeError("stop here")
    monkeypatch.setattr(ui, "triage", fake)
    ui.run_triage({"url": "http://127.0.0.1:1/x", "needle": "1499", "doors": True})
    assert seen["find_doors"] is True
    ui.run_triage({"url": "http://127.0.0.1:1/x", "needle": "1499"})
    assert seen["find_doors"] is False
    rows = ui.ladder("official_feed", "found")
    assert len(rows) == 6 and rows[0]["state"] == "stop" and rows[5] == {"id": "Door", "label": ui.DOOR_LABEL[1], "state": "found"}
    assert len(ui.ladder("blocked")) == 5


def test_blocked_page_then_feed_through_the_interface(base, monkeypatch):
    from finder import config
    monkeypatch.setattr(config, "DELAY_SECONDS", 0)
    shop_server, shop_url = __import__("demo.shop", fromlist=["start"]).start()
    try:
        status, body = post(base, {"url": shop_url + "/p/blocked", "needle": "1499", "doors": True})
        assert status == 200 and body["layer"] == "official_feed" and body["ladder"][-1]["state"] == "found"
        status, body = post(base, {"url": shop_url + "/p/blocked", "needle": "1499"})
        assert body["layer"] == "blocked" and len(body["ladder"]) == 5
    finally:
        shop_server.shutdown()


# ---------- version 0.4.5: watching the browser window ----------
def _call_capture(url, needle, kw):
    try:
        kw["capture_fn"](url, needle)
    except RuntimeError:
        pass
    from finder.triage import Verdict
    return Verdict(url, needle, "L3_L4", "x", [], [], None, 0)


def test_show_the_window_reaches_the_browser_when_a_screen_exists(monkeypatch):
    seen = {}
    monkeypatch.setattr(ui, "window_possible", lambda: True)
    monkeypatch.setattr(ui.l3_network, "capture", lambda u, n, **kw: seen.update(kw) or (_ for _ in ()).throw(RuntimeError("stop")))
    monkeypatch.setattr(ui, "triage", lambda url, needle, **kw: _call_capture(url, needle, kw))
    status, body = ui.run_triage({"url": "http://127.0.0.1:1/x", "needle": "1499", "browser": True, "show": True})
    assert status == 200 and seen["headless"] is False
    assert not any("No screen" in w for w in body["warnings"])


def test_show_the_window_is_ignored_with_a_warning_when_there_is_no_screen(monkeypatch):
    seen = {}
    monkeypatch.setattr(ui, "window_possible", lambda: False)             # Docker, a Linux server
    monkeypatch.setattr(ui.l3_network, "capture", lambda u, n, **kw: seen.update(kw) or (_ for _ in ()).throw(RuntimeError("stop")))
    monkeypatch.setattr(ui, "triage", lambda url, needle, **kw: _call_capture(url, needle, kw))
    status, body = ui.run_triage({"url": "http://127.0.0.1:1/x", "needle": "1499", "browser": True, "show": True})
    assert status == 200 and seen["headless"] is True                    # ran invisibly instead of failing
    assert any("No screen" in w for w in body["warnings"])


def test_window_possible_depends_on_the_screen_only_on_linux(monkeypatch):
    monkeypatch.setattr(ui.os, "name", "posix")
    monkeypatch.setattr(ui.sys, "platform", "linux")
    monkeypatch.delenv("DISPLAY", raising=False)
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    assert ui.window_possible() is False
    monkeypatch.setenv("DISPLAY", ":0")
    assert ui.window_possible() is True
    monkeypatch.setattr(ui.os, "name", "nt")
    monkeypatch.delenv("DISPLAY")
    assert ui.window_possible() is True


def test_version_endpoint_says_whether_a_window_can_open(base):
    with urllib.request.urlopen(base + "/version") as response:
        data = json.load(response)
    assert data["version"] and isinstance(data["window"], bool)


def test_the_page_offers_examples_that_tick_the_show_window_option(base):
    with urllib.request.urlopen(base + "/") as response:
        page = response.read().decode("utf-8")
    assert "Examples, in the order of the talk" in page and page.count("show: 1") == 2
    assert '$("#show").checked = !!o.show' in page                      # an example can now tick it
