"""Settings shared by the whole tool. Change them here, nowhere else."""

# An honest name. Never a copied browser User-Agent (the browser must use this one too).
USER_AGENT = "Mozilla/5.0 (compatible; ApiFinder/0.1; educational use)"

TIMEOUT = 20            # seconds, on every request
DELAY_SECONDS = 2       # pause between two requests to the same site
MAX_REQUESTS = 30       # hard safety limit for one run

# Sites that a human reviewed: robots.txt AND terms of use, with the date.
# Any other host still goes through the robots.txt gate, but the tool warns that the terms were not reviewed.
# Add a line only after reading the terms yourself.
ALLOWLIST: dict[str, str] = {
    "127.0.0.1": "local test shop (Day 4 lab), nobody is harmed",
    "localhost": "local test shop (Day 4 lab), nobody is harmed",
}
