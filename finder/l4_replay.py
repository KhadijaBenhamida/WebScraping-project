"""Layer 4: replay the hidden API with plain `requests`, without a browser.

1. Try with only our honest User-Agent.
2. If that fails, try again with the headers the browser itself sent for this call (nothing invented).
3. Remove them one by one: what is left is the MINIMAL set of headers the API really needs.

Rules: we never replay cookies or tokens (they are passwords), only GET calls, a pause before every request,
a request budget, and a 429 stops everything at once. A 200 is only a success if the body still contains the needle.
"""
import json
import time
from dataclasses import dataclass, field

from . import config, fetch
from .l2_embedded import find_in_json
from .l3_network import Candidate
from .needle import Needle

_NEVER_REPLAY = {"user-agent", "host", "cookie", "authorization", "content-length", "connection", "accept-encoding"}


@dataclass
class ReplayResult:
    ok: bool
    status: int | None = None
    seconds: float = 0.0                        # time of one successful call with the final headers
    headers: dict = field(default_factory=dict)  # the minimal headers needed (besides our User-Agent)
    requests_used: int = 0
    note: str = ""


def replayable_headers(captured: dict) -> dict:
    """The browser's headers without the ones we never copy (cookies, tokens, browser internals)."""
    return {name: value for name, value in captured.items()
            if name.lower() not in _NEVER_REPLAY and not name.lower().startswith(("sec-", ":"))}


def replay(candidate: Candidate, needle: Needle, session, sleep=time.sleep, max_requests: int = 10,
           delay: float | None = None) -> ReplayResult:
    if candidate.method != "GET":
        return ReplayResult(False, note=f"{candidate.method} calls are not replayed yet (only GET).")

    delay = config.DELAY_SECONDS if delay is None else delay
    used = 0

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

    def result(ok, response, seconds, headers, note=""):
        return ReplayResult(ok, response.status_code if response is not None else None, seconds, headers, used, note)

    response, seconds = attempt({})
    if good(response):
        return result(True, response, seconds, {})
    if response.status_code == 429:
        return result(False, response, 0.0, {}, "429 too many requests: stopped. Wait before trying again.")

    full = replayable_headers(candidate.request_headers)
    if not full or used >= max_requests:
        return result(False, response, 0.0, {}, f"Answered {response.status_code} without extra headers.")
    response, seconds = attempt(full)
    if not good(response):
        reason = "blocked" if response.status_code in (403, 429) else "no longer returns the value"
        return result(False, response, 0.0, {}, f"Even with the browser's headers the call {reason} "
                      f"({response.status_code}). It needs cookies, a token or page state: keep the browser path.")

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
