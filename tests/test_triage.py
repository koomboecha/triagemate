"""Unit tests for TriageMate's pure logic (no model, no network).

Run:  python -m pytest tests/ -q
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from triagemate.brief import parse_verdicts, verify_brief  # noqa: E402
from triagemate.memory import load_memory, merge_verdicts  # noqa: E402

GOOD_BRIEF = """# Triage Brief — OpenMinion/openminion
Generated: 2026-11-27 14:00 UTC (model: nvidia/nemotron-3-ultra-550b-a55b:free)
Scope: 3 newest open issues (GitHub API, unauthenticated)

## Verdicts
| # | Title | Type | Severity | Area | Duplicate of | Rationale |
|---|-------|------|----------|------|--------------|-----------|
| #12 | Crash on startup | bug | high | runtime |  | Traceback in the log shows a null config. |
| #34 | Add dark mode | feature | low | cli |  | Nice-to-have UI request. |
| #56 | Typo in README | docs | low | docs |  | One-word fix. |

## Priority queue
1. #12 — crash blocks startup.
2. #34 — feature request, low urgency.
3. #56 — trivial docs fix.

## Notes
- No duplicates found.
"""


def test_parse_verdicts():
    verdicts = parse_verdicts(GOOD_BRIEF)
    assert [(v["number"], v["type"], v["severity"]) for v in verdicts] == [
        (12, "bug", "high"),
        (34, "feature", "low"),
        (56, "docs", "low"),
    ]


def test_verify_brief_ok():
    ok, errors = verify_brief(GOOD_BRIEF, [12, 34, 56])
    assert ok, errors


def test_verify_brief_missing_issue():
    ok, errors = verify_brief(GOOD_BRIEF, [12, 34, 56, 99])
    assert not ok
    assert any("99" in e or "coverage" in e for e in errors)


def test_verify_brief_invented_issue():
    ok, errors = verify_brief(GOOD_BRIEF, [12, 34])
    assert not ok


def test_verify_brief_bad_severity():
    bad = GOOD_BRIEF.replace("| bug | high |", "| bug | urgent |")
    ok, errors = verify_brief(bad, [12, 34, 56])
    assert not ok
    assert any("urgent" in e for e in errors)


def test_verify_brief_bad_type():
    bad = GOOD_BRIEF.replace("| Add dark mode | feature |", "| Add dark mode | wish |")
    ok, errors = verify_brief(bad, [12, 34, 56])
    assert not ok
    assert any("wish" in e for e in errors)


def test_memory_round_trip(tmp_path):
    memory_file = tmp_path / "memory" / "triage-memory.json"
    merge_verdicts(memory_file, "OpenMinion/openminion",
                   [{"number": 12, "type": "bug", "severity": "high"}])
    data = load_memory(memory_file)
    assert data["repos"]["OpenMinion/openminion"]["12"]["type"] == "bug"
    assert data["repos"]["OpenMinion/openminion"]["12"]["severity"] == "high"
    # A second merge keeps the first verdict and adds the new one.
    merge_verdicts(memory_file, "OpenMinion/openminion",
                   [{"number": 34, "type": "feature", "severity": "low"}])
    data = load_memory(memory_file)
    assert set(data["repos"]["OpenMinion/openminion"]) == {"12", "34"}


def test_github_helpers_with_mock(monkeypatch):
    """GitHub helpers use requests.get — mock it, no network."""
    from triagemate import github_tools

    class FakeResp:
        status_code = 200
        text = "{}"

        def __init__(self, payload):
            self._payload = payload

        def json(self):
            return self._payload

    def fake_get(url, params=None, headers=None, timeout=None):
        if url.endswith("/issues") and params and params.get("state") == "open":
            return FakeResp([
                {"number": 7, "title": "Bug A", "labels": [{"name": "bug"}],
                 "created_at": "2026-11-27T00:00:00Z", "comments": 2,
                 "user": {"login": "alice"}, "body": "it crashes"},
                {"number": 8, "title": "A PR, not an issue", "labels": [],
                 "created_at": "2026-11-27T01:00:00Z", "comments": 0,
                 "user": {"login": "bob"}, "body": "", "pull_request": {}},
            ])
        raise AssertionError(f"unexpected GET {url}")

    monkeypatch.setattr(github_tools.requests, "get", fake_get)
    result = github_tools._list_open_issues_impl("owner/repo", 5)
    assert result["count"] == 1  # the PR is filtered out
    assert result["issues"][0]["number"] == 7
    assert result["issues"][0]["author"] == "alice"
