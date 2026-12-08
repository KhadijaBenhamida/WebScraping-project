"""Layer 3, offline: a saved performance log and a fake driver. No browser needed."""
import base64
import json

from finder import l3_network as l3
from finder.needle import Needle


def event(method, **params):
    return {"message": json.dumps({"message": {"method": method, "params": params}})}


LOG = [
    event("Network.requestWillBeSent", requestId="1", type="Document",
          request={"url": "http://s/p", "method": "GET", "headers": {}}),
    event("Network.responseReceived", requestId="1", type="Document", response={"status": 200, "mimeType": "text/html"}),
    event("Network.requestWillBeSent", requestId="2", type="Fetch",
          request={"url": "http://s/api/product/42", "method": "GET", "headers": {"X-Requested-With": "fetch"}}),
    event("Network.responseReceived", requestId="2", type="Fetch", response={"status": 200, "mimeType": "application/json"}),
    event("Network.requestWillBeSent", requestId="3", type="XHR",
          request={"url": "http://s/track?e=view", "method": "POST", "headers": {}, "postData": "{}"}),
    event("Network.responseReceived", requestId="3", type="XHR", response={"status": 204, "mimeType": ""}),
    event("Network.requestWillBeSent", requestId="4", type="Image", request={"url": "http://s/a.png", "method": "GET"}),
    event("Network.responseReceived", requestId="4", type="Image", response={"status": 200, "mimeType": "image/png"}),
    event("Network.requestWillBeSent", requestId="5", type="Fetch", request={"url": "http://s/never", "method": "GET"}),
    {"message": "not json"},
]


def test_parse_keeps_only_answered_xhr_and_fetch():
    candidates = l3.parse_performance_log(LOG)
    assert [c.url for c in candidates] == ["http://s/api/product/42", "http://s/track?e=view"]
    assert candidates[0].request_headers == {"X-Requested-With": "fetch"}
    assert candidates[1].method == "POST" and candidates[1].post_data == "{}"


def test_analyze_json_body_gives_the_path():
    c = l3.Candidate("u", "GET", 200, "application/json")
    l3.analyze_body(c, '{"product":{"price":1499}}', Needle("1499"))
    assert c.body_has_needle and c.json_paths == ["product.price"]


def test_analyze_text_body_and_miss():
    c = l3.Candidate("u", "GET", 200, "text/html")
    l3.analyze_body(c, "<b>1,499</b>", Needle("1499"))
    assert c.body_has_needle and c.json_paths == []
    l3.analyze_body(c, '{"price": 14.99}', Needle("1499"))
    assert not c.body_has_needle


def test_rank_puts_replayable_json_with_needle_first():
    a = l3.Candidate("http://s/track", "POST", 200, "application/json", body_has_needle=True)
    b = l3.Candidate("http://s/api/long/url/x", "GET", 200, "application/json", body_has_needle=True)
    c = l3.Candidate("http://s/a", "GET", 200, "application/json")
    d = l3.Candidate("http://s/api/p", "GET", 200, "application/json", body_has_needle=True)
    assert l3.rank([a, b, c, d]) == [d, b, a, c]


class FakeDriver:
    def __init__(self, texts, bodies, log=LOG):
        self.texts, self.bodies, self.log, self.quit_called, self.opened = list(texts), bodies, log, False, None

    def get(self, url):
        self.opened = url

    def execute_script(self, script):
        return self.texts.pop(0) if len(self.texts) > 1 else self.texts[0]

    def get_log(self, kind):
        return self.log

    def execute_cdp_cmd(self, cmd, params):
        body = self.bodies.get(params["requestId"])
        if body is None:
            raise RuntimeError("No resource with given identifier")
        return {"body": base64.b64encode(body.encode()).decode(), "base64Encoded": True}

    def quit(self):
        self.quit_called = True


def test_capture_waits_then_finds_the_hidden_api():
    driver = FakeDriver(["loading", "loading", "Polo ₹ 1,499"], {"2": '{"price":1499}', "3": ""})
    result = l3.capture("http://s/p", Needle("1499"), driver_factory=lambda: driver, sleep=lambda s: None)
    assert result.needle_in_rendered and result.error is None
    assert result.candidates[0].url == "http://s/api/product/42" and result.candidates[0].body_has_needle
    assert driver.quit_called                                         # always closed


def test_capture_times_out_when_needle_never_shows_and_still_quits():
    driver = FakeDriver(["nothing"], {"2": "{}"})
    result = l3.capture("http://s/p", Needle("1499"), wait_seconds=0, driver_factory=lambda: driver, sleep=lambda s: None)
    assert not result.needle_in_rendered and not any(c.body_has_needle for c in result.candidates)
    assert driver.quit_called


def test_capture_reports_browser_errors_instead_of_crashing():
    def broken():
        raise RuntimeError("no Chrome or Edge found")
    result = l3.capture("http://s/p", Needle("1499"), driver_factory=broken)
    assert result.error and "no Chrome" in result.error
