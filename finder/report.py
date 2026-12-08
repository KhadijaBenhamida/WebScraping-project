"""Turn a Verdict into text for a human (Markdown) or a program (JSON)."""
import json
from dataclasses import asdict

from .triage import Verdict

TITLES = {
    "L1": "Layer 1: raw HTML",
    "L2": "Layer 2: embedded data",
    "L3": "Layer 3: hidden API",
    "L3_post": "Layer 3: hidden API (POST, not replayed)",
    "blocked": "Blocked by a bot-protection page: stop",
    "L4": "Layer 4: a browser is needed",
    "L3_L4": "Layers 3-4: hidden API or browser (not checked)",
    "api_forbidden": "Hidden API found, but its robots.txt forbids it",
    "api_direct": "The URL is itself a JSON API",
    "not_found": "Not found",
    "refused": "Refused",
    "error": "Error",
}


def to_json(verdict: Verdict) -> str:
    return json.dumps(asdict(verdict), indent=2, ensure_ascii=False)


def to_markdown(verdict: Verdict) -> str:
    lines = [
        f"# Triage: {TITLES.get(verdict.layer, verdict.layer)}",
        "",
        f"- **URL:** {verdict.url}",
        f"- **Needle:** `{verdict.needle}`",
        f"- **Verdict:** {verdict.recommendation}",
        f"- **Requests used:** {verdict.requests_used}",
    ]
    if verdict.endpoint and verdict.layer in ("L3", "L3_post"):
        lines.append(f"- **Hidden API:** `{verdict.method} {verdict.endpoint}`")
        lines.append("- **Headers needed:** " + (", ".join(f"`{h}`" for h in verdict.headers) or "none"))
    if verdict.speedup:
        lines.append(f"- **Speed:** browser {verdict.browser_seconds:.2f} s, direct call {verdict.replay_seconds:.2f} s "
                     f"(about {verdict.speedup:.0f}x faster)")
    if verdict.evidence:
        lines += ["", "## Evidence", *[f"- {item}" for item in verdict.evidence]]
    if verdict.python_code:
        lines += ["", "## Ready-to-run Python (requests" + (" + BeautifulSoup" if "BeautifulSoup" in verdict.python_code
                                                            else "") + ")", "", "```python", verdict.python_code.rstrip(), "```"]
    if verdict.curl:
        lines += ["", "## The same call with curl (bash)", "", "```bash", verdict.curl, "```"]
    hints = []
    if verdict.params:
        hints.append("Paging parameters in the API address: " + ", ".join(f"`{p}`" for p in verdict.params)
                     + " (change them to get the next results, keeping the pause between requests).")
    hints += verdict.alternatives
    if hints:
        lines += ["", "## Hints (found for free)", *[f"- {item}" for item in hints]]
    if verdict.warnings:
        lines += ["", "## Warnings", *[f"- {item}" for item in verdict.warnings]]
    return "\n".join(lines) + "\n"
