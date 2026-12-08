from finder.l1_html import search_html
from finder.l2_embedded import extract_blobs, find_in_json, search_embedded
from finder.needle import Needle

SERVER_RENDERED = """<html><head><title>Polo 1499</title></head><body>
<h1>Oversized Polo</h1><span class="price big">₹ 1,499</span><p>Free delivery</p>
<script>var x = "1499";</script><!-- 1499 --></body></html>"""

JSON_LD_PAGE = """<html><body><h1>Chair</h1>
<script type="application/ld+json">{"@type":"Product","name":"Chair","offers":{"price":"79.99","priceCurrency":"EUR"}}</script>
</body></html>"""

NEXT_PAGE = """<html><body><div id="__next"></div>
<script id="__NEXT_DATA__" type="application/json">{"props":{"pageProps":{"product":{"title":"Lamp","variants":[{"price":2490},{"price":2990}]}}}}</script>
</body></html>"""

STATE_PAGE = """<html><body><script>window.__INITIAL_STATE__ = {"cart":{"total": 249.9}}; window.other = 1;</script></body></html>"""

EMPTY_SHELL = """<html><body><div id="root"></div><script src="/app.js"></script></body></html>"""


def test_l1_finds_visible_text_only():
    result = search_html(SERVER_RENDERED, Needle("1499"))
    assert result.found
    assert [h.tag for h in result.hits] == ["title", "span.price.big"]   # the title counts; <script> and comments do not


def test_l1_finds_a_value_that_only_the_title_contains():
    # real case: example.com draws its <h1> with JavaScript, the raw HTML only has the words in <title>
    html = "<html><head><title>Example Domain</title></head><body><p>Hello</p><script src='/s.js'></script></body></html>"
    result = search_html(html, Needle("Example Domain"))
    assert result.found and result.hits[0].tag == "title"


def test_l1_not_found_when_value_is_missing():
    assert not search_html(EMPTY_SHELL, Needle("1499")).found


def test_l1_ignores_a_value_that_only_lives_in_a_script():
    html = '<html><body><p>Hello</p><script>var price = "1499";</script></body></html>'
    assert not search_html(html, Needle("1499")).found


def test_l2_json_ld():
    result = search_embedded(JSON_LD_PAGE, Needle("79.99"))
    assert result.found
    assert result.hits[0].path == "offers.price"
    assert result.hits[0].source == "script[application/ld+json]"


def test_l2_next_data_gives_json_path():
    result = search_embedded(NEXT_PAGE, Needle("2990"))
    assert [hit.path for hit in result.hits] == ["props.pageProps.product.variants[1].price"]
    assert result.hits[0].source == "script#__NEXT_DATA__"


def test_l2_window_state_assignment():
    result = search_embedded(STATE_PAGE, Needle("249.90"))
    assert result.found and result.hits[0].path == "cart.total"
    assert result.hits[0].source == "window.__INITIAL_STATE__"


def test_l2_bad_json_is_skipped_not_fatal():
    html = '<script type="application/ld+json">{broken</script>' + JSON_LD_PAGE
    assert len(extract_blobs(html)) == 1


def test_l2_not_found_and_counts_blobs():
    result = search_embedded(NEXT_PAGE, Needle("99999"))
    assert not result.found and result.blobs_scanned == 1


def test_l2_cents_do_not_match_a_price_in_units():
    assert not search_embedded(NEXT_PAGE, Needle("24.90")).found     # the page stores 2490 (cents)


def test_find_in_json_is_safe_on_deep_data():
    deep = current = {}
    for _ in range(200):
        current["a"] = {}
        current = current["a"]
    current["price"] = 1499
    assert find_in_json(deep, Needle("1499")) == []                  # too deep: stops, no crash
