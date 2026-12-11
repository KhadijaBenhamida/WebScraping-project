"""The triage: legal gate, then the cheapest layer first, stop at the first layer that finds the needle.

L0 robots.txt -> L1 HTML (text, then attributes) -> L2 embedded JSON (then raw script text)
-> (only with use_browser=True) L3 hidden API found in the browser network log, confirmed by a replay with requests
-> L4 browser really needed.  A URL that is itself JSON is answered directly ("api_direct").
A bot-protection page ("blocked") stops the run: the tool never fights a protection.
Every useful verdict also carries a ready-to-run Python script (and a curl line for APIs): see snippet.py.
"""
import json
import time
from dataclasses import asdict, dataclass, field

import requests

from . import blocks, config, doors as official, fetch, hints, l3_network, l4_replay, legal, snippet, terms
from .l1_html import search_html
from .l1_html import L1Result
from .l2_embedded import _short, find_in_json, search_embedded
from .needle import Needle

RECOMMENDATION = {
    "L1": "The value is in the raw HTML: requests + BeautifulSoup is enough. No browser needed.",
    "L2": "The value is in JSON embedded in the page: parse that JSON. No browser, no HTML selectors.",
    "L2_raw": ("The value is in the page source, inside a <script> that is not clean JSON (for example JavaScript "
               "with unquoted keys): download the page and extract it with a regular expression. No browser needed."),
    "api_direct": "This URL is itself a JSON API: use requests and response.json(). No HTML, no browser.",
    "L3": "A hidden API returns the value: call it directly with requests. No browser needed.",
    "L4": "The value only exists after JavaScript runs in the page: a real browser is needed (the last resort).",
    "not_found": "The needle was not found anywhere, even in the rendered page. Check the value you typed.",
    "api_forbidden": ("A hidden API returns the value, but ITS robots.txt forbids calling it: do not use it. "
                      "(The page itself was allowed, the API is a different rule.)"),
    "L3_post": ("A hidden API returns the value, but it is a POST call. The tool never sends POST requests (they can "
                "change something on the server), so it was NOT replayed. The script below is the call the browser made: "
                "check it yourself, and read the site's terms before using it."),
    "login_wall": ("This content is behind a login. The tool never logs in, never uses your cookies and never guesses "
                   "passwords. If you have an account, look for the site's official API (it gives you your own key) "
                   "or ask the owner for an export."),
    "blocked": ("The site answered with a bot-protection page. Stop here: the tool never solves or bypasses these. "
                "Look for an official API, a data export, or ask the owner for permission."),
    "official_feed": ("The page itself is closed to robots and was left alone. But the publisher's OWN feed, which it "
                      "publishes for programs and robots.txt allows, contains your value. Use the feed, not the page."),
    "L3_L4": ("Not in the raw HTML nor in embedded data: it arrives later through JavaScript. Run again with "
              "--browser to look for a hidden API (L3) or confirm a browser is needed (L4)."),
}


@dataclass
class Verdict:
    url: str
    needle: str
    layer: str                      # official_feed | refused | error | blocked | login_wall | L1 | L2 | api_direct | L3 | L3_post | L4 | api_forbidden | not_found | L3_L4
    recommendation: str
    evidence: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    legal_reason: str = ""
    requests_used: int = 0
    endpoint: str | None = None     # L3: the hidden API
    headers: dict = field(default_factory=dict)    # L3: the minimal headers it needs
    browser_seconds: float | None = None
    replay_seconds: float | None = None
    speedup: float | None = None
    method: str = "GET"                             # the hidden API's HTTP method
    post_data: str | None = None                    # L3_post: the body the browser sent
    selector: str = ""                              # L1: CSS selector of the element holding the value
    json_path: str = ""                             # L2 / API: where the value sits inside the JSON
    python_code: str | None = None                  # a ready-to-run script for the layer that was found
    curl: str | None = None                         # the same call for a terminal (API layers)
    params: list[str] = field(default_factory=list)         # paging parameters seen in the API address
    alternatives: list[str] = field(default_factory=list)   # feeds / sitemaps found for free
    terms_url: str | None = None                    # the terms-of-use page the tool read (check_terms=True)
    terms_verdict: str = ""                         # prohibits | mentions | silent | unread | no_link
    terms: list[str] = field(default_factory=list)  # the sentences about automated access, quoted
    doors: list[dict] = field(default_factory=list)  # official feeds / APIs offered by the site after a stop
    stopped_by: str = ""                             # official_feed: why the page itself was not used (refused|blocked)


def make_session() -> requests.Session:
    session = requests.Session()
    session.headers["User-Agent"] = config.USER_AGENT
    return session


def _api_extras(verdict: Verdict, path: str) -> Verdict:
    """Attach the paging hints and the ready-to-run code to a verdict that has an API address."""
    address = verdict.endpoint or verdict.url
    verdict.json_path = path
    verdict.params = hints.pagination(address)
    verdict.python_code = snippet.python_code(verdict.layer, verdict.url, endpoint=verdict.endpoint, path=path,
                                              headers=verdict.headers, method=verdict.method,
                                              post_data=verdict.post_data)
    verdict.curl = snippet.curl_command(address, verdict.headers, verdict.method, verdict.post_data)
    return verdict


_CENTS_WARNING = ("The value was matched as WHOLE CENTS ({value} for {needle}). That is right only if this site stores "
                  "prices in cents: check it on the page before you rely on it.")
_KEY_NOTE = "The needle was matched as a FIELD NAME (match=key): the evidence shows the value stored under it."


def _approx_warning(approx: str, value, needle) -> list[str]:
    if approx == "cents":
        return [_CENTS_WARNING.format(value=value, needle=needle.raw)]
    if approx == "key":
        return [_KEY_NOTE]
    return []


def _browser_layers(verdict_base: dict, url, needle, session, sleep, used, capture_fn, replay_fn,
                    mode: str = "value", clicks=None) -> Verdict:
    """Layers 3 and 4: only reached when the page needs JavaScript."""
    sleep(config.DELAY_SECONDS)                                   # the page was just downloaded: pause before the browser
    capture = (capture_fn or (lambda u, n: l3_network.capture(u, n, mode=mode, clicks=clicks)))(url, needle)
    used += 1                                                     # one page load in the browser
    verdict_base = {**verdict_base, "requests_used": used}
    notes = list(getattr(capture, "click_notes", []))
    if notes:
        verdict_base["warnings"] = [*verdict_base["warnings"], *notes]
    done = list(getattr(capture, "clicked", []))
    if capture.error:
        return Verdict(**verdict_base, layer="error",
                       recommendation=f"The browser step failed ({capture.error}).")

    best = next((c for c in capture.candidates if c.body_has_needle), None)
    if best is None:
        if getattr(capture, "blocked", None):                     # the browser saw a protection page: stop, do not fight
            return Verdict(**verdict_base, layer="blocked", recommendation=RECOMMENDATION["blocked"],
                           evidence=[f"The page rendered in the browser looks like: {capture.blocked}."],
                           browser_seconds=capture.seconds)
        layer = "L4" if capture.needle_in_rendered else "not_found"
        seen = f"{len(capture.candidates)} API call(s) recorded in {capture.browser}, none contains the value."
        return Verdict(**verdict_base, layer=layer, recommendation=RECOMMENDATION[layer], evidence=[seen],
                       browser_seconds=capture.seconds)

    path = best.json_paths[0] if best.json_paths else ""
    verdict_base["warnings"] = [*verdict_base["warnings"], *_approx_warning(best.approx, "a number", needle)]
    shown = f" (JSON path: {path})" if path else ""
    evidence = [f"{capture.browser} recorded {len(capture.candidates)} API call(s); this one answers with the value: "
                f"{best.method} {best.url}{shown}"]
    if done:
        evidence.insert(0, "Clicked (read-only, as you asked): " + ", ".join(done))
    sleep(config.DELAY_SECONDS)
    api_decision = legal.check(best.url, session, sleep=sleep)    # the API has its own robots.txt (other host? other path?)
    used += 1
    verdict_base["requests_used"] = used
    if not api_decision.allowed:
        evidence.append(f"The API itself is off limits: {api_decision.reason}. It was NOT called.")
        return Verdict(**verdict_base, layer="api_forbidden", recommendation=RECOMMENDATION["api_forbidden"],
                       evidence=evidence, endpoint=best.url, browser_seconds=capture.seconds)

    if best.method != "GET":                                      # never send a POST: it may change something
        evidence.append(f"{best.method} call: not replayed (the tool only sends GET).")
        verdict = Verdict(**verdict_base, layer="L3_post", recommendation=RECOMMENDATION["L3_post"], evidence=evidence,
                          endpoint=best.url, headers=l4_replay.replayable_headers(best.request_headers),
                          browser_seconds=capture.seconds, method=best.method, post_data=best.post_data)
        return _api_extras(verdict, path)

    replay = (replay_fn or l4_replay.replay)(best, needle, session, sleep, max(1, config.MAX_REQUESTS - used))
    verdict_base["requests_used"] = used + replay.requests_used
    if not replay.ok:
        evidence.append(f"Replay without a browser failed: {replay.note}")
        return Verdict(**verdict_base, layer="L4", recommendation=RECOMMENDATION["L4"], evidence=evidence,
                       endpoint=best.url, browser_seconds=capture.seconds)

    speedup = capture.seconds / replay.seconds if replay.seconds > 0 else None
    evidence.append(f"Replay with requests: status {replay.status}, the value is in the answer.")
    evidence.append("Headers needed besides the User-Agent: " + (", ".join(replay.headers) or "none"))
    verdict = Verdict(**verdict_base, layer="L3", recommendation=RECOMMENDATION["L3"], evidence=evidence,
                      endpoint=best.url, headers=replay.headers, browser_seconds=capture.seconds,
                      replay_seconds=replay.seconds, speedup=speedup)
    return _api_extras(verdict, path)


def triage(url: str, needle_text: str, session=None, sleep=time.sleep, use_browser: bool = False,
           capture_fn=None, replay_fn=None, match: str = "value", clicks: list[str] | None = None,
           check_terms: bool = False, find_doors: bool = False) -> Verdict:
    """Run the layers on `url`. Raises ValueError if the needle is too risky (empty, too short).

    match="value" (default): the needle is a value you see. match="key": it is a FIELD NAME in JSON ("tag_name").
    clicks: CSS selectors of read-only elements to click first (tabs, "show more"); risky ones are refused.
    check_terms: also find and read the site's terms of use (one more request, only if robots.txt allows it) and quote
    what they say about automated access.
    find_doors: if the site stops us (robots.txt or a bot wall), look for the doors it publishes for programs on
    purpose (RSS/Atom feed, official API pages) and read the feeds that robots.txt allows. The wall itself is never touched.
    """
    session = session or make_session()
    ctx: dict = {}
    verdict = _run(url, needle_text, session, sleep, use_browser, capture_fn, replay_fn, match, clicks,
                   check_terms, ctx)
    if find_doors and verdict.layer in ("blocked", "refused"):
        _open_doors(verdict, needle_text, session, sleep)
    report = ctx.get("terms")
    if report is not None:
        verdict.terms_url, verdict.terms_verdict, verdict.terms = report.url or None, report.verdict, report.sentences
        verdict.requests_used += ctx.get("terms_requests", 0)
        if report.note:
            verdict.warnings.append(report.note)
        if report.verdict == "prohibits":
            verdict.warnings.insert(0, "THE TERMS OF USE APPEAR TO FORBID AUTOMATED COLLECTION (see the quoted "
                                       "sentences). Do not reuse this data without the owner's permission.")
    return verdict


def _open_doors(verdict: Verdict, needle_text: str, session, sleep) -> None:
    """After a stop, look for the official feed / API of the site. Never retries the page that said no."""
    try:
        sitemaps = legal.check(verdict.url, session, sleep=sleep).sitemaps       # cached: no new request
        result = official.look(verdict.url, Needle(needle_text), session, sleep, sitemaps)
    except Exception as error:                                   # this extra must never break the verdict
        verdict.warnings.append(f"Official doors could not be checked ({type(error).__name__}).")
        return
    verdict.doors = [asdict(d) for d in result.doors]
    verdict.requests_used += result.requests_used
    best = result.best
    if best is None:
        return
    verdict.stopped_by = verdict.layer
    verdict.warnings.insert(0, f"The page itself stays off limits ({'robots.txt' if verdict.stopped_by == 'refused' else 'bot wall'}): "
                               f"the value comes from the publisher's own feed, not from the page.")
    verdict.warnings.append("Many publishers license their feeds for personal, non-commercial reading: read the feed's "
                            "own terms before reusing the content.")
    verdict.layer = "official_feed"
    verdict.recommendation = RECOMMENDATION["official_feed"]
    verdict.endpoint = best.url
    verdict.evidence = [f"Feed: {best.url} ({best.note})", *best.evidence]
    verdict.python_code = official.feed_script(best.url, needle_text)


def _read_terms(html: str, page_url: str, session, sleep, ctx: dict) -> None:
    """Find and read the terms page. Every failure becomes a note: this step must never break the verdict."""
    links = terms.find_terms_links(html, page_url)
    if not links:
        ctx["terms"] = terms.TermsReport(verdict="no_link",
                                         note="No terms-of-use link found on this page: look for them yourself.")
        return
    link = links[0]
    decision = legal.check(link, session, sleep=sleep)
    ctx["terms_requests"] = ctx.get("terms_requests", 0) + 1                # its robots.txt (cached if same site)
    if not decision.allowed:
        ctx["terms"] = terms.TermsReport(link, "unread",
                                         note=f"The terms page ({link}) is off limits to robots ({decision.reason}): "
                                              f"read it yourself.")
        return
    sleep(max(config.DELAY_SECONDS, decision.crawl_delay or 0))
    try:
        fetched = fetch.fetch_page(session, link, sleep)
    except requests.RequestException as error:
        ctx["terms"] = terms.TermsReport(link, "unread", note=f"The terms page could not be downloaded "
                                                              f"({type(error).__name__}): read it yourself.")
        return
    ctx["terms_requests"] += fetched.requests_used
    response = fetched.response
    if fetched.refused or response.status_code != 200 or fetch.not_a_page(response):
        ctx["terms"] = terms.TermsReport(link, "unread", note=f"The terms page ({link}) could not be read by the "
                                                              f"tool: read it yourself.")
        return
    report = terms.analyze_terms(terms.visible_text(fetch.decode(response)), fetched.url)
    if report.verdict == "silent":
        report.note = (f"The terms page ({fetched.url}) says nothing about robots, scraping or automated access: that "
                       f"is not permission, read it yourself.")
    ctx["terms"] = report


def _run(url, needle_text, session, sleep, use_browser, capture_fn, replay_fn, match, clicks, check_terms,
         ctx) -> Verdict:
    if match not in ("value", "key"):
        raise ValueError("match must be 'value' or 'key'")
    needle = Needle(needle_text)
    decision = legal.check(url, session, sleep=sleep)
    used = 1                                                    # the robots.txt request
    warnings = [] if decision.terms_reviewed else ["Terms of use not reviewed for this site: read them yourself."]
    if not decision.allowed:
        return Verdict(url, needle_text, "refused", f"Stopped: {decision.reason}.", legal_reason=decision.reason,
                       warnings=warnings, requests_used=used)
    if decision.signals:
        warnings.append(f"The site publishes usage preferences in robots.txt (Content-Signal: {decision.signals}). "
                        f"They are not rules for this tool, but respect them if you reuse the data.")

    sleep(max(config.DELAY_SECONDS, decision.crawl_delay or 0))   # be polite: pause before the page
    try:
        fetched = fetch.fetch_page(session, url, sleep)
    except requests.RequestException as error:
        return Verdict(url, needle_text, "error", f"The page could not be downloaded ({type(error).__name__}).",
                       legal_reason=decision.reason, warnings=warnings, requests_used=used + 1)
    used += fetched.requests_used
    if fetched.refused:
        return Verdict(url, needle_text, "refused",
                       f"Stopped: the page redirects to {fetched.url}, which is {fetched.refused.reason}.",
                       legal_reason=fetched.refused.reason, warnings=warnings, requests_used=used)
    if fetched.url != url:
        warnings.append(f"Redirected to {fetched.url} (allowed by its robots.txt).")
    if blocks.login_redirect(url, fetched.url):
        return Verdict(url, needle_text, "login_wall", RECOMMENDATION["login_wall"],
                       [f"The page redirects to a sign-in address: {fetched.url}"], warnings, decision.reason, used)
    response = fetched.response
    problem = fetch.not_a_page(response)
    if problem:
        getattr(response, "close", lambda: None)()                 # do not download a file or a monster
        return Verdict(url, needle_text, "error", problem, legal_reason=decision.reason, warnings=warnings,
                       requests_used=used)
    text = fetch.decode(response)
    is_json = "json" in fetch.content_type(response)
    if not is_json:                                              # a protection page is recognised, never fought
        wall = blocks.detect_block(response.status_code, getattr(response, "headers", None), text)
        if wall and not (response.status_code == 200 and _has_needle(text, needle)):
            return Verdict(url, needle_text, "blocked", RECOMMENDATION["blocked"],
                           [f"The answer ({response.status_code}) looks like: {wall}."], warnings,
                           decision.reason, used)
    if response.status_code == 401:
        return Verdict(url, needle_text, "login_wall", RECOMMENDATION["login_wall"],
                       ["The server answered 401: it asks for credentials."], warnings, decision.reason, used)
    if response.status_code != 200:
        note = "A challenge or block is a signal to stop, not to bypass." if response.status_code in (403, 429) else ""
        if response.status_code == 202:
            note = ("202 means accepted but no content: some sites answer it to unknown robots while a bot check runs. "
                    "Stop here; do not retry in a loop.")
        return Verdict(url, needle_text, "error", f"The page answered {response.status_code}. {note}".strip(),
                       legal_reason=decision.reason, warnings=warnings, requests_used=used)

    if is_json:                                                  # the URL is an API, not a page
        try:
            data = json.loads(text)
        except ValueError:
            data = None
        hits = find_in_json(data, needle, mode=match) if data is not None else []
        if not hits and match == "value" and data is not None:
            hits = find_in_json(data, needle, mode="cents")      # 24.90 stored as 2490
        if hits:
            evidence = [f"{h.path} = {_short(h.value)!r}" for h in hits[:5]]
            verdict = Verdict(url, needle_text, "api_direct", RECOMMENDATION["api_direct"], evidence,
                              [*warnings, *_approx_warning(hits[0].approx, hits[0].value, needle)],
                              decision.reason, used)
            return _api_extras(verdict, hits[0].path)
        evidence = ["The URL answers with JSON, but the needle is not in it."]
        if match == "value" and data is not None and find_in_json(data, needle, mode="key"):
            evidence.append("The word IS a field name in this JSON: run again with --match key to find where.")
        return Verdict(url, needle_text, "not_found", RECOMMENDATION["not_found"], evidence, warnings,
                       decision.reason, used)

    if check_terms:
        sleep(config.DELAY_SECONDS)
        _read_terms(text, fetched.url, session, sleep, ctx)
    extra = dict(alternatives=hints.alternatives(text, fetched.url, decision.sitemaps))
    l1 = search_html(text, needle) if match == "value" else L1Result(False)      # a field name is not on screen
    if l1.found:
        first = l1.hits[0]
        evidence = [f"{len(l1.hits)} match(es) in the HTML. First: <{first.tag}> ...{first.snippet}..."]
        if first.selector:
            plural = "" if first.matches == 1 else f" (it selects {first.matches} elements: a list, or a repeated block)"
            evidence.append(f"CSS selector: {first.selector}{plural}")
        code = snippet.python_code("L1", fetched.url, selector=first.selector, matches=first.matches,
                                   attribute=first.attribute)
        return Verdict(url, needle_text, "L1", RECOMMENDATION["L1"], evidence, warnings, decision.reason, used,
                       selector=first.selector, python_code=code, **extra)

    l2 = search_embedded(text, needle, match)
    if not l2.found and match == "value":
        l2 = search_embedded(text, needle, "cents")                # 24.90 stored as 2490 inside the page data
    if l2.found:
        if l2.raw_only:
            evidence = [f"{len(l2.hits)} match(es) in script text. First: ...{h.value}..." for h in l2.hits[:1]]
            if all(h.markup for h in l2.hits):
                warnings.append("The value sits inside HTML markup written by a script: it may be a template that is "
                                "only shown after an action (click, delay). Check it is the data you want.")
            return Verdict(url, needle_text, "L2", RECOMMENDATION["L2_raw"], evidence, warnings, decision.reason,
                           used, **extra)
        evidence = [f"{hit.source} -> {hit.path} = {_short(hit.value)!r}" for hit in l2.hits[:5]]
        top = l2.hits[0]
        warnings.extend(_approx_warning(top.approx, top.value, needle))
        code = snippet.python_code("L2", fetched.url, source=top.source, path=top.path)
        return Verdict(url, needle_text, "L2", RECOMMENDATION["L2"], evidence, warnings, decision.reason, used,
                       json_path=top.path, python_code=code, **extra)

    if blocks.login_form(text):
        return Verdict(url, needle_text, "login_wall", RECOMMENDATION["login_wall"],
                       ["The page is a sign-in form (a password field) and the value is not on it."], warnings,
                       decision.reason, used, **extra)
    searched = (f"Searched the HTML (text and attributes), {l2.blobs_scanned} embedded JSON document(s) and the "
                f"script text: no match.")
    use_browser = use_browser or bool(clicks)                    # asking for clicks means asking for the browser
    if not use_browser:
        return Verdict(url, needle_text, "L3_L4", RECOMMENDATION["L3_L4"], [searched], warnings, decision.reason, used,
                       **extra)

    base = dict(url=url, needle=needle_text, warnings=warnings, legal_reason=decision.reason)
    verdict = _browser_layers(base, url, needle, session, sleep, used, capture_fn, replay_fn, match, clicks)
    verdict.evidence.insert(0, searched)
    verdict.alternatives = extra["alternatives"]
    return verdict


def _has_needle(text: str, needle: Needle) -> bool:
    """True if the page really contains the value (so a page that merely mentions 'captcha' is not a wall)."""
    return bool(search_html(text, needle).found or search_embedded(text, needle).found)
