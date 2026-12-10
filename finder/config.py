"""Settings shared by the whole tool. Change them here, or at run time with configure() / the command-line options."""
import os

VERSION = "0.4.1"
PROJECT_URL = "https://github.com/KhadijaBenhamida/WebScraping-project"

TIMEOUT = 20            # seconds, on every request
DELAY_SECONDS = 2       # pause between two requests to the same site (never below MIN_DELAY)
MIN_DELAY = 1.0         # politeness floor: configure() refuses anything faster
MAX_REQUESTS = 30       # hard safety limit for one run
RETRY_PAUSE = 3         # seconds before the single retry after a timeout / 502 / 503 / 504

# An honest name with a way to reach us. Never a copied browser User-Agent (the browser must use this one too).
# Set your own contact (a URL or an address) with --contact or the APIFINDER_CONTACT variable.
CONTACT = os.environ.get("APIFINDER_CONTACT") or f"+{PROJECT_URL}"
USER_AGENT = f"Mozilla/5.0 (compatible; ApiFinder/{VERSION}; {CONTACT})"


def configure(contact: str | None = None, delay: float | None = None, timeout: float | None = None,
              max_requests: int | None = None) -> None:
    """Change the settings of this run. Raises ValueError if a value would make the tool impolite or useless."""
    global CONTACT, USER_AGENT, DELAY_SECONDS, TIMEOUT, MAX_REQUESTS
    if contact:
        CONTACT = contact.strip()
        USER_AGENT = f"Mozilla/5.0 (compatible; ApiFinder/{VERSION}; {CONTACT})"
    if delay is not None:
        if delay < MIN_DELAY:
            raise ValueError(f"the delay between requests cannot be below {MIN_DELAY} second(s)")
        DELAY_SECONDS = delay
    if timeout is not None:
        if timeout <= 0:
            raise ValueError("the timeout must be positive")
        TIMEOUT = timeout
    if max_requests is not None:
        if max_requests < 3:
            raise ValueError("at least 3 requests are needed (robots.txt, the page, one more)")
        MAX_REQUESTS = max_requests


# Sites that a human reviewed: robots.txt AND terms of use, with the date.
# Any other host still goes through the robots.txt gate, but the tool warns that the terms were not reviewed.
# Add a line only after reading the terms yourself.
ALLOWLIST: dict[str, str] = {
    "127.0.0.1": "local test shop (Day 4 lab), nobody is harmed",
    "localhost": "local test shop (Day 4 lab), nobody is harmed",
}
