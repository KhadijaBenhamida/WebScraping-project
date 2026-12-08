"""The triage: legal gate, then the cheapest layer first, stop at the first layer that finds the needle.

L0 robots.txt -> L1 HTML (text, then attributes) -> L2 embedded JSON (then raw script text)
-> (only with use_browser=True) L3 hidden API found in the browser network log, confirmed by a replay with requests
-> L4 browser really needed.  A URL that is itself JSON is answered directly ("api_direct").
A bot-protection page ("blocked") stops the run: the tool never fights a protection.
Every useful verdict also carries a ready-to-run Python script (and a curl line for APIs): see snippet.py.
"""
import json
import time
from dataclasses import dataclass, field

import requests

from . import blocks, config, fetch, hints, l3_network, l4_replay, legal, snippet
from .l1_html import search_html
from .l2_embedded import find_in_json, search_embedded
from .needle import Needle

RECOMMENDATION = {
    "L1": "The value is in the raw HTML: requests + BeautifulSoup is enough. No browser needed.",
    "L2": "The value is in JSON embedded in the page: parse that JSON. No browser, no HTML selectors.",
    "L2_raw": ("The value is in the page source, inside a <script> that is not clean JSON (for example "
               "`var data = [...]`): download the page and extract it with a regular expression. No browser needed."),
    "api_direct": "This URL is itself a JSON API: use requests and response.json(). No HTML, no browser.",
    "L3": "A hidden API returns the value: call it directly with requests. No browser needed.",
    "L4": "The value only exists after JavaScript runs in the page: a real browser is needed (the last resort).",
    "not_found": "The needle was not found anywhere, even in the rendered page. Check the value you typed.",
    "api_forbidden": ("A hidden API returns the value, but ITS robots.txt forbids calling it: do not use it. "
                      "(The page itself was allowed, the API is a different rule.)"),
    "L3_post": ("A hidden API returns the value, but it is a POST call. The tool never sends POST requests (they can "
                "change something on the server), so it was NOT replayed. The script below is the call the browser made: "
                "check it yourself, and read the site's terms before using it."),
    "blocked": ("The site answered with a bot-protection page. Stop here: the tool never solves or bypasses these. "
                "Look for an official API, a data export, or ask the owner for permission."),
    "L3_L4": ("Not in the raw HTML nor in embedded data: it arrives later through JavaScript. Run again with "
              "--browser to look for a hidden API (L3) or confirm a browser is needed (L4)."),
}


@dataclass
class Verdict:
    url: str
    needle: str
    layer: str                      # refused | error | blocked | L1 | L2 | api_direct | L3 | L3_post | L4 | api_forbidden | not_found | L3_L4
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


def _browser_layers(verdict_base: dict, url, needle, session, sleep, used, capture_fn, replay_fn) -> Verdict:
    """Layers 3 and 4: only reached when the page needs JavaScript."""
    sleep(config.DELAY_SECONDS)                                   # the page was just downloaded: pause before the browser
    capture = (capture_fn or l3_network.capture)(url, needle)
    used += 1                                                     # one page load in the browser
    verdict_base = {**verdict_base, "requests_used": used}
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
    shown = f" (JSON path: {path})" if path else ""
    evidence = [f"{capture.browser} recorded {len(capture.candidates)} API call(s); this one answers with the value: "
                f"{best.method} {best.url}{shown}"]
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
           capture_fn=None, replay_fn=None) -> Verdict:
    """Run the layers on `url`. Raises ValueError if the needle is too risky (empty, too short)."""
    needle = Needle(needle_text)
    session = session or make_session()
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
    if response.status_code != 200:
        note = "A challenge or block is a signal to stop, not to bypass." if response.status_code in (403, 429) else ""
        return Verdict(url, needle_text, "error", f"The page answered {response.status_code}. {note}".strip(),
                       legal_reason=decision.reason, warnings=warnings, requests_used=used)

    if is_json:                                                  # the URL is an API, not a page
        try:
            hits = find_in_json(json.loads(text), needle)
        except ValueError:
            hits = []
        if hits:
            evidence = [f"{h.path} = {h.value!r}" for h in hits[:5]]
            verdict = Verdict(url, needle_text, "api_direct", RECOMMENDATION["api_direct"], evidence, warnings,
                              decision.reason, used)
            return _api_extras(verdict, hits[0].path)
        return Verdict(url, needle_text, "not_found", RECOMMENDATION["not_found"],
                       ["The URL answers with JSON, but the needle is not in it. (The tool searches VALUES, not "
                        "key names.)"], warnings, decision.reason, used)

    extra = dict(alternatives=hints.alternatives(text, fetched.url, decision.sitemaps))
    l1 = search_html(text, needle)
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

    l2 = search_embedded(text, needle)
    if l2.found:
        if l2.raw_only:
            evidence = [f"{len(l2.hits)} match(es) in script text. First: ...{h.value}..." for h in l2.hits[:1]]
            if all(h.markup for h in l2.hits):
                warnings.append("The value sits inside HTML markup written by a script: it may be a template that is "
                                "only shown after an action (click, delay). Check it is the data you want.")
            return Verdict(url, needle_text, "L2", RECOMMENDATION["L2_raw"], evidence, warnings, decision.reason,
                           used, **extra)
        evidence = [f"{hit.source} -> {hit.path} = {hit.value!r}" for hit in l2.hits[:5]]
        top = l2.hits[0]
        code = snippet.python_code("L2", fetched.url, source=top.source, path=top.path)
        return Verdict(url, needle_text, "L2", RECOMMENDATION["L2"], evidence, warnings, decision.reason, used,
                       json_path=top.path, python_code=code, **extra)

    searched = (f"Searched the HTML (text and attributes), {l2.blobs_scanned} embedded JSON document(s) and the "
                f"script text: no match.")
    if not use_browser:
        return Verdict(url, needle_text, "L3_L4", RECOMMENDATION["L3_L4"], [searched], warnings, decision.reason, used,
                       **extra)

    base = dict(url=url, needle=needle_text, warnings=warnings, legal_reason=decision.reason)
    verdict = _browser_layers(base, url, needle, session, sleep, used, capture_fn, replay_fn)
    verdict.evidence.insert(0, searched)
    verdict.alternatives = extra["alternatives"]
    return verdict


def _has_needle(text: str, needle: Needle) -> bool:
    """True if the page really contains the value (so a page that merely mentions 'captcha' is not a wall)."""
    return bool(search_html(text, needle).found or search_embedded(text, needle).found)
