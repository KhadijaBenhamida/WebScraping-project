# Chapter B. The four layers: L1, L2, L3, L4

Files covered in this chapter:

- `finder/l1_html.py` (Layer 1: the raw HTML)
- `finder/l2_embedded.py` (Layer 2: data embedded in the page)
- `finder/l3_network.py` (Layer 3: a real browser listens to the network)
- `finder/l4_replay.py` (Layer 4 file: replay the hidden API without a browser)

All the layers search for the same thing: the **needle**. A needle is a value you can see on the page, for example the price `1499`. The tool's question is always: "Where does this needle live, and what is the cheapest way to get it?"

---

## 0. Small dictionary (read this first)

| Word | One-line meaning |
|---|---|
| HTML | The text file a server sends for a page. It is made of tags like `<span class="price">1,499</span>`. |
| DOM | The live tree of elements that the browser builds from the HTML. JavaScript can change it. What you SEE on screen is the DOM, not the original HTML file. |
| CSS selector | A short address of an element in the page. `span.price` means "a `span` tag whose class is `price`". |
| JSON | A text format for data: `{"price": 1499, "title": "Polo"}`. It has keys and values. |
| JSON path | The address of a value inside JSON. `offers.price` means "key `offers`, then key `price`". `variants[1].price` means "second item of the list `variants`, then `price`". |
| API | A URL that returns data (usually JSON) instead of a web page. |
| Hidden API | An API that the page's JavaScript calls in the background. The page never shows its address, but the browser knows it. |
| XHR / Fetch | The two ways a page's JavaScript asks a server for data in the background, after the page has loaded. Chrome labels such requests `XHR` or `Fetch`. |
| Network log | The list of every request the browser made (address, method, headers, answer). It is the "Network" tab of the F12 developer tools. |
| Chrome DevTools Protocol (CDP) | The remote-control language of Chrome and Edge. The F12 tools use it. Our code uses it to read the network log and the answers. |
| Selenium | A Python library that starts and controls a real browser by code. |
| Headless | A browser that runs with no window on screen. |
| Replay | Sending the same request again from plain Python (`requests`), without the browser. |
| Header | An extra line sent with a request, like `Accept: application/json`. |
| User-Agent | A header that says who is asking. Ours is honest: `ApiFinder/0.4.0` plus a contact link. |
| Cookie | A small secret the site gives to a browser so it recognises it (for example a login session). It works like a password. |
| BeautifulSoup, lxml | `BeautifulSoup` is the Python library that reads HTML. `lxml` is the fast parser it uses inside. |
| robots.txt | A file where a site says which paths robots must not visit. Layer 0 of the tool (not in this chapter) checks it first. |
| Regex | A pattern for searching text. The needle is turned into one. |

---

## 1. The ladder: L1 -> L2 -> L3 -> L4

Picture a ladder. You always start on the lowest rung, which is the cheapest. You climb only if the rung below did not find the needle.

```
 L0  robots.txt          May we even look at this page?          (not in this chapter)
  |
 L1  raw HTML            Is the value written in the HTML text?   1 download, milliseconds
  |  (not found)
 L2  embedded data       Is it in JSON hidden inside a <script>?  0 extra downloads (same page)
  |  (not found)
 L3  network log         Open a real browser. Which background   1 browser launch, seconds
  |                      call answers with the value?
  |  (found a call)
 L4  replay              Call that API again with plain          1 to 10 small requests
                         `requests`. Does it still work?
```

Why each layer exists:

- **L1.** Many pages are plain HTML. If the price is in the HTML, `requests` + `BeautifulSoup` is enough. This is the easiest scraper in the world.
- **L2.** Many modern sites put their data in JSON inside the page (JSON-LD, `__NEXT_DATA__`, `window.__STATE__`). The visible text may even be missing. We read that JSON directly. Still no browser.
- **L3.** Some pages load data AFTER they open. A small script calls an API and draws the price on screen. The raw HTML does not contain the price. We must run the page in a real browser once, and watch the network log, to learn the address of that API.
- **L4 (replay).** Once we know the API address, we do not need the browser any more. We call the API from `requests`. This is much faster and much lighter for the site. If the call works, the scraper of the future is just that one call.

Why cheapest first:

1. **Politeness.** Fewer requests and no browser means less load on someone else's server.
2. **Simplicity.** The cheapest layer that works gives you the simplest scraper to maintain.
3. **Safety.** A browser runs the site's JavaScript and loads many resources. We only do that when nothing cheaper works.
4. **Honesty of the answer.** The tool's output is a recommendation: "the cheapest way to scrape this value is X". Starting at the top would never prove that something cheaper existed.

### Naming warning (important for the presentation)

There are two numbering systems and they overlap a little. Keep them apart:

- **File names.** `l3_network.py` FINDS the hidden API with a browser. `l4_replay.py` CONFIRMS it with `requests`. In the docstring of `l4_replay.py` the replay is called "Layer 4".
- **Verdict labels** (what the final report says, see `finder/triage.py`):
  - Verdict `L3` = "a hidden API returns the value and the replay without a browser worked". It needs BOTH files.
  - Verdict `L4` = "a real browser is needed, the last resort". It is reported when the value only appears after JavaScript runs and there is no API we can replay (no API at all, or the replay failed).

The demo shop uses the verdict labels: `/p/static` gives `L1`, `/p/embedded` gives `L2`, `/p/hidden` gives `L3`, `/p/browseronly` gives `L4`.

So when you say "L4" in front of the professor, say which meaning you use: "the replay step (file l4_replay.py)" or "the verdict L4 (browser really needed)".

### The demo shop in one table

The demo shop (`demo/shop.py`) runs on your own computer (`127.0.0.1`). Nobody is harmed. Start it with `python -m demo.shop` (prints `Demo shop on http://127.0.0.1:8800`) or use `python -m demo.ui`.

| Page | What it contains | Expected verdict |
|---|---|---|
| `/p/static` | `<span class='price'>₹ 1,499</span>` in the HTML | L1 |
| `/p/embedded` | The page says "Price on request." The price is only in a `<script type="application/ld+json">` | L2 |
| `/p/hidden` | The page says "Loading...". A script calls `/api/product/42` and draws the price | L3 |
| `/p/browseronly` | A script builds the price with `['14', '99'].join('')`. No API at all | L4 |
| `/private/page` | Forbidden by the shop's robots.txt | refused (stopped at L0) |

---

## 2. The needle in 60 seconds (`finder/needle.py`)

Every layer uses the `Needle` class, so you must know what it promises.

```python
class Needle:
    def __init__(self, raw: str):
        raw = (raw or "").strip()
        if not raw:
            raise ValueError("the needle is empty")
```

The needle cannot be empty.

What a `Needle("1499")` does:

- It becomes a regular expression that matches `1499`, `1,499`, `1,499.00`, `₹ 1,499`. Tested on the text `Price ₹ 1,499 now 14.99 and 14999 and 1499.50`, it matches only the `1,499` part. It refused `14.99`, `14999` and `1499.50`. A wrong match would send you to the wrong layer.
- It refuses to be too short (`ValueError`): a number needs 3+ digits (or a decimal like `19.99`); a text needs 3+ characters. A needle like `5` would match everything by accident.
- `needle.search(text)` returns a list of `(start, end)` positions in the text.
- Four helper methods are used by the JSON search: `matches_scalar` (does this JSON value contain the needle?), `matches_cents` (is it the same price written in cents?), `matches_key` (is this JSON key the needle?).
- For a decimal needle like `24.90`, `needle.cents` is `2490`. For `1499`, `needle.cents` is `None`. So a whole-number needle is never read as cents.

And one helper function used by L1 and L2:

```python
def snippet(text: str, start: int, end: int, width: int = 40) -> str:
    """A short piece of text around a match, on one line."""
    piece = text[max(0, start - width):end + width]
    return " ".join(piece.split())
```

It cuts 40 characters before and after the match and squeezes all spaces and new lines into single spaces. It is only used to show evidence to the human.

---

# 3. `finder/l1_html.py` : Layer 1, the raw HTML

## 3.1 What this layer does

Question: "Is the needle in the HTML that the server sent?" If yes, `requests` + `BeautifulSoup` is enough and no browser is needed.

Examples with the demo shop (needle `1499`):

- `/p/static` has `<span class='price'>₹ 1,499</span>`. Layer 1 finds it. Real result I got from the code:
  `Hit(tag='span.price', snippet='₹ 1,499', selector='span.price', matches=1, attribute='')`. The command line then prints "CSS selector: span.price".
- `/p/embedded` shows "Price on request." in the visible text. The price is only inside a `<script>`. Layer 1 deliberately does NOT look inside scripts, so it answers "not found" and the tool goes up to Layer 2.
- `/p/hidden` shows "Loading...". There is no `1499` anywhere in the HTML. Layer 1 says "not found".

Layer 1 searches in three steps, and stops at the first step that finds something:

1. The visible text of the page (including the `<title>`).
2. Text that is split by small inline tags, like `$<b>24</b>.<small>90</small>` (the demo page `/p/split`).
3. Attribute values, like `data-price="1499"` or `<meta content="1499">`.

## 3.2 Walk through the code

### The settings at the top

```python
_HIDDEN_PARENTS = {"script", "style", "noscript", "template"}      # <title> counts: BeautifulSoup reads it directly
_SKIP_ATTRIBUTES = {"href", "src", "srcset", "action", "class", "id", "style", "name", "for", "data-src", "poster",
                    "rel", "type", "lang", "charset", "http-equiv", "property", "itemprop"}
_MAX_ATTRIBUTE_LENGTH = 300
```

- `_HIDDEN_PARENTS`: text inside these tags is NOT visible text. `script` is JavaScript (that belongs to Layer 2). `style` is CSS. `noscript` and `template` are not displayed normally. If a value lives only there, a person could not see it on the page.
- `_SKIP_ATTRIBUTES`: attributes that never hold a price. A link `href="/product/1499"` contains the number 1499, but it is a product id, not a price. Matching it would be a false alarm (the test `test_l1_ignores_links_and_ids_that_contain_the_number` proves it).
- `_MAX_ATTRIBUTE_LENGTH = 300`: a very long attribute is not a price tag (it is probably a big blob of data), so skip it.

```python
_INLINE = {"span", "b", "i", "em", "strong", "sup", "sub", "small", "a", "u", "font", "abbr", "mark", "bdi", "bdo", "s",
           "strike", "big", "tt", "code", "br"}
MAX_HITS = 20
```

- `_INLINE`: tags that live INSIDE a line of text (bold, small, a link...). Used by the "joined" step. Block tags like `td`, `div`, `p`, `li` are not in this list on purpose.
- `MAX_HITS = 20`: a product list can match 200 times. Twenty is enough evidence and keeps the output short.

### The two result classes

```python
@dataclass
class Hit:
    tag: str            # "span.price" for text, "meta[content]" for an attribute
    snippet: str        # the text around the match
    selector: str = ""      # a CSS selector that selects this element (checked against the page)
    matches: int = 0        # how many elements that selector selects (1 = unique; a product list gives many)
    attribute: str = ""     # set when the value sits in an attribute (data-price="1499"), else the element text

@dataclass
class L1Result:
    found: bool
    hits: list[Hit] = field(default_factory=list)
```

A `dataclass` is a short way to write a class that only holds data. `Hit` is one piece of evidence. `L1Result` is the final answer: `found` (yes or no) and the list of `hits`.

### `_describe`

```python
def _describe(tag) -> str:
    classes = ".".join(tag.get("class", []) or [])
    return f"{tag.name}.{classes}" if classes else tag.name
```

It gives a human label of an element: `span.price` or just `h1`. BeautifulSoup stores `class` as a list, so `.join` glues the class names with dots. The `or []` protects against a missing class. This label goes in `Hit.tag`.

### `_text_hits` (step 1: visible text)

```python
def _text_hits(soup, needle: Needle, refs: list) -> list[Hit]:
    hits: list[Hit] = []
    for node in soup.find_all(string=True):
        if isinstance(node, Comment) or node.parent is None or node.parent.name in _HIDDEN_PARENTS:
            continue
        text = str(node)
        for start, end in needle.search(text):
            hits.append(Hit(_describe(node.parent), snippet(text, start, end)))
            refs.append(node.parent)
            if len(hits) >= MAX_HITS:
                return hits
    return hits
```

Line by line:

- `soup.find_all(string=True)` returns every piece of TEXT in the page, one by one.
- The `if ... continue` skips three kinds of text: HTML comments (`<!-- 1499 -->`), text with no parent, and text inside script/style/noscript/template. This is why the `<script>var x = "1499";</script>` in the test page is not counted. The `<title>` is not skipped, so a value in the title counts (test `test_l1_finds_a_value_that_only_the_title_contains`: `example.com` writes its heading with JavaScript, but the words are in the `<title>`).
- `needle.search(text)` gives all positions of the needle in this piece of text.
- `Hit(_describe(node.parent), snippet(...))` records the evidence: the element label and the text around the match.
- `refs.append(node.parent)` keeps the REAL BeautifulSoup element in a second list, in the same order as `hits`. Later, we need the element to compute its CSS selector. Both lists must stay aligned.
- The `MAX_HITS` check stops after 20 hits.

### `_joined_hits` (step 2: a value split by tags)

```python
def _joined_hits(soup, needle: Needle, refs: list) -> list[Hit]:
    """A value split by inline tags ("1<span>499</span>", "$<b>24</b>.<small>90</small>"): the text of an element
    whose children are ALL inline tags. Cells of a table are never joined (14 | 99 is not 1499)."""
    hits: list[Hit] = []
    for tag in soup.find_all(True):
        if tag.name in _HIDDEN_PARENTS or tag.find(True) is None:
            continue
        if any(child.name not in _INLINE for child in tag.find_all(True)):
            continue
        text = tag.get_text("")
        if len(text) > 300:
            continue
```

- Some shops write a price as `$<b>24</b>.<small>90</small>`. The text pieces are `$`, `24`, `.`, `90`. Step 1 would never see `24.90` because it looks at one piece at a time.
- `soup.find_all(True)` means "every tag".
- `tag.find(True) is None` means "this tag has no tag inside". Its text was already checked in step 1, so skip it.
- The second `if` is the safety rule: if ANY tag inside is not an inline tag, skip. This protects against a very important trap. A table row `<tr><td>14</td><td>99</td></tr>` would glue into `1499` and give a false match. Table cells (`td`) are not in `_INLINE`, so the row is never joined. The test `test_table_cells_are_never_glued_together` proves it. The demo page `/p/split` contains exactly this trap (a price `$<b>24</b>.<small>90</small>` AND a table with `14` and `99`). With the needle `24.90` the tool answers L1 with the selector `p.price`. With the needle `1499` Layer 1 finds nothing, and the answer is `L3_L4` ("not in the HTML nor in embedded data"). That is what the test `test_split_value_over_the_real_shop` checks.
- `tag.get_text("")` joins all the text inside with no separator: `$24.90`.
- Text longer than 300 characters is skipped (a whole paragraph is not a price tag).

The rest of the function (not repeated here) searches the joined text, saves one hit per element (`break` after the first match) and respects `MAX_HITS`.

### `_attribute_hits` (step 3: attribute values)

```python
def _attribute_hits(soup, needle: Needle, refs: list) -> list[Hit]:
    hits: list[Hit] = []
    for tag in soup.find_all(True):
        if tag.name in ("script", "style"):
            continue
        for attribute, value in tag.attrs.items():
            if attribute.lower() in _SKIP_ATTRIBUTES:
                continue
            if isinstance(value, list):
                value = " ".join(value)
            if not isinstance(value, str) or len(value) > _MAX_ATTRIBUTE_LENGTH:
                continue
            for start, end in needle.search(value):
                hits.append(Hit(f"{tag.name}[{attribute}]", snippet(value, start, end), attribute=attribute))
                refs.append(tag)
```

- Many shops store the price in an attribute: `<div data-price="1499">` or `<meta property="product:price:amount" content="1499">`.
- For every tag and every attribute: skip the attributes in `_SKIP_ATTRIBUTES` (links, ids, classes...).
- Some attributes are lists in BeautifulSoup, so they are joined into one string. Non-text or very long values are skipped.
- The label of the hit is `tag[attribute]`, for example `meta[content]` or `div[data-price]`. The `attribute=` field remembers WHICH attribute holds the value, so the generated script can read it with `element.get('data-price')` instead of the text.
- This step runs only if steps 1 and 2 found nothing. In the test `test_l1_text_wins_over_attributes`, a `span` with both `data-x="1499"` and the text `1499` gives only the text hit.

### `search_html` (the entry point)

```python
def search_html(html: str, needle: Needle) -> L1Result:
    soup = BeautifulSoup(html, "lxml")
    refs: list = []
    hits = _text_hits(soup, needle, refs)
    if not hits:
        refs.clear()
        hits = _joined_hits(soup, needle, refs)
    if not hits:
        refs.clear()
        hits = _attribute_hits(soup, needle, refs)
    for hit, tag in list(zip(hits, refs))[:3]:               # selectors for the first matches only (cheap)
        hit.selector, hit.matches = css_selector(tag, soup)
    return L1Result(bool(hits), hits)
```

- `BeautifulSoup(html, "lxml")` turns the HTML text into a tree we can search.
- The three `if not hits` blocks are the three steps, in order. Each later step runs only when the earlier one found nothing.
- `refs.clear()` empties the list of elements before the next step, so `refs` always matches the `hits` of the step that succeeded.
- Only the first 3 hits get a CSS selector. Computing a selector means many searches in the page, so it is limited ("cheap").
- Returns `L1Result(found, hits)`.

### `css_selector` and its helpers (the selector the student can copy)

The goal: give the shortest CSS selector that picks this element, and CHECK it against the page (never guess).

```python
def _segment(tag) -> tuple[str, bool]:
    """One step of a selector: tag#id if it has an id, else tag.class1.class2. Returns (text, has_id)."""
    name = soupsieve.escape(tag.name)
    if tag.get("id"):
        return f"{name}#{soupsieve.escape(tag['id'])}", True
    classes = [soupsieve.escape(c) for c in (tag.get("class") or [])[:3]]
    return name + "".join(f".{c}" for c in classes), False
```

- One step of the selector. If the element has an `id`, use `tag#id` (an id is supposed to be unique). Otherwise use `tag.class1.class2` (maximum 3 classes).
- `soupsieve.escape` handles awkward characters. A class like `md:flex` would break a selector, so it becomes `md\:flex` (test `test_selector_uses_an_id_and_escapes_awkward_classes`).

```python
def css_selector(tag, soup) -> tuple[str, int]:
    parts, node = [], tag
    for _ in range(5):
        if node is None or node.name in ("[document]", "html"):
            break
        segment, has_id = _segment(node)
        parts.insert(0, segment)
        selector = " > ".join(parts)
        try:
            selected = soup.select(selector)
        except Exception:                                    # an exotic class name the CSS engine rejects
            break
        if any(element is tag for element in selected) and (len(selected) == 1 or has_id):
            return selector, len(selected)
        node = node.parent
```

- Start with the element itself. Add its parent in front, then the grandparent, up to 5 levels (`" > "` means "direct child of").
- After each step, run `soup.select(selector)`: the selector is TESTED on the page. `selected` is the list of elements it picks.
- Stop when the selector really includes our element (`element is tag`) AND is either unique (`len(selected) == 1`) or anchored by an id (`has_id`).
- Example from the demo page `/p/many` (two products): the answer is `ul#list > li.item > span.price` with `matches=2`. It stops at the `id` of the list, and `matches=2` tells the student "this selects a LIST of 2 elements, not just one".

The end of the function has two fallbacks: first try the parts collected so far, and as a last resort `_nth_path(tag)`, which builds a chain like `div:nth-of-type(2) > p:nth-of-type(1)` from the root. That chain always selects exactly this element.

## 3.3 Inputs and outputs

Input: `search_html(html: str, needle: Needle)`. `html` is the page text already downloaded (by `finder/fetch.py`, after the robots.txt check).

Output: an `L1Result`:

- `found` (bool)
- `hits` (list of `Hit`): each has `tag`, `snippet`, `selector`, `matches`, `attribute`.

The triage then writes: "1 match(es) in the HTML. First: <span.price> ...₹ 1,499..." and "CSS selector: span.price", and builds a ready-to-run script (`requests` + `BeautifulSoup`).

## 3.4 How to test it

Tests that prove it (all offline, no server, no browser):

- `tests/test_l1_l2.py`: `test_l1_finds_visible_text_only` (title counts, script and comment do not), `test_l1_finds_a_value_that_only_the_title_contains`, `test_l1_not_found_when_value_is_missing`, `test_l1_ignores_a_value_that_only_lives_in_a_script`.
- `tests/test_fetch_and_fixes.py`: `test_l1_finds_a_price_in_a_data_attribute_and_a_meta_tag`, `test_l1_ignores_links_and_ids_that_contain_the_number`, `test_l1_text_wins_over_attributes`.
- `tests/test_limits.py`: `test_a_price_split_by_inline_tags_is_found`, `test_table_cells_are_never_glued_together`, `test_split_value_over_the_real_shop`.
- `tests/test_realworld.py`: `test_selector_uses_an_id_and_escapes_awkward_classes`, `test_attribute_value_gets_an_attribute_script`.

Commands (install first with `pip install -r requirements.txt`):

```
python -m pytest tests/test_l1_l2.py -v
python -m pytest tests/test_limits.py -k "inline or glued or split" -v
```

Try it yourself on the demo shop. Terminal 1: `python -m demo.shop`. Terminal 2:

```
python -m finder http://127.0.0.1:8800/p/static --needle 1499
```

You should see "Layer 1: raw HTML", "Requests used: 2" (robots.txt + the page) and the selector `span.price`. Or a one-line check without the network:

```
python -c "from demo import shop; from finder.l1_html import search_html; from finder.needle import Needle; print(search_html(shop.STATIC, Needle('1499')))"
```

(On Windows PowerShell, if you see a `UnicodeEncodeError` because of the `₹` sign, first type `$env:PYTHONIOENCODING="utf-8"`.)

## 3.5 Questions the professor may ask

**Q1. Why do you ignore text inside `<script>` in Layer 1?**
Because that text is not visible on the page, and because the value inside a script is found by Layer 2 with a better method (JSON path). If Layer 1 counted it, the tool would say "L1, use BeautifulSoup" when the real solution is parsing JSON. The tool's answer would be less precise.

**Q2. Why is the CSS selector checked with `soup.select`? Why not just build it?**
A guessed selector may select the wrong element, or 50 elements. We run it on the page and count. `matches=1` means unique. `matches=2` means a list. The student gets a selector that is proven to work on this page.

**Q3. What if the price is split like `$<b>24</b>.<small>90</small>`? And what about table cells?**
`_joined_hits` joins the text of an element whose inner tags are ALL inline (bold, small, span...). Table cells are never joined, because `14 | 99` in two cells is not the number 1499. Both cases are tested.

**Q4. What can Layer 1 not do?**
It reads only the HTML that the server sent. It does not run JavaScript. If the page draws the price later (like `/p/hidden`), Layer 1 cannot see it. That is why the other layers exist.

---

# 4. `finder/l2_embedded.py` : Layer 2, data embedded in the page

## 4.1 What this layer does

Question: "Is the needle inside JSON data that the page carries inside a `<script>`?" Modern sites often send the product data as JSON inside the HTML so that the page can build itself. Three common shapes:

- JSON-LD: `<script type="application/ld+json">{...}</script>` (shops add it for Google).
- `__NEXT_DATA__`: `<script id="__NEXT_DATA__" type="application/json">{...}</script>` (the Next.js framework).
- A JavaScript assignment: `window.__INITIAL_STATE__ = {...};`

Example with the demo shop (needle `1499`):

- `/p/embedded`: the visible text says "Price on request." but the script holds `{"@type": "Product", "name": "Oversized Polo", "offers": {"price": "1499", "priceCurrency": "INR"}}`. Layer 1 finds nothing. Layer 2 finds it. Real result:
  `JsonHit(source='script[application/ld+json]', path='offers.price', value='1499', ...)`. The command line prints `script[application/ld+json] -> offers.price = '1499'`.
- `/p/hidden` and `/p/browseronly`: Layer 2 scans 0 JSON blobs (`blobs_scanned=0`) and finds nothing. The tool needs the browser.

The proof Layer 2 gives you is a JSON path (`offers.price`). With it you can write the extractor: parse the JSON, then follow the path. No HTML selectors, no browser.

## 4.2 Walk through the code

### Settings and result classes

```python
MAX_HITS = 50
MAX_DEPTH = 40
_JSON_TYPES = {"application/ld+json", "application/json"}
_ASSIGNMENT = re.compile(r"window\.(__\w+__)\s*=\s*")
```

- `MAX_HITS = 50`: stop after 50 matches (a list of 500 products would drown the evidence).
- `MAX_DEPTH = 40`: do not dig deeper than 40 levels in the JSON. Real data is never that deep, and a function that calls itself too many times can crash Python. The limit makes the search safe on strange data (test `test_find_in_json_is_safe_on_deep_data` builds 200 levels, the code stops at 40 and returns no hits, no crash).
- `_JSON_TYPES`: the `type` values of script tags that hold JSON.
- `_ASSIGNMENT`: a regex that finds `window.__SOMETHING__ =` (the name has two underscores at each end, like `__INITIAL_STATE__`). The group `(__\w+__)` captures the name.

```python
@dataclass
class Blob:
    source: str         # "script[application/ld+json]", "script#__NEXT_DATA__", "window.__INITIAL_STATE__"
    data: Any

@dataclass
class JsonHit:
    source: str
    path: str
    value: Any
    markup: bool = False    # raw script hit that sits inside HTML written by the script (a template, maybe shown later)
    approx: str = ""        # "cents" (2490 for 24.90) or "key" (the needle is a field name): not an exact value match

@dataclass
class L2Result:
    found: bool
    hits: list[JsonHit] = field(default_factory=list)
    blobs_scanned: int = 0
    raw_only: bool = False          # True: found in script text, not as parseable JSON
```

- `Blob`: one JSON document taken from the page (`data` is already parsed into Python dicts and lists) and a label saying where it came from.
- `JsonHit`: one match. `path` is the JSON path. `markup` and `approx` are warning flags (explained below).
- `L2Result`: `found`, the `hits`, how many JSON documents were scanned (`blobs_scanned`), and `raw_only` (the value was found in plain script text, not in clean JSON).

### `extract_blobs` (collect the JSON documents)

```python
def extract_blobs(html: str) -> list[Blob]:
    """Every JSON document embedded in the page that we know how to read."""
    soup = BeautifulSoup(html, "lxml")
    blobs: list[Blob] = []
    for script in soup.find_all("script"):
        kind = (script.get("type") or "").strip().lower()
        script_id = script.get("id") or ""
        text = (script.string or script.get_text() or "").strip()
        if not text:
            continue
        if kind in _JSON_TYPES or script_id == "__NEXT_DATA__":
            try:
                data = json.loads(text)
            except json.JSONDecodeError:
                continue
            source = f"script#{script_id}" if script_id else f"script[{kind}]"
            blobs.append(Blob(source, data))
            continue
```

- Visit every `<script>` tag. Read its `type`, its `id` and its text. An empty script is skipped.
- If the script is a JSON type, or has the id `__NEXT_DATA__`, parse it with `json.loads` (this turns JSON text into Python data).
- If the JSON is broken (`JSONDecodeError`), `continue`: skip this script quietly. One broken script must not stop the tool (test `test_l2_bad_json_is_skipped_not_fatal`).
- `source` is the label for the evidence: `script#__NEXT_DATA__` or `script[application/ld+json]`.
- The final `continue` means: a JSON script is not also scanned for `window.` assignments.

```python
        for match in _ASSIGNMENT.finditer(text):
            try:
                data, _ = json.JSONDecoder().raw_decode(text, match.end())
            except json.JSONDecodeError:
                continue
            blobs.append(Blob(f"window.{match.group(1)}", data))
    return blobs
```

- For all other scripts, look for `window.__X__ =` assignments.
- `raw_decode(text, match.end())` is the clever part. It parses ONE JSON value that starts right after the `=` and ignores whatever comes after it. In the test page the script is `window.__INITIAL_STATE__ = {"cart":{"total": 249.9}}; window.other = 1;`. The text after the JSON (`; window.other = 1;`) is not JSON, but `raw_decode` stops cleanly at the end of the object. A normal `json.loads` would fail on it.
- The label is `window.__INITIAL_STATE__`.

### `find_in_json` (walk the JSON and report paths)

```python
def find_in_json(data: Any, needle: Needle, source: str = "", mode: str = "value") -> list[JsonHit]:
    """Every JSON path that matches. mode: "value" (default), "cents" (2490 for 24.90) or "key" (a field name)."""
    hits: list[JsonHit] = []

    def walk(node: Any, path: str, depth: int) -> None:
        if len(hits) >= MAX_HITS or depth > MAX_DEPTH:
            return
        if isinstance(node, dict):
            for key, value in node.items():
                child = f"{path}.{key}" if path else str(key)
                if mode == "key" and needle.matches_key(key):
                    hits.append(JsonHit(source, child, _short(value), approx="key"))
                walk(value, child, depth + 1)
        elif isinstance(node, list):
            for index, value in enumerate(node):
                walk(value, f"{path}[{index}]", depth + 1)
        elif mode == "value" and needle.matches_scalar(node):
            hits.append(JsonHit(source, path, node))
        elif mode == "cents" and needle.matches_cents(node):
            hits.append(JsonHit(source, path, node, approx="cents"))

    walk(data, "", 0)
    return hits
```

- `walk` is a recursive function: it calls itself on every child. It carries the `path` so far and the `depth`.
- First line: stop if we have enough hits or we are too deep.
- A `dict` (JSON object): for each key, build the child path with a dot (`offers` + `price` = `offers.price`). Then walk into the value.
- A `list`: the path gets `[index]`, so `variants[1].price` means the second variant. This is exactly what `test_l2_next_data_gives_json_path` checks: `props.pageProps.product.variants[1].price`.
- Anything else is a "leaf" (a number, a string...). Depending on `mode`:
  - `"value"` (default): does the leaf contain the needle (`matches_scalar`)? An exact value match.
  - `"cents"`: is the leaf equal to the needle in cents? Example: the needle `24.90`, the page stores `2490`. The hit gets `approx="cents"`.
  - `"key"`: handled in the dict branch. The needle is a field NAME (like `tag_name`), the hit shows the value stored under it. The comparison ignores style, so `tag_name`, `tagName` and `Tag Name` are the same key. `_short` shortens a big value to `{...} (3 item(s))` so the evidence stays readable.
- Why `approx`? Because cents and key matches are NOT exact. The triage turns them into a visible warning: "matched as WHOLE CENTS ... check it on the page before you rely on it". The tool is honest about its certainty.
- Why cents only for decimal needles? `Needle("1499").cents` is `None`. If the tool read every whole number as cents it would match `149900` for `1499` and produce nonsense. Test: `test_l2_cents_do_not_match_a_price_in_units` and `test_a_whole_number_needle_is_never_read_as_cents`.

### `search_script_text` (fallback: the value is in a script, but not clean JSON)

```python
def search_script_text(html: str, needle: Needle) -> list[JsonHit]:
    soup = BeautifulSoup(html, "lxml")
    hits: list[JsonHit] = []
    for script in soup.find_all("script"):
        text = script.string or script.get_text() or ""
        for start, end in needle.search(text):
            window = text[max(0, start - 80):end + 80]
            hit = JsonHit("script text (not clean JSON)", "", snippet(text, start, end))
            hit.markup = bool(re.search(r"<[a-zA-Z/][^<>]{0,120}>", window))      # HTML written inside the script
            hits.append(hit)
            if len(hits) >= MAX_HITS:
                return hits
    return hits
```

- Sometimes the data is in JavaScript that is not JSON, for example `var data = [{text: "..."}];` (keys without quotes). The value IS in the page source, so no browser is needed: a regular expression can extract it. The docstring says exactly this.
- **Update (0.4.2):** a variable whose value IS valid JSON, like `var data = [{"text": "..."}];` on quotes.toscrape.com/js/, no longer comes here. `extract_blobs` now also reads `var`/`let`/`const NAME = {...}` or `[...]` (pattern `_JS_VARIABLE`, value must start with `{` or `[`), so it gets a JSON path such as `[0].text` and a generated script. Only JavaScript-only syntax falls back to this raw search.
- The needle is searched in the text of each script. There is no JSON path, so `path` is empty and `value` holds a snippet of the text.
- `markup`: look at 80 characters on each side. If they contain something that looks like an HTML tag (`<div ...>`), the match is probably inside HTML that the script writes later (a template). The triage then warns: "it may be a template that is only shown after an action". Honest again: it might not be the value the user sees.
- Test: `test_l2_finds_a_value_in_a_javascript_variable` and `test_triage_script_text_gives_layer_2_without_a_browser`.

### `search_embedded` (the entry point)

```python
def search_embedded(html: str, needle: Needle, mode: str = "value") -> L2Result:
    blobs = extract_blobs(html)
    hits: list[JsonHit] = []
    for blob in blobs:
        hits.extend(find_in_json(blob.data, needle, blob.source, mode))
    if hits or mode != "value":                    # raw script text only makes sense for an exact value
        return L2Result(bool(hits), hits[:MAX_HITS], len(blobs))
    raw = search_script_text(html, needle)
    return L2Result(bool(raw), raw, len(blobs), raw_only=bool(raw))
```

- Collect the blobs, search each one, join the hits.
- If clean JSON gave hits, or the mode is not `"value"`, return now. Clean JSON is always preferred over raw text (test `test_l2_clean_json_is_still_preferred_over_script_text`). The raw search only makes sense for an exact value: a cents or key match inside random JavaScript text would be too noisy.
- Otherwise try the raw script text, and mark `raw_only=True` if it found something.
- `blobs_scanned` is always reported. "0 JSON documents scanned" is useful evidence for the "not found" message.

## 4.3 Inputs and outputs

Input: `search_embedded(html, needle, mode="value")`. It reuses the HTML that Layer 1 already searched: no new download. The triage calls it with `"value"` first, then with `"cents"` if nothing was found.

Output: `L2Result`:

- `found`
- `hits`: list of `JsonHit` with `source`, `path`, `value`, `markup`, `approx`
- `blobs_scanned`
- `raw_only`

The helper `find_in_json` is also reused by Layer 3 and Layer 4 on the answers of APIs.

## 4.4 How to test it

- `tests/test_l1_l2.py`: `test_l2_json_ld` (path `offers.price`), `test_l2_next_data_gives_json_path` (path `props.pageProps.product.variants[1].price`), `test_l2_window_state_assignment` (path `cart.total`), `test_l2_bad_json_is_skipped_not_fatal`, `test_l2_not_found_and_counts_blobs`, `test_l2_cents_do_not_match_a_price_in_units`, `test_find_in_json_is_safe_on_deep_data`.
- `tests/test_fetch_and_fixes.py`: `test_l2_finds_a_value_in_a_javascript_variable`, `test_l2_clean_json_is_still_preferred_over_script_text`, `test_triage_script_text_gives_layer_2_without_a_browser`, `test_l2_script_text_does_not_break_the_traps`.
- `tests/test_limits.py`: `test_a_decimal_price_is_found_as_cents_in_embedded_data` (the demo page `/p/cents`).

Commands:

```
python -m pytest tests/test_l1_l2.py -v
python -m pytest tests/test_fetch_and_fixes.py -k l2 -v
```

Try it on the demo shop (`python -m demo.shop` running in another terminal):

```
python -m finder http://127.0.0.1:8800/p/embedded --needle 1499
```

You should see "Layer 2: embedded data" and `script[application/ld+json] -> offers.price = '1499'`. Also try `--needle 24.90` on `/p/cents` to see the cents warning.

## 4.5 Questions the professor may ask

**Q1. What is the difference between Layer 1 and Layer 2?**
Layer 1 reads the visible text and attributes of the HTML. Layer 2 reads the data stored as JSON inside script tags. Both use one download and no browser. The Layer 2 evidence is a JSON path, which is a stronger and more stable way to extract than an HTML selector.

**Q2. Why `raw_decode` and not just `json.loads`?**
In `window.__STATE__ = {...}; window.other = 1;` the JSON is followed by other JavaScript. `json.loads` would fail on that. `raw_decode` reads one JSON value from a starting position and stops at its end.

**Q3. Why can the tool find `24.90` when the page stores `2490`?**
Many APIs store prices in cents. For a decimal needle only, the tool also compares the integer value in cents. It marks the hit as `approx="cents"` and prints a warning, because it cannot know that this field is a price. A whole-number needle like `1499` is never read as cents.

**Q4. Why limit the depth and the number of hits?**
`MAX_DEPTH = 40` protects against a crash on hostile data. `MAX_HITS = 50` keeps the evidence short. Both are tested.

---

# 5. `finder/l3_network.py` : Layer 3, a real browser listens to the network

## 5.1 What this layer does

Question: "The value is not in the HTML and not in embedded JSON. It must arrive later. WHICH background call brings it?"

This layer opens the page ONCE in a real browser (Chrome or Edge), waits until the value is visible on screen, and reads the network log (using the Chrome DevTools Protocol). From the log it keeps the background calls (XHR / Fetch) and looks inside each answer for the needle. The call whose answer contains the needle is the hidden API.

Example with the demo shop (needle `1499`), page `/p/hidden`:

1. The HTML says "Loading..." and has a small script.
2. After 0.4 seconds the script runs `fetch('/api/product/42', {headers: {'X-Requested-With': 'fetch'}})` and writes `₹ 1499` into the page.
3. The browser shows `1499`, so `needle_in_rendered` becomes `True`.
4. The network log has the call `GET /api/product/42`, status 200, `application/json`. Its answer is the product JSON, and the needle is at the JSON path `price`.
5. The result: a `Candidate` with `body_has_needle=True` and `json_paths=["price"]`.

For `/p/browseronly`, the script builds the price in the browser (`['14', '99'].join('')`) and calls no API. The page shows `1499` (`needle_in_rendered=True`) but no call contains it. The triage then says verdict `L4`: a browser is really needed.

IMPORTANT: this layer is only reached when you ask for it (`--browser`, or `--click`). The browser is heavy for you and for the site, so it is never started by default (test `test_browser_is_never_started_without_the_flag`). Layers 0 to 2 even work without Selenium installed: Selenium is imported only inside `make_driver`.

If Selenium or the browser is missing, `capture` does not crash. It stores the problem in `result.error` (for example `ModuleNotFoundError: No module named 'selenium'`) and the triage gives the verdict `error`. Layers 1 and 2 keep working. Install everything with `pip install -r requirements.txt` to run Layer 3.

## 5.2 Walk through the code

The file has four parts: the data classes, pure functions (tested offline), the safe-click rules, and the browser part.

### Constants and the data classes

```python
API_TYPES = {"XHR", "Fetch"}
MAX_BODY = 2_000_000                     # bytes: a bigger answer is not a product API
```

- `API_TYPES`: Chrome labels every request with a type: `Document` (the page), `Script`, `Image`, `Stylesheet`, `XHR`, `Fetch`... Only `XHR` and `Fetch` are the background data calls we care about.
- `MAX_BODY = 2_000_000`: an answer above 2 MB is not a product API. We do not even analyse it.

```python
@dataclass
class Candidate:
    url: str
    method: str
    status: int
    mime: str
    request_id: str = ""
    request_headers: dict = field(default_factory=dict)
    post_data: str | None = None
    body_has_needle: bool = False
    json_paths: list[str] = field(default_factory=list)
    approx: str = ""                     # "cents" / "key": matched, but not as an exact value
```

A `Candidate` is one background call that might be the hidden API. It stores the address (`url`), the HTTP `method` (GET or POST), the answer `status` (200...), the `mime` type (`application/json`), the id the browser gave it (`request_id`, needed to fetch the answer later), the headers the browser sent (`request_headers`, used by Layer 4), the POST body if any, and the analysis result: does the answer contain the needle (`body_has_needle`), where (`json_paths`), and was it only an approximate match (`approx`).

```python
@dataclass
class CaptureResult:
    candidates: list[Candidate] = field(default_factory=list)
    needle_in_rendered: bool = False
    seconds: float = 0.0
    browser: str = ""
    error: str | None = None
    blocked: str | None = None          # the rendered page is a bot-protection page (name of the protection)
    clicked: list[str] = field(default_factory=list)       # selectors that were really clicked
    click_notes: list[str] = field(default_factory=list)   # selectors refused (and why) or not found
```

`CaptureResult` is the whole report of the browser visit: the ranked `candidates`, whether the needle was visible (`needle_in_rendered`), how long it took (`seconds`, used for the speed-up number), which browser, an `error` text instead of a crash, `blocked` if the page was a bot-protection wall, and the click log.

### `parse_performance_log`: from the raw network log to a list of calls

The Selenium "performance log" is a list of entries. Each entry's `message` is a JSON string that holds one CDP event. Two events matter: `Network.requestWillBeSent` (the browser is about to send a request) and `Network.responseReceived` (the answer came).

```python
def parse_performance_log(entries: list[dict]) -> list[Candidate]:
    """Selenium's performance log -> the XHR/Fetch calls that got an answer."""
    requests: dict[str, dict] = {}
    for entry in entries:
        try:
            message = json.loads(entry["message"])["message"]
        except (KeyError, ValueError, TypeError):
            continue
        params = message.get("params", {})
        request_id = params.get("requestId")
        if not request_id:
            continue
```

- `requests` is a dictionary that gathers the facts about each request, with the `requestId` as the key. (It is a local variable; it is not the `requests` library.)
- Each entry is decoded in a `try`. A broken entry is skipped, never fatal (the test log has an entry `{"message": "not json"}` on purpose).
- Events with no `requestId` are ignored.

```python
        if message.get("method") == "Network.requestWillBeSent":
            request = params.get("request", {})
            requests[request_id] = {"url": request.get("url", ""), "method": request.get("method", "GET"),
                                    "headers": request.get("headers", {}), "post": request.get("postData"),
                                    "type": params.get("type"), "status": None, "mime": ""}
        elif message.get("method") == "Network.responseReceived" and request_id in requests:
            response = params.get("response", {})
            requests[request_id]["status"] = response.get("status")
            requests[request_id]["mime"] = response.get("mimeType", "")
            requests[request_id]["type"] = params.get("type") or requests[request_id]["type"]
    return [Candidate(r["url"], r["method"], int(r["status"]), r["mime"], rid, r["headers"], r["post"])
            for rid, r in requests.items() if r["type"] in API_TYPES and r["status"] is not None]
```

- When a request starts, record its url, method, headers, POST body and type. `status` is still `None`.
- When its answer arrives, fill in `status`, `mime` and (if given) the type.
- The last lines build the `Candidate` list, but ONLY for requests whose type is `XHR` or `Fetch` and that really got an answer (`status is not None`). So images, the page itself, and calls that never finished are dropped. The test `test_parse_keeps_only_answered_xhr_and_fetch` shows it: of five logged requests only the Fetch call `/api/product/42` and the XHR call `/track` stay.

Why keep the headers? Layer 4 needs to know what the browser sent for this call.

### `analyze_body`: does the answer contain the needle?

```python
def analyze_body(candidate: Candidate, body: str, needle: Needle, mode: str = "value") -> None:
    """Does the answer contain the needle? If it is JSON, where (JSON path)? Falls back to cents for a decimal price."""
    try:
        data = json.loads(body)
    except ValueError:
        candidate.body_has_needle = mode == "value" and bool(needle.search(body))
        return
    hits = find_in_json(data, needle, mode=mode)
    if not hits and mode == "value":
        hits = find_in_json(data, needle, mode="cents")          # 24.90 stored as 2490
    candidate.json_paths = [hit.path for hit in hits]
    candidate.approx = hits[0].approx if hits else ""
    candidate.body_has_needle = bool(hits)
```

- Try to parse the answer as JSON. If it is not JSON (for example an HTML fragment like the demo route `/ajax/fragment`), search the raw text with the needle (only in `"value"` mode).
- If it is JSON, reuse `find_in_json` from Layer 2. Exact value first. If nothing, try the cents version. Save the JSON paths, the `approx` flag and the yes/no.
- Note: this function changes the `candidate` object in place and returns nothing.
- Tests: `test_analyze_json_body_gives_the_path` (`product.price`), `test_analyze_text_body_and_miss` (`<b>1,499</b>` matches, `14.99` does not), `test_analyze_body_prefers_the_exact_value_and_falls_back_to_cents`.

### `rank`: which candidate is the best?

```python
def rank(candidates: list[Candidate]) -> list[Candidate]:
    """Best first: contains the needle, then GET (replayable), then JSON, then the shortest URL."""
    return sorted(candidates, key=lambda c: (not c.body_has_needle, bool(c.approx), c.method != "GET",
                                             "json" not in c.mime.lower(), len(c.url)))
```

- `sorted` with a tuple key: Python compares the first item, then the second if tied, and so on. `False` sorts before `True`, so each test below puts the "good" case first.
- Order of preference: (1) the answer contains the needle; (2) an exact match before a cents/key match; (3) `GET` before other methods (we can replay a GET safely); (4) JSON before other types; (5) the shortest URL (usually the main product API, not a long tracking URL).
- The test `test_rank_puts_replayable_json_with_needle_first` checks the order.

### Safe clicks (part of the safety design)

Some values sit behind a tab or a "Show more" button. A person would click it. The tool can click for you, but ONLY if YOU name the element (`--click "#show"`), only up to 3 times, and only if the element is read-only. The tool never goes hunting for buttons by itself.

```python
MAX_CLICKS = 3
_RISKY_WORDS = (
    "buy", "purchase", "order", "checkout", "check out", "pay", "cart", "basket", "bag", "delete", "remove", "cancel",
    "unsubscribe", "subscribe", "sign in", "signin", "sign up", "signup", "log in", "login", "logout", "log out",
    "register", "submit", "send", "confirm", "reserve", "book now", "donate", "vote", "follow", "post", "publish",
    "upload", "download", "install", "password", "accept all", "wishlist", "like",
```

(The list goes on with French words: `acheter`, `commander`, `payer`, `panier`, `supprimer`, `se connecter`, and so on.) These are words of actions with consequences: buying, deleting, signing in, subscribing, posting.

```python
_SAFE_TAGS = {"a", "button", "div", "span", "li", "summary", "label", "details", "p", "h1", "h2", "h3", "h4", "td", "tr",
              "th", "img", "section", "article", "ul"}
```

The kinds of tag that may be clicked.

```python
_INFO_JS = """
const el = document.querySelector(arguments[0]); if (!el) return null;
const form = el.closest('form'); const r = el.getBoundingClientRect();
const label = [el.getAttribute('aria-label'), el.getAttribute('title'), el.id, el.getAttribute('name'),
               (el.className && el.className.toString()) || ''].filter(Boolean).join(' ');
return {tag: el.tagName.toLowerCase(), type: (el.getAttribute('type') || '').toLowerCase(),
        text: (el.innerText || el.value || '').slice(0, 80), label: label.slice(0, 160),
        href: el.getAttribute('href'), inForm: !!form, role: (el.getAttribute('role') || '').toLowerCase(),
        visible: r.width > 0 && r.height > 0};
"""
```

This is JavaScript (inside a Python string) that runs INSIDE the page. It looks the element up by its CSS selector and returns facts: the tag, its `type`, the visible text, a label (id, name, class, aria-label...), the `href` of a link, whether it sits in a `<form>`, its role, and whether it has a size on screen (`visible`). The Python code decides with these facts; the JavaScript only reads.

```python
def click_refusal(info: dict | None) -> str | None:
    """Why this element must NOT be clicked (None = safe). Conservative on purpose: when in doubt, refuse."""
    import re
    if not info:
        return "no element matches this selector"
    if not info.get("visible"):
        return "the element is not visible (a person could not click it)"
    tag, kind = info.get("tag", ""), info.get("type", "")
    if tag in ("input", "select", "textarea") or kind in ("submit", "password", "file", "image", "reset"):
        return f"a form field or submit control (<{tag} type={kind or '-'}>): the tool never fills or submits forms"
    if tag == "button" and info.get("inForm") and kind != "button":
        return "a button inside a form that submits it: the tool never submits forms"
    if tag not in _SAFE_TAGS and info.get("role") not in ("button", "tab", "link", "menuitem"):
        return f"<{tag}> is not an ordinary clickable element"
```

The function returns `None` if the click is safe, otherwise the REASON it is refused. The checks, in order:

1. No element found: refuse.
2. Not visible: a person could not click it, so the tool must not either.
3. Form fields and submit controls (`input`, `select`, `textarea`, type `submit`/`password`...): the tool never fills or submits forms.
4. A `<button>` inside a `<form>`: in HTML a button in a form submits it by default, unless its type is `button`. Refuse. (The test `test_forms_navigation_and_invisible_things_are_refused` has a case for exactly this.)
5. An unusual tag (for example `canvas`) unless its role says it is a button, tab, link or menu item.

```python
    href = (info.get("href") or "").strip().lower()
    if href and not (href.startswith("#") or href.startswith("javascript:")):
        return "a link that navigates to another page: every page needs its own robots.txt check, so give that URL instead"
    words = f" {info.get('text', '')} {info.get('label', '')} ".lower()
    for word in _RISKY_WORDS:
        if re.search(r"(?<![a-z])" + re.escape(word), words):
            return f"it looks like an action with consequences ('{word}'): the tool only opens read-only content"
    return None
```

6. A link that goes to another page is refused. Only `#` (same page) and `javascript:` links pass. Reason (legal): every new page needs its own robots.txt check, and a click would skip that check. The user must give that URL to the tool instead. The demo page `/p/click` has `<a id="nav" href="/private/page">` and the real-browser test proves it is never followed.
7. Risky words: the text and the label of the element are searched for each risky word. The regex `(?<![a-z])word` means the word must START at the beginning of a word (not preceded by a letter). So `Buy now` is refused, and `Add to cart` is refused because of `cart`.
8. If all checks pass, return `None`: safe.

The docstring says it clearly: "Conservative on purpose: when in doubt, refuse." A wrongly refused click costs you a retry. A wrongly allowed click could buy something.

```python
def _do_clicks(driver, selectors, result, sleep) -> None:
    """Click at most MAX_CLICKS elements; looks at 2x as many selectors so a refused one does not use up a click."""
    for selector in (selectors or [])[:MAX_CLICKS * 2]:
        if len(result.clicked) >= MAX_CLICKS:
            break
        info = driver.execute_script(_INFO_JS, selector)
        reason = click_refusal(info)
        if reason:
            result.click_notes.append(f"{selector}: not clicked, {reason}")
            continue
        driver.execute_script("document.querySelector(arguments[0]).click()", selector)
        result.clicked.append(selector)
        sleep(1.5)                                       # let the page ask its API
```

- Look at no more than 6 selectors (`MAX_CLICKS * 2`), so a refused selector does not use up one of the 3 allowed clicks.
- For each: ask the page for the facts (`execute_script(_INFO_JS, selector)`), decide with `click_refusal`.
- If refused: write the reason in `click_notes` (the user will see "#buy: not clicked, it looks like an action with consequences ('buy')") and go on.
- If safe: click it with JavaScript, remember it in `clicked`, and wait 1.5 seconds so the page has time to call its API.
- The triage prints clicked elements as "Clicked (read-only, as you asked)", and the refusals as warnings.

### `find_browser` and `make_driver` (start a polite browser)

```python
def find_browser() -> str | None:
    """'chrome' or 'edge', whichever is installed (Chrome first)."""
    local = Path.home() / "AppData" / "Local"
    ...
    if any(p and Path(p).exists() for p in chrome):
        return "chrome"
    if any(p and Path(p).exists() for p in edge):
        return "edge"
    return None
```

(The `...` stands for two lists of usual install paths of Chrome and Edge.) Chrome and Edge are both "Chromium" browsers: same protocol, same code. The function returns the name of the first one it finds on disk, or `None`.

```python
def make_driver(browser: str = "auto", headless: bool = True):
    from selenium import webdriver                      # imported here: layers 0-2 work without Selenium
    if browser == "auto":                               # APIFINDER_BROWSER=chrome|edge forces a choice (used by the CI)
        browser = os.environ.get("APIFINDER_BROWSER", "auto")
    name = find_browser() if browser == "auto" else browser
    if name is None:
        raise RuntimeError("no Chrome or Edge found")
    options = webdriver.EdgeOptions() if name == "edge" else webdriver.ChromeOptions()
    if headless:
        options.add_argument("--headless=new")
    options.add_argument(f"--user-agent={config.USER_AGENT}")       # honest, in the browser too
    options.add_argument("--blink-settings=imagesEnabled=false")    # a browser is heavy: no images
    options.add_argument("--disable-gpu")
    options.add_argument("--disable-dev-shm-usage")                 # small /dev/shm in containers and CI
```

- The `import` is inside the function: Selenium is only needed when a browser is really started.
- The browser name comes from the argument, or from the variable `APIFINDER_BROWSER`, or is auto-detected. If none is found: a clear error, not a crash.
- `--headless=new`: no window (use `--show` on the command line to see it).
- `--user-agent=...config.USER_AGENT`: the browser also introduces itself with the honest name `ApiFinder` plus a contact link, never as a normal user's Chrome. This is a core rule: the tool never hides that it is automated.
- `imagesEnabled=false`: images are a large part of a page's weight. The tool does not need them, so the site serves less data.
- `--disable-dev-shm-usage`: containers and the CI have a very small shared-memory folder (`/dev/shm`), and this option avoids crashes there. `--disable-gpu` turns off the graphics card, which a browser without a window does not need.

```python
    if (hasattr(os, "geteuid") and os.geteuid() == 0) or os.environ.get("APIFINDER_NO_SANDBOX"):
        # Chrome refuses to start as root without this; in Docker the container itself is the sandbox (set in the Dockerfile)
        options.add_argument("--no-sandbox")
    options.page_load_strategy = "eager"                            # we wait for the value ourselves: do not wait for ads
    for key in ("goog:loggingPrefs", "ms:loggingPrefs"):
        options.set_capability(key, {"performance": "ALL"})
    driver = webdriver.Edge(options=options) if name == "edge" else webdriver.Chrome(options=options)
    driver.set_page_load_timeout(config.TIMEOUT)
    driver._finder_browser = name
    return driver
```

- `--no-sandbox` is added only when the program runs as root (Linux) or when `APIFINDER_NO_SANDBOX` is set (the Docker image sets it, because the container itself isolates the browser). It is not on by default: the browser's own protection stays on normally.
- `page_load_strategy = "eager"`: `driver.get` returns as soon as the page structure (the DOM) is ready, without waiting for every ad and image. The code waits for the needle by itself (explicit wait, see `capture`).
- `set_capability(... {"performance": "ALL"})`: this switch turns on the "performance" log, the stream of CDP network events that `parse_performance_log` reads. Chrome uses the key `goog:loggingPrefs`, Edge uses `ms:loggingPrefs`.
- `set_page_load_timeout(config.TIMEOUT)`: a page that never loads stops after 20 seconds.
- `driver._finder_browser = name` remembers the browser name so the report can show "edge" or "chrome".

### `_fetch_body`: ask the browser for the answer of a call

```python
def _fetch_body(driver, request_id: str) -> str | None:
    try:
        result = driver.execute_cdp_cmd("Network.getResponseBody", {"requestId": request_id})
    except Exception:                                    # body evicted or not available
        return None
    body = result.get("body", "")
    if result.get("base64Encoded"):
        body = base64.b64decode(body).decode("utf-8", "replace")
    return body if len(body) <= MAX_BODY else None
```

- `execute_cdp_cmd("Network.getResponseBody", ...)` sends a CDP command: "give me the saved answer of request number X". This is the reason the log has `request_id`.
- If the browser no longer has it, the function returns `None`: that candidate is simply not analysed. No crash.
- The CDP may send the body encoded in base64 (a text-safe encoding for binary data). Then we decode it. `"replace"` means a bad byte becomes `?` rather than an error.
- An answer above 2 MB returns `None` (not a product API).

### `capture`: the main function (one polite visit)

```python
def capture(url: str, needle: Needle, browser: str = "auto", headless: bool = True, wait_seconds: float = 15,
            driver_factory=None, sleep=time.sleep, mode: str = "value",
            clicks: list[str] | None = None) -> CaptureResult:
    """Load `url` once, wait until the needle is visible, return the calls ranked (needle-bearing first)."""
    started = time.perf_counter()
    result = CaptureResult()
    driver = None
    try:
        driver = (driver_factory or (lambda: make_driver(browser, headless)))()
        result.browser = getattr(driver, "_finder_browser", "browser")
        driver.get(url)
        if clicks:
            sleep(1.0)                                   # let the page build its buttons first
            _do_clicks(driver, clicks, result, sleep)
```

- `driver_factory` and `sleep` are "injection" parameters. In tests we pass a fake driver and a `sleep` that does nothing. The tests run in milliseconds and need no browser. In real use the defaults start Chrome or Edge and really sleep.
- The page is loaded ONCE with `driver.get(url)`. One page load, not a crawl.
- If the user gave `clicks`, wait 1 second for the page to build its buttons, then run the safe clicks.

```python
        deadline = time.monotonic() + wait_seconds
        scrolled = False
        text = ""
        while True:                                      # explicit wait: until the needle is on screen
            text = driver.execute_script("return document.body ? document.body.innerText : ''") or ""
            if needle.search(text):
                result.needle_in_rendered = True
                break
            if time.monotonic() >= deadline:
                if scrolled:
                    break
                scrolled = True                          # one scroll to the bottom: lazy / infinite lists load there
                driver.execute_script("window.scrollTo(0, document.body ? document.body.scrollHeight : 0)")
                deadline = time.monotonic() + min(4.0, wait_seconds)
                continue
            sleep(0.25)
```

This is the explicit wait, the heart of the layer:

- A fixed `sleep(10)` would be either too short (the page is slow) or wasteful (the page was ready in 1 second). Instead, loop: read the text visible on screen (`document.body.innerText`) every 0.25 seconds.
- As soon as the needle appears, set `needle_in_rendered = True` and stop (`break`).
- If the deadline (15 seconds by default) passes: scroll to the bottom ONCE (lazy lists load more items when you scroll) and wait up to 4 more seconds. If that also times out, stop. The time is bounded; the loop cannot run forever.
- Test: `test_capture_waits_then_finds_the_hidden_api` gives the fake page the texts `loading`, `loading`, `Polo ₹ 1,499` and checks that the capture waits and then succeeds. `test_capture_times_out_when_needle_never_shows_and_still_quits` checks the timeout.

```python
        if not result.needle_in_rendered and isinstance(text, str):
            result.blocked = blocks.detect_block(200, {}, text)
        candidates = parse_performance_log(driver.get_log("performance"))
        for candidate in candidates:
            body = _fetch_body(driver, candidate.request_id)
            if body is not None:
                analyze_body(candidate, body, needle, mode)
        result.candidates = rank(candidates)
```

- If the needle never appeared, check whether the rendered page is a bot-protection page (Cloudflare, a captcha...). If yes, `result.blocked` gets its name. The triage then STOPS with the verdict `blocked` instead of saying "not found". The tool never fights a protection.
- Read the performance log, turn it into candidates, fetch each answer body, analyse it with the needle, and rank the list (needle-bearing first).

```python
    except Exception as error:
        result.error = f"{type(error).__name__}: {str(error).splitlines()[0] if str(error) else ''}".strip()
    finally:
        if driver is not None:
            try:
                driver.quit()
            except Exception:
                pass
        result.seconds = time.perf_counter() - started
    return result
```

- Any error (no browser, a timeout...) is turned into a short text in `result.error`. The program does not crash; the triage reports it as an `error` verdict. Test: `test_capture_reports_browser_errors_instead_of_crashing`.
- `finally` ALWAYS runs: `driver.quit()` closes the browser even if something failed. Otherwise browser processes would stay open in the background. The tests check `driver.quit_called`.
- `result.seconds` is the total time of the visit. The triage divides it by the replay time to show "X times faster than the browser".

## 5.3 Inputs and outputs

Input of `capture`: the `url` (already allowed by robots.txt), the `needle`, and options: `browser` (`auto`, `chrome`, `edge`), `headless`, `wait_seconds` (15), `mode` (`value` or `key`), `clicks` (a list of CSS selectors), and for tests `driver_factory` and `sleep`.

Output: a `CaptureResult` with `candidates` (ranked list of `Candidate`), `needle_in_rendered`, `seconds`, `browser`, `error`, `blocked`, `clicked`, `click_notes`.

How the triage uses it (`_browser_layers` in `finder/triage.py`):

- no candidate has the needle and the needle was seen on screen: verdict `L4` (a browser is needed);
- no candidate has the needle and it was not seen: verdict `not_found` (or `blocked` if a protection page was recognised);
- a candidate has the needle: the best candidate goes on to the robots.txt check of the API itself, and then to Layer 4 (replay).

## 5.4 How to test it

Offline tests (fake browser, no Chrome needed):

- `tests/test_l3.py`: `test_parse_keeps_only_answered_xhr_and_fetch`, `test_analyze_json_body_gives_the_path`, `test_analyze_text_body_and_miss`, `test_rank_puts_replayable_json_with_needle_first`, `test_capture_waits_then_finds_the_hidden_api`, `test_capture_times_out_when_needle_never_shows_and_still_quits`, `test_capture_reports_browser_errors_instead_of_crashing`.
- `tests/test_limits.py` (clicks): `test_read_only_elements_may_be_clicked`, `test_actions_with_consequences_are_refused`, `test_forms_navigation_and_invisible_things_are_refused`, `test_unknown_selector_is_refused`, `test_capture_clicks_only_the_safe_elements_and_says_why_for_the_others`, `test_at_most_three_clicks`.
- `tests/test_limits.py` (cents): `test_analyze_body_prefers_the_exact_value_and_falls_back_to_cents`.
- `tests/test_l4.py`: `test_browser_is_never_started_without_the_flag`, `test_triage_browser_error_is_an_error_verdict`.

Real browser, local shop (opt-in; needs Chrome or Edge and Selenium):

- `tests/test_demo_integration.py`: `test_each_page_lands_in_its_layer` (the five demo pages give L1, L2, L3, L4, refused), `test_hidden_api_details` (the endpoint ends with `/api/product/42`, the headers are exactly `["X-Requested-With"]`, speed-up above 1), `test_a_value_behind_a_click_is_found_with_a_read_only_click`, `test_the_buy_button_and_the_navigating_link_are_never_clicked` (nothing was bought: `shop.Handler.posts == []`; the forbidden link was not followed), `test_cents_in_a_hidden_api_are_found_in_a_real_browser`, `test_match_key_in_a_real_browser`.

Commands:

```
python -m pytest tests/test_l3.py -v
python -m pytest tests/test_limits.py -k "click or refused or consequences" -v
```

Real browser (PowerShell):

```
$env:RUN_BROWSER_TESTS=1; python -m pytest tests/test_demo_integration.py -v
```

By hand. Terminal 1: `python -m demo.shop`. Terminal 2:

```
python -m finder http://127.0.0.1:8800/p/hidden --needle 1499 --browser --show
```

`--show` makes the browser window visible. You should get verdict `L3`, the endpoint `.../api/product/42` and the header `X-Requested-With`. Then try `/p/browseronly` (verdict `L4`) and `/p/click` with `--click "#show" --click "#buy" --click "#nav"` to watch `#buy` and `#nav` being refused. The web page `python -m demo.ui` (open `http://127.0.0.1:8900`) shows the same thing with the layers lighting up.

## 5.5 Questions the professor may ask

**Q1. Why do you need a browser at all? Why not read the API address from the HTML?**
The address is not in the HTML. The page's JavaScript builds the request at run time. Only a browser that runs the JavaScript shows the request. We use the browser as a scout, once, to learn the address. After that, the browser is not needed (Layer 4 replays the call with `requests`).

**Q2. How do you listen to the network without a proxy?**
Chrome and Edge speak the Chrome DevTools Protocol. We switch on the "performance" log in the options. Selenium then gives us the CDP network events, and `Network.getResponseBody` gives the answer of a call.

**Q3. Is it safe to click buttons by code?**
The tool only clicks what the user names, at most 3 times. Everything that could change something is refused: forms, submit buttons, links to other pages (they need their own robots.txt check), and words like buy, cart, delete, sign in, subscribe. When in doubt, it refuses. The real-browser test proves the buy button was never clicked and no POST reached the shop.

**Q4. How do you stay polite and honest with the browser?**
One page load only, images off, an explicit wait (no long fixed sleep), `driver.quit()` in a `finally`, and the honest `ApiFinder` User-Agent in the browser too. The tool does not hide that it is automated, and it stops on a bot-protection page (`blocked`).

---

# 6. `finder/l4_replay.py` : Layer 4 (file), replay the hidden API without a browser

## 6.1 What this layer does

Layer 3 found a candidate API. Layer 4 asks: "Can plain `requests` call it and get the value, without the browser? And what is the SMALLEST set of headers that it needs?"

Example with the demo shop, page `/p/hidden`, API `GET /api/product/42`:

- The demo shop answers `403` unless the request has the header `X-Requested-With: fetch`. (The page's script sends it.)
- The browser recorded the headers it sent for this call (in `candidate.request_headers`): for example `Accept`, `Referer`, `X-Requested-With`, and browser-only headers such as `sec-ch-ua`. A real browser may also send a cookie when it has one.
- Step 1: call with only our honest User-Agent. The shop answers 403. Not enough.
- Step 2: call with the browser's headers, minus the ones we never copy. It works (200 and the price is in the answer).
- Step 3: remove the headers one by one. After each removal, call again. If it still works, the header was not needed and stays removed. At the end only `X-Requested-With` is left.

Here is a real run of `replay` against the running demo shop, with a hand-made candidate (the headers a browser would record, including a cookie and `sec-ch-ua`, which are filtered out):

```
replayable_headers -> {'Accept': '*/*', 'Referer': 'http://127.0.0.1:8812/p/hidden', 'X-Requested-With': 'fetch'}
ReplayResult(ok=True, status=200, seconds=0.016, headers={'X-Requested-With': 'fetch'}, requests_used=5, note='')
```

Five requests: 1 bare + 1 with all headers + 3 removals. The result: the minimal header set is `X-Requested-With` only. A POST candidate is refused without sending anything: `note='POST calls are not replayed yet (only GET).'`.

This is the payoff of the whole tool: the scraper of the future is one `requests.get` with one header, in about 16 milliseconds, instead of a browser that needs seconds.

## 6.2 Walk through the code

### The module rules and the "never replay" list

```python
_NEVER_REPLAY = {"user-agent", "host", "cookie", "authorization", "content-length", "connection", "accept-encoding"}
```

Headers we never copy from the browser:

- `cookie` and `authorization`: these are passwords. They identify a person's session or carry a login token. Copying them would mean using someone's identity. The tool never does that.
- `user-agent`: we always send our own honest one.
- `host`, `content-length`, `connection`, `accept-encoding`: transport details. The `requests` library sets these itself.

```python
@dataclass
class ReplayResult:
    ok: bool
    status: int | None = None
    seconds: float = 0.0                        # time of one successful call with the final headers
    headers: dict = field(default_factory=dict)  # the minimal headers needed (besides our User-Agent)
    requests_used: int = 0
    note: str = ""
```

`ReplayResult` is the answer: `ok` (did the replay work?), the last `status`, the `seconds` of one successful call (to compare with the browser's time), the minimal `headers`, how many requests were used (the budget), and a `note` that explains a failure in plain English.

### `replayable_headers`

```python
def replayable_headers(captured: dict) -> dict:
    """The browser's headers without the ones we never copy (cookies, tokens, browser internals)."""
    return {name: value for name, value in captured.items()
            if name.lower() not in _NEVER_REPLAY and not name.lower().startswith(("sec-", ":"))}
```

A dictionary comprehension: keep a header only if its lowercase name is not in the "never" list AND does not start with `sec-` or `:`.

- `sec-...` headers (like `sec-ch-ua`, `sec-fetch-mode`) describe the browser itself. Sending them from a script would make the script look like a real Chrome. The tool does not pretend to be one.
- Names starting with `:` are HTTP/2 internal pseudo-headers (like `:authority`). They are not real headers a script can send.
- `.lower()` is used because header names are not case-sensitive (`Cookie` and `cookie` are the same).
- Test: `test_never_replays_cookies_tokens_or_browser_internals`.

### `replay`: the start and the rules

```python
def replay(candidate: Candidate, needle: Needle, session, sleep=time.sleep, max_requests: int = 10,
           delay: float | None = None) -> ReplayResult:
    if candidate.method != "GET":
        return ReplayResult(False, note=f"{candidate.method} calls are not replayed yet (only GET).")

    delay = config.DELAY_SECONDS if delay is None else delay
    used = 0
```

- Only `GET`. A POST can change something on the server (create an order, send a message). The tool never sends a POST (test `test_post_is_not_replayed`: `session.calls == []`, nothing was sent). The triage reports such a candidate as `L3_post` and shows the call to the user to check by hand.
- `delay` defaults to `config.DELAY_SECONDS` (2 seconds). `used` counts requests for the budget. `session` and `sleep` are injected so tests can use a fake.

### `attempt`: one polite request

```python
    def attempt(extra: dict):
        nonlocal used
        sleep(delay)
        used += 1
        jar = getattr(session, "cookies", None)
        if jar is not None:                                    # a requests.Session remembers cookies: forget them,
            jar.clear()                                        # a replay must never carry a session along
        started = time.perf_counter()                          # fine clock: a fast call is a few milliseconds
        response = session.get(candidate.url, timeout=config.TIMEOUT,
                               headers={"User-Agent": config.USER_AGENT, **extra}, allow_redirects=False)
        return response, time.perf_counter() - started                # a redirect is never followed unchecked
```

- `nonlocal used`: lets the inner function change the counter of the outer function.
- `sleep(delay)` BEFORE every request: a pause between calls, as everywhere in the tool.
- `used += 1` counts the budget.
- The cookie jar is cleared before every call. A `requests.Session` stores cookies that the server sets. If the session had received a cookie earlier, it would send it again by itself. Clearing the jar guarantees that a replay carries no session (test `test_replay_never_carries_cookies`: `session.cookies_at_call == [0]`).
- The request: our honest User-Agent first, then the `extra` headers on top. `**extra` unpacks the dictionary into the headers.
- `allow_redirects=False`: if the API answers with a redirect, `requests` does NOT follow it. A redirect could lead to another site or to a page that robots.txt forbids. A 3xx answer is simply not a success, so the replay stops there.
- `time.perf_counter()` gives a very precise clock: a fast API call takes a few milliseconds.

### `good`: what counts as success

```python
    def good(response) -> bool:
        if response.status_code != 200:
            return False
        text = fetch.decode(response)
        if not candidate.approx:                                  # the normal case: the value itself is in the answer
            return bool(needle.search(text))
        try:                                                      # cents / key match: check the JSON, not the text
            return bool(find_in_json(json.loads(text), needle, mode=candidate.approx))
        except ValueError:
            return False
```

- A success needs BOTH a status `200` AND the needle still inside the answer. The docstring says it: "A 200 is only a success if the body still contains the needle." Some APIs answer 200 with an empty list or an error message. The test `test_a_200_without_the_value_is_not_a_success` proves that this is not counted as success.
- `fetch.decode(response)` decodes the bytes into text correctly (UTF-8 first when the server did not declare a charset). Without this, a needle with `£` or `€` could miss because of wrong decoding.
- If the candidate was an approximate match (cents or key), the replay checks the same way: it parses the JSON and runs `find_in_json` in the same mode.

### The three steps

```python
    response, seconds = attempt({})
    if good(response):
        return result(True, response, seconds, {})
    if response.status_code == 429:
        return result(False, response, 0.0, {}, "429 too many requests: stopped. Wait before trying again.")
```

- Step 1: try with no extra headers at all. If it works, the answer is "no extra header is needed" (`headers={}`). Test: `test_works_with_only_the_honest_user_agent`, `requests_used == 1`.
- Status `429` means "too many requests". The server asks us to slow down. The tool STOPS at once, with no second try (test `test_429_stops_at_once`: only one call was made).

```python
    full = replayable_headers(candidate.request_headers)
    if not full or used >= max_requests:
        return result(False, response, 0.0, {}, f"Answered {response.status_code} without extra headers.")
    response, seconds = attempt(full)
    if not good(response):
        reason = "blocked" if response.status_code in (403, 429) else "no longer returns the value"
        return result(False, response, 0.0, {}, f"Even with the browser's headers the call {reason} "
                      f"({response.status_code}). It needs cookies, a token or page state: keep the browser path.")
```

- Step 2: take the headers the browser sent, remove the forbidden ones (`replayable_headers`), and try again. If there are no headers to add, or the budget is used up, give up with a clear note.
- If even this fails, the API needs something we refuse to copy (a cookie, a token, page state). The tool does NOT try to force it. It says: "keep the browser path". The triage then gives the verdict `L4`. Test: `test_needs_state_is_reported_not_forced` (`requests_used == 2`: the bare call and the call with headers, then stop).

```python
    current, best_seconds = dict(full), seconds
    for name in list(full):                                    # remove one header at a time
        if used >= max_requests:
            break
        trial = {k: v for k, v in current.items() if k != name}
        trial_response, trial_seconds = attempt(trial)
        if good(trial_response):
            current, best_seconds = trial, trial_seconds
        elif trial_response.status_code == 429:
            break
    return result(True, response, best_seconds, current)
```

- Step 3, the pruning. `current` starts as the full working header set. For each header name, build a `trial` set without it and call again.
  - If the call still works: that header is not needed. Keep it removed (`current = trial`).
  - If it fails: the header IS needed. Keep it (the loop moves on; `current` did not change).
  - A 429 stops the loop at once.
- `for name in list(full)`: `list(...)` makes a copy of the names, so the loop is safe while `current` changes.
- The budget check `used >= max_requests` (default 10) stops the pruning early. In that case `current` is still a set that works, just not the smallest one (test `test_budget_is_respected`).
- At the end: success with the minimal header set and the time of the last successful call.

The result goes back to `finder/triage.py`, which also computes `speedup = browser seconds / replay seconds` (the real demo test requires it to be above 1; the offline test with 4.0 s against 0.05 s gives about 80).

## 6.3 Inputs and outputs

Input of `replay(candidate, needle, session, sleep, max_requests=10, delay=None)`:

- `candidate`: a `Candidate` from Layer 3 (needs `url`, `method`, `request_headers`, `approx`).
- `needle`, a `session` (a `requests.Session` in real use), `sleep`, the request budget and the delay.

Output: a `ReplayResult` with `ok`, `status`, `seconds`, `headers` (the minimal set), `requests_used`, `note`.

Before the replay, the triage already did two safety things: it checked the robots.txt of the API's own address (the API may be on another host or path, and may be forbidden: verdict `api_forbidden`, never called), and it refused non-GET calls (verdict `L3_post`).

## 6.4 How to test it

- `tests/test_l4.py`:
  - `test_works_with_only_the_honest_user_agent`
  - `test_finds_the_minimal_headers`
  - `test_never_replays_cookies_tokens_or_browser_internals`
  - `test_needs_state_is_reported_not_forced`
  - `test_429_stops_at_once`
  - `test_a_200_without_the_value_is_not_a_success`
  - `test_post_is_not_replayed`
  - `test_budget_is_respected`
  - `test_replay_never_carries_cookies`
  - `test_triage_l3_with_speedup`, `test_api_forbidden_by_its_own_robots_is_never_called`, `test_triage_l4_when_replay_fails_but_keeps_the_evidence`, `test_triage_l4_when_only_the_rendered_page_has_it`
- `tests/test_limits.py`: `test_cents_in_a_hidden_api_are_replayed_and_checked_as_json`.
- `tests/test_demo_integration.py` (real browser, opt-in): `test_hidden_api_details`.

The offline tests use a small fake `ApiSession` that answers 200 only if the required headers are present. That is how the tests prove the pruning logic without any network.

Commands:

```
python -m pytest tests/test_l4.py -v
$env:RUN_BROWSER_TESTS=1; python -m pytest tests/test_demo_integration.py -k hidden -v
```

Try the replay alone on the shop (the shop must run: `python -m demo.shop`). First see that the API refuses a bare call, then accepts the header (PowerShell, `curl.exe` is the real curl):

```
curl.exe -i http://127.0.0.1:8800/api/product/42
curl.exe -i -H "X-Requested-With: fetch" http://127.0.0.1:8800/api/product/42
```

The first answer is `403` with `missing X-Requested-With header`. The second is `200` with the product JSON. This is exactly what Layer 4 discovers by itself.

## 6.5 Questions the professor may ask

**Q1. Why not copy all the browser headers, including cookies? It would work more often.**
Cookies and tokens are like passwords tied to a session. Copying them would mean using someone's identity and getting around access control. The tool refuses on purpose. If the API needs them, the tool says so ("keep the browser path") and does not force it.

**Q2. Why remove the headers one by one?**
To find the MINIMAL set. A shorter header set means a simpler scraper that is easier to maintain, and it shows the student which header really matters (here `X-Requested-With`). It also avoids sending useless browser data.

**Q3. Why only GET? What about POST?**
A POST can change something on the server (an order, a message). The tool must never do that by itself. A POST candidate is reported as `L3_post` and the user sees the call to check manually.

**Q4. What if the server answers 429, or redirects?**
A 429 stops everything at once. A redirect is never followed in the replay (`allow_redirects=False`): it could lead to another site or to a page robots.txt forbids. A non-200 answer is a failure, not a success.

---

# 7. Putting it together (one glance)

| Layer / file | Needs a browser? | Extra downloads | Evidence it gives | Demo page |
|---|---|---|---|---|
| L1, `l1_html.py` | no | 0 (uses the page already downloaded) | CSS selector (and attribute) | `/p/static` |
| L2, `l2_embedded.py` | no | 0 | JSON path (and source: JSON-LD, `__NEXT_DATA__`, `window.__X__`) | `/p/embedded` |
| L3, `l3_network.py` | yes, once, to look | 1 browser page load | the hidden API URL, method, headers, JSON path | `/p/hidden` |
| L4 file, `l4_replay.py` | no | 1 to 10 small `requests` | minimal headers, replay time, speed-up | `/p/hidden` |
| Verdict `L4` (no replayable API) | yes, really needed | - | "needle only visible after JavaScript" | `/p/browseronly` |

How `finder/triage.py` chains them: robots.txt (L0) -> download the page once -> `search_html` (L1) -> `search_embedded` (L2, with `"cents"` as a second try) -> only if `use_browser=True`: `capture` (L3) -> robots.txt of the API itself -> `replay` (L4) -> verdict. At every step it stops at the first success. A bot-protection page or a robots.txt refusal stops the whole run: the tool never fights a protection.

The one sentence to remember for the presentation: "The tool climbs the ladder from the cheapest method to the most expensive one, and it always tells you the cheapest way that works, with the proof: a CSS selector, a JSON path, or a hidden API with its minimal headers."
