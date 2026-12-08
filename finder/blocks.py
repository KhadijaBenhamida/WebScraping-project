"""Recognise a bot-protection page (Cloudflare, captcha, Akamai...) so the tool STOPS instead of reporting "not found".

A challenge page answers 200 or 403 with a tiny HTML that has none of the data. Reporting "the value is not in the
page, open a browser" would be wrong and would push the user to fight a protection. The honest answer is: the site
does not want automated access on this path; stop, look for an official API or ask for permission.
We never solve, bypass or hide from these (that is outside this tool by design).
"""

_MARKERS = [
    ("Cloudflare challenge", ["just a moment...", "cf-browser-verification", "challenge-platform",
                              "attention required! | cloudflare", "checking your browser before accessing"]),
    ("captcha", ["g-recaptcha", "h-captcha", "hcaptcha.com", "px-captcha", "captcha-delivery.com",
                 "are you a robot", "verify you are human", "please complete the security check",
                 "unusual traffic from your computer"]),
    ("DataDome / PerimeterX / Imperva", ["datadome", "_pxhd", "incapsula incident", "request unsuccessful. incapsula"]),
    ("Akamai access denied", ["reference #18.", "errors.edgesuite.net"]),
    ("a generic block page", ["access denied", "request blocked", "you have been blocked"]),
]
_SMALL_PAGE = 40_000          # a challenge page is small; a big page that merely mentions "captcha" is not one
_BLOCK_STATUS = {401, 403, 429, 503}
_WEAK = {"captcha", "a generic block page"}
_WEAK_SMALL_PAGE = 8_000     # with a 200 answer, a captcha widget on a big page is a login form, not a wall


def detect_block(status: int, headers, text: str) -> str | None:
    """The name of the protection if this response is a bot wall, else None."""
    headers = {str(k).lower(): str(v).lower() for k, v in (headers or {}).items()}
    if headers.get("cf-mitigated") == "challenge":
        return "Cloudflare challenge"
    lowered = text[:_SMALL_PAGE * 2].lower()
    if status not in _BLOCK_STATUS and len(text) > _SMALL_PAGE:
        return None
    for name, markers in _MARKERS:
        if any(marker in lowered for marker in markers):
            weak = name in _WEAK                           # words a normal page can also contain (a login form)
            if weak and status == 200 and len(text) > _WEAK_SMALL_PAGE:
                continue
            return name
    return None
