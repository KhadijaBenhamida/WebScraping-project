"""The fixes of the second audit: encoding, redirects, JSON URLs, attributes, script text."""
import pytest
import requests

from finder import fetch
from finder.l1_html import search_html
from finder.l2_embedded import search_embedded
from finder.needle import Needle
from finder.triage import triage

ROBOTS_OK = "User-agent: *\nDisallow: /private\n"


class R:
    def __init__(self, status_code=200, text="", content=None, headers=None):
        self.status_code, self.text, self.content, self.headers = status_code, text, content, headers or {}


class Routes:
    def __init__(self, routes):
        self.routes, self.asked = routes, []

    def get(self, url, timeout=None, headers=None, **kwargs):
        self.asked.append(url)
        result = self.routes[url]
        if isinstance(result, Exception):
            raise result
        return result


# ---------- encoding ----------

def test_utf8_page_without_charset_is_decoded_correctly():
    raw = "<p>£51.77 café</p>".encode("utf-8")
    wrong = raw.decode("iso-8859-1")                                  # what requests would give
    response = R(text=wrong, content=raw, headers={"content-type": "text/html"})
    assert fetch.decode(response) == "<p>£51.77 café</p>"


def test_declared_charset_is_respected():
    raw = "café".encode("latin-1")
    response = R(text="café", content=raw, headers={"content-type": "text/html; charset=iso-8859-1"})
    assert fetch.decode(response) == "café"


def test_invalid_utf8_falls_back_to_requests_text():
    response = R(text="fallback", content=b"\xff\xfe\x00bad", headers={"content-type": "text/html"})
    assert fetch.decode(response) == "fallback"


def test_needle_with_a_currency_symbol_now_matches_a_utf8_page_without_charset():
    raw = "<html><body><p class='p'>£51.77</p></body></html>".encode("utf-8")
    page = R(200, raw.decode("iso-8859-1"), raw, {"content-type": "text/html"})
    session = Routes({"http://s.example/robots.txt": R(200, ROBOTS_OK), "http://s.example/p": page})
    verdict = triage("http://s.example/p", "£51.77", session, sleep=lambda s: None)
    assert verdict.layer == "L1" and "£51.77" in verdict.evidence[0]


# ---------- redirects ----------

def test_redirect_to_an_allowed_page_is_followed_and_reported():
    session = Routes({
        "https://a.example/robots.txt": R(200, ROBOTS_OK),
        "https://a.example/old": R(301, headers={"Location": "/new"}),
        "https://a.example/new": R(200, "<span>1499</span>", b"<span>1499</span>", {"content-type": "text/html"}),
    })
    verdict = triage("https://a.example/old", "1499", session, sleep=lambda s: None)
    assert verdict.layer == "L1" and any("Redirected to https://a.example/new" in w for w in verdict.warnings)


def test_redirect_to_a_forbidden_page_is_refused_and_never_downloaded():
    session = Routes({
        "https://a.example/robots.txt": R(200, ROBOTS_OK),
        "https://a.example/old": R(302, headers={"Location": "/private/secret"}),
    })
    verdict = triage("https://a.example/old", "1499", session, sleep=lambda s: None)
    assert verdict.layer == "refused" and "redirects" in verdict.recommendation
    assert "https://a.example/private/secret" not in session.asked


def test_redirect_to_another_site_checks_that_sites_robots():
    session = Routes({
        "https://a.example/robots.txt": R(200, ROBOTS_OK),
        "https://a.example/go": R(302, headers={"Location": "https://b.example/page"}),
        "https://b.example/robots.txt": R(200, "User-agent: *\nDisallow: /\n"),
    })
    assert triage("https://a.example/go", "1499", session, sleep=lambda s: None).layer == "refused"
    assert "https://b.example/robots.txt" in session.asked and "https://b.example/page" not in session.asked


def test_redirect_loop_is_an_error_not_an_infinite_loop():
    session = Routes({"https://a.example/robots.txt": R(200, ROBOTS_OK),
                      "https://a.example/loop": R(302, headers={"Location": "/loop"})})
    assert triage("https://a.example/loop", "1499", session, sleep=lambda s: None).layer == "error"


def test_fetch_page_raises_on_too_many_redirects():
    session = Routes({"https://a.example/robots.txt": R(200, ROBOTS_OK),
                      "https://a.example/loop": R(302, headers={"Location": "/loop"})})
    with pytest.raises(requests.TooManyRedirects):
        fetch.fetch_page(session, "https://a.example/loop", sleep=lambda s: None)


# ---------- the URL is itself JSON ----------

def test_a_json_url_is_answered_directly():
    body = '{"quotes": [{"text": "The world as we have created it"}]}'
    session = Routes({"https://a.example/robots.txt": R(200, ROBOTS_OK),
                      "https://a.example/api": R(200, body, body.encode(), {"content-type": "application/json"})})
    verdict = triage("https://a.example/api", "world as we have", session, sleep=lambda s: None)
    assert verdict.layer == "api_direct" and "quotes[0].text" in verdict.evidence[0]


def test_a_json_url_without_the_needle_is_not_found():
    session = Routes({"https://a.example/robots.txt": R(200, ROBOTS_OK),
                      "https://a.example/api": R(200, '{"a": 1}', b'{"a": 1}', {"content-type": "application/json"})})
    assert triage("https://a.example/api", "1499", session, sleep=lambda s: None).layer == "not_found"


# ---------- layer 1: attributes ----------

def test_l1_finds_a_price_in_a_data_attribute_and_a_meta_tag():
    html = '<html><head><meta property="product:price:amount" content="1499"></head><body><div data-price="1499"></div></body></html>'
    result = search_html(html, Needle("1499"))
    assert result.found and {h.tag for h in result.hits} == {"meta[content]", "div[data-price]"}


def test_l1_ignores_links_and_ids_that_contain_the_number():
    html = '<html><body><a href="/product/1499">x</a><div id="1499"></div><img src="/img/1499.png"></body></html>'
    assert not search_html(html, Needle("1499")).found


def test_l1_text_wins_over_attributes():
    html = '<html><body><span data-x="1499">1499</span></body></html>'
    assert [h.tag for h in search_html(html, Needle("1499")).hits] == ["span"]


# ---------- layer 2: script text that is not clean JSON ----------

JS_VARIABLE = """<html><body><div id="q"></div><script>var data = [{"text": "The world as we have created it",
"author": {"name": "Albert Einstein"}}];</script></body></html>"""


JS_SYNTAX = """<html><body><script>var data = [{text: "The world as we have created it", author: 'Einstein'}];
</script></body></html>"""      # unquoted keys, single quotes: JavaScript, not JSON


def test_l2_reads_a_javascript_variable_as_json_and_gives_its_path():
    result = search_embedded(JS_VARIABLE, Needle("world as we have created"))
    assert result.found and not result.raw_only
    assert result.hits[0].source == "var data" and result.hits[0].path == "[0].text"


def test_l2_reads_let_and_const_objects_too():
    html = ('<script>let cart = {"items": [{"price": 1499}]};\n'
            'const config = {"shop": {"name": "Demo"}};</script>')
    hits = search_embedded(html, Needle("1499")).hits
    assert [(h.source, h.path) for h in hits] == [("var cart", "items[0].price")]
    assert search_embedded(html, Needle("Demo")).hits[0].path == "shop.name"


def test_l2_a_scalar_variable_is_not_read_as_json():
    from finder.l2_embedded import extract_blobs
    assert extract_blobs("<script>var p = 1499; var name = 'x';</script>") == []


def test_l2_javascript_syntax_still_falls_back_to_the_script_text():
    result = search_embedded(JS_SYNTAX, Needle("world as we have created"))
    assert result.found and result.raw_only


def test_l2_clean_json_is_still_preferred_over_script_text():
    html = '<script type="application/json">{"price": 1499}</script><script>var p = 1499;</script>'
    result = search_embedded(html, Needle("1499"))
    assert result.found and not result.raw_only and result.hits[0].path == "price"


def _js_page_session(page):
    return Routes({"https://a.example/robots.txt": R(200, ROBOTS_OK),
                   "https://a.example/js": R(200, page, page.encode(), {"content-type": "text/html"})})


def _no_browser(u, n):
    raise AssertionError("the browser must not start")


def test_triage_script_text_gives_layer_2_without_a_browser():
    verdict = triage("https://a.example/js", "world as we have created", _js_page_session(JS_SYNTAX),
                     sleep=lambda s: None, use_browser=True, capture_fn=_no_browser)
    assert verdict.layer == "L2" and "regular expression" in verdict.recommendation and not verdict.python_code


def test_triage_javascript_variable_gives_a_json_path_and_a_script_without_a_browser():
    verdict = triage("https://a.example/js", "world as we have created", _js_page_session(JS_VARIABLE),
                     sleep=lambda s: None, use_browser=True, capture_fn=_no_browser)
    assert verdict.layer == "L2" and verdict.json_path == "[0].text"
    assert "var data -> [0].text" in verdict.evidence[0] and "raw_decode" in verdict.python_code


def test_l2_script_text_does_not_break_the_traps():
    page = '<html><body><script>var cents = 2490;</script></body></html>'
    assert not search_embedded(page, Needle("24.90")).found
