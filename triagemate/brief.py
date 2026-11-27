"""Pure logic for the triage brief: rendering and verification.

No model calls, no network — fully unit-testable. The verifier re-parses the
Markdown brief the agent wrote and checks it against the issues that were
actually fetched, so a brief that invents issues or drops one fails loudly.
"""

from __future__ import annotations

import re

from .github_tools import ALLOWED_SEVERITIES, ALLOWED_TYPES

VERDICT_ROW = re.compile(
    r"^\|\s*(?P<number>#?\d+)\s*\|.*?\|\s*(?P<type>[A-Za-z]+)\s*\|"
    r"\s*(?P<severity>[A-Za-z]+)\s*\|",
    re.MULTILINE,
)


def render_brief_skeleton(repo: str, generated_at: str, model: str, scope_note: str) -> str:
    """The exact brief shape the agent is instructed to fill in."""
    return f"""# Triage Brief — {repo}
Generated: {generated_at} (model: {model})
Scope: {scope_note}

## Verdicts
| # | Title | Type | Severity | Area | Duplicate of | Rationale |
|---|-------|------|----------|------|--------------|-----------|

## Priority queue

## Notes
"""


def parse_verdicts(brief_markdown: str) -> list[dict]:
    """Extract the verdict rows from a brief's Verdicts table."""
    verdicts = []
    for match in VERDICT_ROW.finditer(brief_markdown):
        number = int(match.group("number").lstrip("#"))
        verdicts.append({
            "number": number,
            "type": match.group("type").strip().lower(),
            "severity": match.group("severity").strip().lower(),
        })
    return verdicts


def verify_brief(brief_markdown: str, expected_numbers: list[int]) -> tuple[bool, list[str]]:
    """Check the written brief covers exactly the fetched issues, with valid labels.

    Returns (ok, errors). A brief that invents an issue number, drops one, or
    uses a type/severity outside the allowed sets fails verification.
    """
    errors: list[str] = []
    verdicts = parse_verdicts(brief_markdown)
    seen = [v["number"] for v in verdicts]
    if sorted(seen) != sorted(expected_numbers):
        errors.append(
            f"verdict coverage mismatch: brief has {sorted(seen)}, "
            f"fetched issues were {sorted(expected_numbers)}"
        )
    if len(seen) != len(set(seen)):
        errors.append("duplicate verdict rows for the same issue number")
    for verdict in verdicts:
        if verdict["type"] not in ALLOWED_TYPES:
            errors.append(f"#{verdict['number']}: invalid type '{verdict['type']}'")
        if verdict["severity"] not in ALLOWED_SEVERITIES:
            errors.append(f"#{verdict['number']}: invalid severity '{verdict['severity']}'")
    if "## Priority queue" not in brief_markdown:
        errors.append("missing 'Priority queue' section")
    return (not errors, errors)
