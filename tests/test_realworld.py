"""Real-world features, tested over REAL HTTP against the local shop (no internet, no fakes for the network):
bot-wall detection, retry, ready-to-run code (the generated scripts are EXECUTED), CSS selectors, paging hints,
feeds, batch mode, command line and configuration."""
import contextlib
import io
import json

import pytest
import requests

from demo import shop
from finder import batch, blocks, cli, config, hints, snippet
from finder.l1_html import search_html
from finder.l3_network import Candidate, CaptureResult
from finder.needle import Needle
from finder.triage import triage

NO_WAIT = lambda seconds: None


@pytest.fixture(scope="module")
def base():
    server, url = shop.start()
    yield url
    server.shutdown()


def run_code(code: str) -> str:
    """Execute a generated script and return what it printed."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        exec(compile(code, "<generated>", "exec"), {"__name__": "generated"})
    return out.getvalue().strip()


def fake_capture(candidate):
    return lambda url, needle: CaptureResult([candidate], False, 1.5, "fake-browser")


# ---------- bot walls ----------
def test_cloudflare_style_page_is_recognised_and_the_run_stops(base):
    verdict = triage(base + "/p/blocked", "1499", sleep=NO_WAIT, use_browser=True,
                     capture_fn=lambda u, n: pytest.fail("the browser must NOT be opened against a bot wall"))
    assert verdict.layer == "blocked" and "Cloudflare" in verdict.evidence[0]
    assert "never solves or bypasses" in verdict.recommendation


def test_a_plain_403_is_still_just_an_error(base):
    assert blocks.detect_block(403, {}, "<html>Forbidden</html>") is None


def test_a_big_normal_page_that_mentions_captcha_is_not_a_wall():
    page = "<html><body>" + "<p>lorem ipsum</p>" * 5000 + "<footer>we use a captcha, g-recaptcha</footer></body></html>"
    assert blocks.detect_block(200, {}, page) is None


def test_cloudflare_header_and_small_captcha_pages():
    assert blocks.detect_block(200, {"CF-Mitigated": "challenge"}, "x") == "Cloudflare challenge"
    assert blocks.detect_block(200, {}, "<div class='g-recaptcha'></div>") == "captcha"


def test_a_page_with_the_value_is_not_called_blocked_even_if_it_has_a_marker(base):
    html = "<html><body><span class='price'>1499</span><div class='g-recaptcha'></div></body></html>"

    class Session:
        def get(self, url, timeout=None, headers=None, allow_redirects=True):
            body = "User-agent: *\nAllow: /" if url.endswith("robots.txt") else html
            return type("R", (), {"status_code": 200, "text": body, "content": body.encode(), "headers": {}})()

    assert triage("http://x.test/p", "1499", session=Session(), sleep=NO_WAIT).layer == "L1"


# ---------- retry ----------
def test_a_503_is_retried_once_over_real_http(base):
    shop.Handler.flaky_calls = 0
    verdict = triage(base + "/p/flaky", "1499", sleep=NO_WAIT)
    assert verdict.layer == "L1" and shop.Handler.flaky_calls == 2
    assert verdict.requests_used == 3                         # robots.txt + the 503 + the retry


# ---------- ready-to-run code: executed, not just read ----------
def test_l1_script_runs_and_prints_the_value(base):
    verdict = triage(base + "/p/static", "1499", sleep=NO_WAIT)
    assert verdict.selector == "span.price"
    assert run_code(verdict.python_code) == "₹ 1,499"


def test_l1_selector_on_a_list_says_how_many_elements_it_selects(base):
    verdict = triage(base + "/p/many", "1499", sleep=NO_WAIT)
    assert verdict.selector == "ul#list > li.item > span.price"
    assert "selects 2 elements" in verdict.evidence[1]
    assert run_code(verdict.python_code).splitlines() == ["1499", "999"]       # the script loops over the whole list


def test_l2_script_runs_and_prints_the_value(base):
    verdict = triage(base + "/p/embedded", "1499", sleep=NO_WAIT)
    assert verdict.layer == "L2" and verdict.json_path == "offers.price"
    assert run_code(verdict.python_code) == "1499"


def test_api_direct_script_and_paging_hints(base):
    verdict = triage(base + "/api/list?page=2&limit=10", "Item 15", sleep=NO_WAIT)
    assert verdict.layer == "api_direct" and verdict.json_path == "items[4].name"
    assert verdict.params == ["page=2", "limit=10"]
    assert run_code(verdict.python_code) == "Item 15"
    assert verdict.curl.startswith("curl -s -H 'User-Agent:") and "/api/list?page=2&limit=10" in verdict.curl


def test_l3_script_uses_only_the_proven_headers_and_runs(base):
    candidate = Candidate(base + "/api/product/42", "GET", 200, "application/json",
                          request_headers={"X-Requested-With": "fetch", "Cookie": "secret=1", "Authorization": "Bearer x"},
                          body_has_needle=True, json_paths=["price"])
    verdict = triage(base + "/p/hidden", "1499", sleep=NO_WAIT, use_browser=True, capture_fn=fake_capture(candidate))
    assert verdict.layer == "L3" and verdict.headers == {"X-Requested-With": "fetch"}
    assert "secret" not in verdict.python_code and "Bearer" not in verdict.python_code
    assert run_code(verdict.python_code) == "1499"


def test_a_post_api_is_reported_with_its_script_but_never_sent(base):
    candidate = Candidate(base + "/api/product/42", "POST", 200, "application/json",
                          request_headers={"Content-Type": "application/json", "Cookie": "s=1"},
                          post_data='{"id": 42}', body_has_needle=True, json_paths=["price"])
    shop.Handler.seen.clear()
    verdict = triage(base + "/p/hidden", "1499", sleep=NO_WAIT, use_browser=True, capture_fn=fake_capture(candidate))
    assert verdict.layer == "L3_post" and verdict.method == "POST" and verdict.post_data == '{"id": 42}'
    assert "/api/product/42" not in shop.Handler.seen                 # the tool did not call it
    assert "requests.post(" in verdict.python_code and "Cookie" not in verdict.python_code
    assert "-X POST" in verdict.curl
    compile(verdict.python_code, "<generated>", "exec")


def test_window_variable_script_runs():
    html = "<html><script>window.__STATE__ = {\"cart\": {\"items\": [{\"price\": 2490}]}}; window.z = 1;</script></html>"
    code = snippet.python_code("L2", "http://127.0.0.1:9/x", source="window.__STATE__", path="cart.items[0].price")
    assert "raw_decode" in code
    namespace = {}
    fake = code.replace("requests.get(URL, headers=HEADERS, timeout=20).content", repr(html.encode()))
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        exec(compile(fake, "<generated>", "exec"), namespace)
    assert out.getvalue().strip() == "2490"


def test_javascript_variable_script_runs():
    html = ("<html><body><div data-x='1'></div><script>var other = 1;\n"
            "var data = [{\"text\": \"\\u201cThe world\\u201d\", \"author\": {\"name\": \"Einstein\"}}];</script></html>")
    code = snippet.python_code("L2", "http://127.0.0.1:9/x", source="var data", path="[0].author.name")
    fake = code.replace("requests.get(URL, headers=HEADERS, timeout=20).content", repr(html.encode()))
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        exec(compile(fake, "<generated>", "exec"), {})
    assert out.getvalue().strip() == "Einstein"


def test_curl_quotes_awkward_values():
    command = snippet.curl_command("https://x.test/a?q=it's", {"X-Note": "it's"})
    assert "'https://x.test/a?q=it'\\''s'" in command and "'X-Note: it'\\''s'" in command


# ---------- selectors ----------
def test_selector_uses_an_id_and_escapes_awkward_classes():
    html = ("<html><body><div id='main'><p class='md:flex a.b'>1,499</p></div><p>other</p></body></html>")
    hit = search_html(html, Needle("1499")).hits[0]
    assert hit.matches == 1 and hit.selector == r"p.md\:flex.a\.b"            # shortest unique, special characters escaped
    from bs4 import BeautifulSoup
    assert len(BeautifulSoup(html, "lxml").select(hit.selector)) == 1             # the selector really works


def test_attribute_value_gets_an_attribute_script(base):
    html = "<html><body><div class='card'><p data-price='777' class='p'>x</p></div></body></html>"
    hit = search_html(html, Needle("777")).hits[0]
    assert hit.attribute == "data-price"
    code = snippet.python_code("L1", "http://x/", selector=hit.selector, matches=hit.matches, attribute=hit.attribute)
    assert "element.get('data-price')" in code


# ---------- free hints ----------
def test_feed_alternative_is_found_without_extra_requests(base):
    verdict = triage(base + "/p/many", "1499", sleep=NO_WAIT)
    assert any("rss+xml alternative" in a and base + "/feed.xml" in a for a in verdict.alternatives)
    assert shop.Handler.seen.count("/p/many") >= 1


def test_hints_helpers():
    assert hints.pagination("https://a/api?page=3&q=x&limit=20") == ["page=3", "limit=20"]
    assert hints.alternatives("<html></html>", "https://a/", ["https://a/sitemap.xml"]) == \
        ["sitemap listed in robots.txt: https://a/sitemap.xml"]


# ---------- batch ----------
def test_batch_runs_many_rows_and_one_bad_row_does_not_stop_the_others(base, tmp_path):
    rows_file = tmp_path / "rows.csv"
    rows_file.write_text(
        f"url,needle,browser\n{base}/p/static,1499,\n{base}/p/embedded,1499,\n{base}/private/page,1499,\n"
        f"{base}/p/static,1,\n{base}/p/blocked,1499,\n", encoding="utf-8")
    rows = batch.read_rows(rows_file)
    verdicts = batch.run(rows, sleep=NO_WAIT)
    assert [v.layer for v in verdicts] == ["L1", "L2", "refused", "error", "blocked"]
    assert "Bad row" in verdicts[3].recommendation
    for name in ("out.json", "out.csv", "out.md"):
        batch.write(tmp_path / name, verdicts)
    data = json.loads((tmp_path / "out.json").read_text(encoding="utf-8"))
    assert len(data) == 5 and "python_code" in data[0]
    assert "span.price" in (tmp_path / "out.csv").read_text(encoding="utf-8-sig")
    assert "Batch triage: 5 page(s)" in (tmp_path / "out.md").read_text(encoding="utf-8")
    with pytest.raises(ValueError):
        batch.write(tmp_path / "out.txt", verdicts)


def test_batch_rejects_bad_files(tmp_path):
    empty = tmp_path / "e.csv"
    empty.write_text("url,needle\n", encoding="utf-8")
    with pytest.raises(ValueError):
        batch.read_rows(empty)
    wrong = tmp_path / "w.csv"
    wrong.write_text("link,value\nhttp://a,1\n", encoding="utf-8")
    with pytest.raises(ValueError):
        batch.read_rows(wrong)
    big = tmp_path / "b.csv"
    big.write_text("url,needle\n" + "http://a,123\n" * (batch.MAX_ROWS + 1), encoding="utf-8")
    with pytest.raises(ValueError):
        batch.read_rows(big)


# ---------- command line and configuration ----------
def test_cli_single_page_prints_code_and_exit_code(base, capsys, monkeypatch):
    monkeypatch.setattr(config, "DELAY_SECONDS", 0)
    assert cli.main([base + "/p/static", "--needle", "1499"]) == 0
    assert "span.price" in capsys.readouterr().out
    assert cli.main([base + "/private/page", "--needle", "1499"]) == 2
    assert cli.main([base + "/p/blocked", "--needle", "1499"]) == 2


def test_cli_argument_errors(capsys):
    assert cli.main([]) == 64
    assert cli.main(["http://x"]) == 64                                  # a URL without --needle
    assert cli.main(["http://x", "--needle", "1", "--batch", "f.csv"]) == 64
    assert cli.main(["http://x", "--needle", "123", "--delay", "0.1"]) == 64          # impolite delay refused
    assert cli.main(["--batch", "does-not-exist.csv"]) == 64


def test_cli_batch(base, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(config, "DELAY_SECONDS", 0)
    rows = tmp_path / "r.csv"
    rows.write_text(f"url,needle\n{base}/p/static,1499\n", encoding="utf-8")
    assert cli.main(["--batch", str(rows), "--out", str(tmp_path / "o.json")]) == 0
    assert (tmp_path / "o.json").exists()


def test_configure_contact_delay_and_limits(monkeypatch):
    monkeypatch.setattr(config, "USER_AGENT", config.USER_AGENT)
    monkeypatch.setattr(config, "DELAY_SECONDS", config.DELAY_SECONDS)
    monkeypatch.setattr(config, "CONTACT", config.CONTACT)
    config.configure(contact="me@example.org", delay=1.5)
    assert "me@example.org" in config.USER_AGENT and "ApiFinder" in config.USER_AGENT and config.DELAY_SECONDS == 1.5
    for bad in ({"delay": 0.2}, {"timeout": 0}, {"max_requests": 1}):
        with pytest.raises(ValueError):
            config.configure(**bad)


def test_the_user_agent_still_names_the_robot_for_robots_txt():
    from finder import legal
    assert legal.AGENT in config.USER_AGENT.lower()


# ---------- browser step: scroll once, notice a bot wall ----------
class FakeDriver:
    """A browser stand-in: the page text changes after a scroll (a lazy list), or shows a protection page."""
    _finder_browser = "fake"

    def __init__(self, before, after=None):
        self.text, self.after, self.scrolled = before, after, 0

    def get(self, url):
        pass

    def execute_script(self, script):
        if "scrollTo" in script:
            self.scrolled += 1
            if self.after is not None:
                self.text = self.after
            return None
        return self.text

    def get_log(self, kind):
        return []

    def quit(self):
        pass


def test_capture_scrolls_once_to_load_a_lazy_value():
    from finder import l3_network
    driver = FakeDriver("only the top", "the top and Item 29 at the bottom")
    result = l3_network.capture("http://x", Needle("Item 29"), wait_seconds=0.3, driver_factory=lambda: driver,
                                sleep=NO_WAIT)
    assert driver.scrolled == 1 and result.needle_in_rendered


def test_capture_gives_up_after_one_scroll_and_reports_a_wall():
    from finder import l3_network
    driver = FakeDriver("Just a moment... Checking your browser before accessing the site")
    result = l3_network.capture("http://x", Needle("1499"), wait_seconds=0.3, driver_factory=lambda: driver,
                                sleep=NO_WAIT)
    assert driver.scrolled == 1 and not result.needle_in_rendered and result.blocked == "Cloudflare challenge"


def test_triage_stops_when_the_browser_sees_a_wall(base):
    wall = CaptureResult([], False, 1.0, "fake", blocked="captcha")
    verdict = triage(base + "/p/browseronly", "9999", sleep=NO_WAIT, use_browser=True, capture_fn=lambda u, n: wall)
    assert verdict.layer == "blocked" and "captcha" in verdict.evidence[-1]


# ---------- found in the field (live campaign): HTML-fragment APIs, markup in scripts, Content-Signal ----------
class PageSession:
    """Serves a given robots.txt and a given page to triage(), no network."""
    def __init__(self, page, robots="User-agent: *\nAllow: /\n"):
        self.page, self.robots = page, robots

    def get(self, url, timeout=None, headers=None, allow_redirects=True):
        body = self.robots if url.endswith("robots.txt") else self.page
        kind = "text/plain" if url.endswith("robots.txt") else "text/html; charset=utf-8"
        return type("R", (), {"status_code": 200, "text": body, "content": body.encode(),
                              "headers": {"content-type": kind}})()


def test_an_api_that_answers_with_an_html_fragment_gets_a_working_script(base):
    candidate = Candidate(base + "/ajax/fragment", "GET", 200, "text/html", body_has_needle=True)   # no JSON path
    verdict = triage(base + "/p/hidden", "Chaz Kangeroo Hoodie", sleep=NO_WAIT, use_browser=True,
                     capture_fn=fake_capture(candidate))
    assert verdict.layer == "L3" and verdict.json_path == ""
    assert "BeautifulSoup" in verdict.python_code and "response.json()" not in verdict.python_code
    assert "Chaz Kangeroo Hoodie" in run_code(verdict.python_code)


def test_value_inside_html_markup_in_a_script_comes_with_a_warning():
    page = ("<html><body><div id='x'></div><script>$('#x').html(\"<div id='finish'><h4>Hello World!</h4></div>\");"
            "</script></body></html>")
    verdict = triage("http://x.test/p", "Hello World!", session=PageSession(page), sleep=NO_WAIT)
    assert verdict.layer == "L2" and any("markup written by a script" in w for w in verdict.warnings)


def test_value_in_a_plain_script_array_has_no_markup_warning():
    page = "<html><body><script>var data = [{\"text\": \"The world as we have created it\"}];</script></body></html>"
    verdict = triage("http://x.test/p", "world as we have created", session=PageSession(page), sleep=NO_WAIT)
    assert verdict.layer == "L2" and not any("markup" in w for w in verdict.warnings)


def test_content_signal_preferences_are_shown_as_a_warning():
    robots = "User-agent: *\nAllow: /\nContent-Signal: ai-train=no, search=yes\n"
    verdict = triage("http://x.test/p", "1499", session=PageSession("<p>1499</p>", robots), sleep=NO_WAIT)
    assert verdict.layer == "L1" and any("ai-train=no" in w for w in verdict.warnings)


# ---------- files and huge answers are not searched as pages ----------
def test_a_pdf_url_is_reported_as_a_file_not_searched(base):
    verdict = triage(base + "/file.pdf", "1499", sleep=NO_WAIT)
    assert verdict.layer == "error" and "file (application/pdf)" in verdict.recommendation


def test_a_monster_answer_is_refused_by_its_declared_size():
    from finder import fetch
    big = type("R", (), {"headers": {"content-type": "text/html", "Content-Length": "90000000"}})()
    assert "far too big" in fetch.not_a_page(big)
    assert fetch.not_a_page(type("R", (), {"headers": {"content-type": "text/html; charset=utf-8"}})()) is None


def test_a_login_form_with_a_captcha_widget_is_not_a_wall():
    form = "<html><body>" + "<p>Sign in to continue to your account</p>" * 400 + "<div class='g-recaptcha'></div></body></html>"
    assert len(form) > 8_000 and blocks.detect_block(200, {}, form) is None
    assert blocks.detect_block(403, {}, form) == "captcha"              # the same markup behind a 403 is a wall
