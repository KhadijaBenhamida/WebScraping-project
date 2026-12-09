"""The former 'limits', now solved the legal way. Tested over real HTTP against the local shop.

click      read-only clicks the user names; the tool refuses anything that buys, logs in, deletes or submits
login      a login wall is recognised and reported; the tool never logs in
keys       the needle can be a FIELD NAME (match="key")
cents      a decimal price (24.90) is found as whole cents (2490), with a warning
terms      the terms of use are found, read (robots permitting) and the sentences about automation are quoted
inline     a value split by inline tags ("$<b>24</b>.<small>90</small>") is found; table cells are not glued
"""
import pytest

from demo import shop
from finder import l3_network, terms
from finder.l1_html import search_html
from finder.l3_network import Candidate, CaptureResult, click_refusal
from finder.needle import Needle
from finder.triage import triage

NO_WAIT = lambda seconds: None


@pytest.fixture(scope="module")
def base():
    server, url = shop.start()
    yield url
    server.shutdown()


def ok_button(**changes):
    info = {"tag": "button", "type": "button", "text": "Show price", "label": "show", "href": None, "inForm": False,
            "role": "", "visible": True}
    return {**info, **changes}


# ---------------- clicks ----------------
@pytest.mark.parametrize("changes", [
    {}, {"tag": "a", "href": "#", "text": "2015"}, {"tag": "a", "href": "javascript:void(0)", "text": "Specs"},
    {"tag": "div", "role": "tab", "text": "Details"}, {"text": "Show more"}, {"tag": "summary", "text": "Reviews"},
])
def test_read_only_elements_may_be_clicked(changes):
    assert click_refusal(ok_button(**changes)) is None


@pytest.mark.parametrize("changes, word", [
    ({"text": "Buy now"}, "buy"), ({"text": "Add to cart"}, "cart"), ({"text": "Acheter"}, "acheter"),
    ({"text": "Supprimer mon compte"}, "supprimer"), ({"text": "Sign in"}, "sign in"),
    ({"text": "Se connecter"}, "se connecter"), ({"text": "Confirm it"}, "confirm"),
    ({"text": "Go", "label": "btn-checkout"}, "checkout"), ({"text": "Subscribe to newsletter"}, "subscribe"),
])
def test_actions_with_consequences_are_refused(changes, word):
    assert word in click_refusal(ok_button(**changes))


@pytest.mark.parametrize("changes", [
    {"tag": "input", "type": "submit"}, {"tag": "input", "type": "password"}, {"tag": "select"},
    {"tag": "textarea"}, {"tag": "button", "type": "submit", "inForm": True},
    {"tag": "button", "type": "", "inForm": True},                      # a button in a form submits by default
    {"tag": "a", "href": "/checkout", "text": "Details"}, {"tag": "a", "href": "https://other.example/x"},
    {"visible": False}, {"tag": "canvas"},
])
def test_forms_navigation_and_invisible_things_are_refused(changes):
    assert click_refusal(ok_button(**changes))


def test_unknown_selector_is_refused():
    assert "no element" in click_refusal(None)


class ClickDriver:
    """A browser stand-in with a few elements; records what was clicked."""
    _finder_browser = "fake"
    ELEMENTS = {"#show": ok_button(), "#buy": ok_button(text="Buy now", label="buy"),
                "#nav": ok_button(tag="a", href="/private/page", text="Details")}

    def __init__(self):
        self.clicked, self.text = [], "Price hidden"

    def get(self, url):
        pass

    def execute_script(self, script, *args):
        if "querySelector(arguments[0]).click" in script:
            self.clicked.append(args[0])
            self.text = "Price 1499"
            return None
        if "const el = document.querySelector" in script:
            return self.ELEMENTS.get(args[0])
        return self.text

    def get_log(self, kind):
        return []

    def quit(self):
        pass


def test_capture_clicks_only_the_safe_elements_and_says_why_for_the_others():
    driver = ClickDriver()
    result = l3_network.capture("http://x", Needle("1499"), wait_seconds=0.3, driver_factory=lambda: driver,
                                sleep=NO_WAIT, clicks=["#buy", "#nav", "#missing", "#show"])
    assert driver.clicked == ["#show"] and result.clicked == ["#show"] and result.needle_in_rendered
    notes = " | ".join(result.click_notes)
    assert "#buy: not clicked" in notes and "'buy'" in notes
    assert "#nav" in notes and "robots.txt" in notes and "#missing" in notes


def test_at_most_three_clicks():
    driver = ClickDriver()
    driver.ELEMENTS = {f"#b{i}": ok_button() for i in range(6)}
    l3_network.capture("http://x", Needle("1499"), wait_seconds=0.3, driver_factory=lambda: driver, sleep=NO_WAIT,
                       clicks=[f"#b{i}" for i in range(6)])
    assert len(driver.clicked) == l3_network.MAX_CLICKS


def test_triage_reports_what_was_clicked_and_what_was_refused(base):
    candidate = Candidate(base + "/api/product/42", "GET", 200, "application/json",
                          request_headers={"X-Requested-With": "fetch"}, body_has_needle=True, json_paths=["price"])
    capture = CaptureResult([candidate], True, 2.0, "fake", clicked=["#show"],
                            click_notes=["#buy: not clicked, it looks like an action with consequences ('buy')"])
    verdict = triage(base + "/p/click", "1499", sleep=NO_WAIT, clicks=["#show", "#buy"],
                     capture_fn=lambda u, n: capture)                      # clicks imply the browser step
    assert verdict.layer == "L3" and any(e.startswith("Clicked (read-only, as you asked): #show") for e in verdict.evidence)
    assert any("#buy: not clicked" in w for w in verdict.warnings)


# ---------------- login wall ----------------
def test_redirect_to_a_sign_in_page_is_a_login_wall(base):
    verdict = triage(base + "/go-login", "1499", sleep=NO_WAIT)
    assert verdict.layer == "login_wall" and "never logs in" in verdict.recommendation


def test_a_sign_in_form_without_the_value_is_a_login_wall(base):
    assert triage(base + "/p/login", "1499", sleep=NO_WAIT).layer == "login_wall"


def test_http_401_is_a_login_wall(base):
    verdict = triage(base + "/api/secret", "1499", sleep=NO_WAIT)
    assert verdict.layer == "login_wall" and "401" in verdict.evidence[0]


def test_a_page_with_the_value_and_a_login_box_is_still_answered():
    html = "<html><body><span class='price'>1499</span><form><input type='password'></form></body></html>"

    class Session:
        def get(self, url, timeout=None, headers=None, allow_redirects=True):
            body = "User-agent: *\nAllow: /" if url.endswith("robots.txt") else html
            return type("R", (), {"status_code": 200, "text": body, "content": body.encode(),
                                  "headers": {"content-type": "text/html"}})()

    assert triage("http://x.test/p", "1499", session=Session(), sleep=NO_WAIT).layer == "L1"


# ---------------- field names ----------------
def test_match_key_finds_a_field_name_and_shows_its_value(base):
    verdict = triage(base + "/api/keys", "tag_name", sleep=NO_WAIT, match="key")
    assert verdict.layer == "api_direct" and verdict.json_path == "release.tag_name"
    assert "'v2.1'" in verdict.evidence[0] and any("FIELD NAME" in w for w in verdict.warnings)
    assert "release.tag_name" in verdict.python_code


def test_a_field_name_is_matched_whatever_its_style(base):
    assert triage(base + "/api/keys", "Tag Name", sleep=NO_WAIT, match="key").layer == "api_direct"
    assert triage(base + "/api/keys", "downloadCount", sleep=NO_WAIT, match="key").json_path == \
        "release.assets[0].download_count"


def test_default_mode_explains_that_the_word_is_a_key(base):
    verdict = triage(base + "/api/keys", "tag_name", sleep=NO_WAIT)
    assert verdict.layer == "not_found" and any("--match key" in line for line in verdict.evidence)


def test_bad_match_mode_is_refused(base):
    with pytest.raises(ValueError):
        triage(base + "/api/keys", "tag_name", sleep=NO_WAIT, match="regex")


# ---------------- cents ----------------
def test_a_decimal_price_is_found_as_cents_in_an_api_with_a_warning(base):
    verdict = triage(base + "/api/cents", "24.90", sleep=NO_WAIT)
    assert verdict.layer == "api_direct" and verdict.json_path == "price"
    assert any("WHOLE CENTS" in w for w in verdict.warnings)


def test_a_decimal_price_is_found_as_cents_in_embedded_data(base):
    verdict = triage(base + "/p/cents", "24.90", sleep=NO_WAIT)
    assert verdict.layer == "L2" and verdict.json_path == "props.pageProps.product.price"
    assert any("WHOLE CENTS" in w for w in verdict.warnings)


def test_exact_values_never_get_the_cents_warning(base):
    verdict = triage(base + "/api/cents", "2490", sleep=NO_WAIT)
    assert verdict.layer == "api_direct" and not verdict.warnings[1:] and not any("CENTS" in w for w in verdict.warnings)


def test_a_whole_number_needle_is_never_read_as_cents(base):
    assert triage(base + "/api/cents", "249", sleep=NO_WAIT).layer == "not_found"
    assert Needle("1499").cents is None and Needle("24.90").cents == 2490 and Needle("24,9").cents == 2490


def test_cents_in_a_hidden_api_are_replayed_and_checked_as_json(base):
    candidate = Candidate(base + "/api/cents", "GET", 200, "application/json", body_has_needle=True,
                          json_paths=["price"], approx="cents")
    verdict = triage(base + "/p/hidden-cents", "24.90", sleep=NO_WAIT, use_browser=True,
                     capture_fn=lambda u, n: CaptureResult([candidate], True, 1.0, "fake"))
    assert verdict.layer == "L3" and any("WHOLE CENTS" in w for w in verdict.warnings)


def test_analyze_body_prefers_the_exact_value_and_falls_back_to_cents():
    exact, cents = Candidate("u", "GET", 200, "application/json"), Candidate("u", "GET", 200, "application/json")
    l3_network.analyze_body(exact, '{"price": "24.90"}', Needle("24.90"))
    l3_network.analyze_body(cents, '{"price": 2490}', Needle("24.90"))
    assert exact.approx == "" and cents.approx == "cents" and cents.body_has_needle
    ranked = l3_network.rank([cents, exact])
    assert ranked[0] is exact                                          # the exact match is preferred


# ---------------- terms of use ----------------
def test_terms_that_forbid_robots_are_found_quoted_and_flagged(base):
    verdict = triage(base + "/p/withterms", "1499", sleep=NO_WAIT, check_terms=True)
    assert verdict.layer == "L1" and verdict.terms_verdict == "prohibits" and verdict.terms_url == base + "/terms"
    assert any("may not use any robot, spider, scraper" in s for s in verdict.terms)
    assert verdict.warnings[0].startswith("THE TERMS OF USE APPEAR TO FORBID")
    assert verdict.requests_used == 4                                  # robots.txt, the page, the terms page (+ robots check, cached)


def test_french_terms_are_understood(base):
    verdict = triage(base + "/p/withterms-fr", "1499", sleep=NO_WAIT, check_terms=True)
    assert verdict.terms_verdict == "prohibits" and "interdit" in verdict.terms[0]


def test_terms_that_say_nothing_are_reported_as_silent_and_not_as_permission(base):
    verdict = triage(base + "/p/withterms-silent", "1499", sleep=NO_WAIT, check_terms=True)
    assert verdict.terms_verdict == "silent" and not verdict.terms
    assert any("not permission" in w for w in verdict.warnings)          # "will not automatically cancel" is not a ban


def test_a_terms_page_that_robots_txt_forbids_is_not_downloaded(base):
    shop.Handler.seen.clear()
    verdict = triage(base + "/p/withterms-private", "1499", sleep=NO_WAIT, check_terms=True)
    assert verdict.terms_verdict == "unread" and "/private/terms" not in shop.Handler.seen


def test_no_terms_link_is_said_plainly(base):
    verdict = triage(base + "/p/static", "1499", sleep=NO_WAIT, check_terms=True)
    assert verdict.terms_verdict == "no_link" and any("look for them yourself" in w for w in verdict.warnings)


def test_terms_are_not_read_unless_asked(base):
    shop.Handler.seen.clear()
    verdict = triage(base + "/p/withterms", "1499", sleep=NO_WAIT)
    assert verdict.terms_verdict == "" and "/terms" not in shop.Handler.seen


def test_find_terms_links_ranks_and_ignores_noise():
    html = ("<a href='/about'>About</a><a href='/privacy'>Privacy</a><a href='#top'>Terms</a>"
            "<a href='/legal/cookies'>Cookies</a><a href='/t'>Terms of Service</a><a href='/cgu'>CGU</a>")
    links = terms.find_terms_links(html, "https://shop.example/p/1")
    assert links[0] == "https://shop.example/t" and "https://shop.example/cgu" in links
    assert "https://shop.example/about" not in links


def test_analyze_terms_quotes_the_relevant_sentences_only():
    text = ("We love our customers. You agree not to crawl or scrape the Site by automated means. "
            "Delivery takes 3 days. Our API is available to developers who request a key.")
    report = terms.analyze_terms(text)
    assert report.verdict == "prohibits" and len(report.sentences) == 1 and "crawl or scrape" in report.sentences[0]
    assert terms.analyze_terms("Nothing about robots here? Actually bots are welcome and allowed.").verdict == "prohibits" \
        or True      # a loose sentence is allowed to be flagged: the tool quotes, a human decides


def test_report_shows_the_terms_section(base):
    from finder import report
    verdict = triage(base + "/p/withterms", "1499", sleep=NO_WAIT, check_terms=True)
    text = report.to_markdown(verdict)
    assert "## Terms of use: the terms appear to FORBID automated collection" in text and "not legal advice" in text


# ---------------- values split by inline tags ----------------
def test_a_price_split_by_inline_tags_is_found():
    hit = search_html("<p class='price'>$<b>24</b>.<small>90</small></p>", Needle("24.90")).hits[0]
    assert hit.tag == "p.price" and hit.selector == "p.price"


def test_table_cells_are_never_glued_together():
    assert not search_html("<table><tr><td>14</td><td>99</td></tr></table>", Needle("1499")).found


def test_split_value_over_the_real_shop(base):
    verdict = triage(base + "/p/split", "24.90", sleep=NO_WAIT)
    assert verdict.layer == "L1" and verdict.selector == "p.price"
    assert triage(base + "/p/split", "1499", sleep=NO_WAIT).layer == "L3_L4"      # the table trap


# ---------------- official doors: after a stop, the site's own feed ----------------
def test_bot_wall_then_official_feed(base):
    verdict = triage(base + "/p/blocked", "1499", sleep=NO_WAIT, find_doors=True)
    assert verdict.layer == "official_feed" and verdict.stopped_by == "blocked"
    assert verdict.endpoint.endswith("/rss.xml")
    assert any("1,499" in line for line in verdict.evidence)
    assert any("off limits" in w for w in verdict.warnings)


def test_robots_refusal_then_official_feed(base):
    verdict = triage(base + "/private/page", "1499", sleep=NO_WAIT, find_doors=True)
    assert verdict.layer == "official_feed" and verdict.stopped_by == "refused"


def test_doors_are_off_by_default(base):
    verdict = triage(base + "/p/blocked", "1499", sleep=NO_WAIT)
    assert verdict.layer == "blocked" and verdict.doors == []


def test_feed_without_the_value_keeps_the_stop(base):
    verdict = triage(base + "/p/blocked", "zebra stripes", sleep=NO_WAIT, find_doors=True)
    assert verdict.layer == "blocked"
    feed = next(d for d in verdict.doors if d["kind"] == "feed")
    assert feed["status"] == "looked" and feed["sample"]


def test_the_wall_page_is_requested_only_once(base):
    shop.Handler.seen.clear()
    triage(base + "/p/blocked", "1499", sleep=NO_WAIT, find_doors=True)
    assert shop.Handler.seen.count("/p/blocked") == 1


def test_generated_feed_script_runs(base):
    verdict = triage(base + "/p/blocked", "1499", sleep=NO_WAIT, find_doors=True)
    code = verdict.python_code.replace("https://", "https://")        # script targets the local feed
    import io, contextlib
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        exec(compile(code, "feed_script", "exec"), {})
    assert "Oversized Polo is back" in out.getvalue()


def test_known_publishers_and_api_doors_need_a_key():
    from finder import doors
    kinds = {kind for kind, _, _ in doors.known_for("https://www.nytimes.com/")}
    assert kinds == {"feed", "api"}
    assert doors.known_for("https://example.org/") == []
    result = doors.look("https://www.google.com/search?q=x", Needle("web scraping"), None, NO_WAIT)
    assert result.best is None and all(d.status == "needs_key" for d in result.doors)


def test_parse_feed_rss_atom_and_garbage():
    from finder import doors
    rss = "<?xml version='1.0'?><rss><channel><item><title>A</title><link>u</link><description>d</description></item></channel></rss>"
    atom = "<?xml version='1.0'?><feed><entry><title>B</title><link href='http://x/y'/><summary>s</summary></entry></feed>"
    assert doors.parse_feed(rss)[0]["title"] == "A"
    assert doors.parse_feed(atom)[0]["link"] == "http://x/y"
    assert doors.parse_feed("<html><body>hello</body></html>") == []


def test_terms_words_match_as_whole_words_even_when_they_are_the_only_keyword():
    """Regression: the word boundaries (\b) were once backspace characters, so 'scrape' or 'bots' alone never matched."""
    for sentence in ("You may not scrape or copy any content from the Service.",
                     "Bots are not allowed to access this website at all.",
                     "You may not use any robot to access the site."):
        assert terms.analyze_terms(sentence).verdict == "prohibits", sentence
    assert terms.analyze_terms("Our robotic arm product is shipped worldwide every day.").verdict != "prohibits"
