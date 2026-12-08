"""The triage: legal gate, then the cheapest layer first, stop at the first layer that finds the needle."""
import time
from dataclasses import dataclass, field

import requests

from . import config, legal
from .l1_html import search_html
from .l2_embedded import search_embedded
from .needle import Needle

RECOMMENDATION = {
    "L1": "The value is in the raw HTML: requests + BeautifulSoup is enough. No browser needed.",
    "L2": "The value is in JSON embedded in the page: parse that JSON. No browser, no HTML selectors.",
    "L3_L4": ("Not in the raw HTML nor in embedded data: it arrives later through JavaScript. Next steps (not built "
              "yet): record the network calls to find a hidden API (L3), otherwise a real browser is needed (L4)."),
}


@dataclass
class Verdict:
    url: str
    needle: str
    layer: str                      # "refused" | "error" | "L1" | "L2" | "L3_L4"
    recommendation: str
    evidence: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    legal_reason: str = ""
    requests_used: int = 0


def make_session() -> requests.Session:
    session = requests.Session()
    session.headers["User-Agent"] = config.USER_AGENT
    return session


def triage(url: str, needle_text: str, session=None, sleep=time.sleep) -> Verdict:
    """Run the layers on `url`. Raises ValueError if the needle is too risky (empty, too short)."""
    needle = Needle(needle_text)
    session = session or make_session()
    decision = legal.check(url, session)
    used = 1                                                    # the robots.txt request
    warnings = [] if decision.terms_reviewed else ["Terms of use not reviewed for this site: read them yourself."]
    if not decision.allowed:
        return Verdict(url, needle_text, "refused", f"Stopped: {decision.reason}.", legal_reason=decision.reason,
                       warnings=warnings, requests_used=used)

    sleep(max(config.DELAY_SECONDS, decision.crawl_delay or 0))   # be polite: pause before the page
    try:
        response = session.get(url, timeout=config.TIMEOUT, headers={"User-Agent": config.USER_AGENT})
    except requests.RequestException as error:
        return Verdict(url, needle_text, "error", f"The page could not be downloaded ({type(error).__name__}).",
                       legal_reason=decision.reason, warnings=warnings, requests_used=used + 1)
    used += 1
    if response.status_code != 200:
        note = "A challenge or block is a signal to stop, not to bypass." if response.status_code in (403, 429) else ""
        return Verdict(url, needle_text, "error", f"The page answered {response.status_code}. {note}".strip(),
                       legal_reason=decision.reason, warnings=warnings, requests_used=used)

    html = response.text
    l1 = search_html(html, needle)
    if l1.found:
        evidence = [f"{len(l1.hits)} match(es) in visible text. First: <{h.tag}> ...{h.snippet}..." for h in l1.hits[:1]]
        return Verdict(url, needle_text, "L1", RECOMMENDATION["L1"], evidence, warnings, decision.reason, used)

    l2 = search_embedded(html, needle)
    if l2.found:
        evidence = [f"{hit.source} -> {hit.path} = {hit.value!r}" for hit in l2.hits[:5]]
        return Verdict(url, needle_text, "L2", RECOMMENDATION["L2"], evidence, warnings, decision.reason, used)

    evidence = [f"Searched the visible text and {l2.blobs_scanned} embedded JSON document(s): no match."]
    return Verdict(url, needle_text, "L3_L4", RECOMMENDATION["L3_L4"], evidence, warnings, decision.reason, used)
