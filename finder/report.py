"""Turn a Verdict into text for a human (Markdown) or a program (JSON)."""
import json
from dataclasses import asdict

from .triage import Verdict

TITLES = {
    "L1": "Layer 1: raw HTML",
    "L2": "Layer 2: embedded data",
    "L3_L4": "Layers 3-4: hidden API or browser (to check)",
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
    if verdict.evidence:
        lines += ["", "## Evidence", *[f"- {item}" for item in verdict.evidence]]
    if verdict.warnings:
        lines += ["", "## Warnings", *[f"- {item}" for item in verdict.warnings]]
    return "\n".join(lines) + "\n"
