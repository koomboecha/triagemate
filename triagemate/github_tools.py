"""GitHub read helpers + OpenMinion tools for TriageMate.

The GitHub calls use the public REST API without authentication (read-only,
rate limit 60 requests/hour per IP — a triage run uses 2-4 requests).
Tools are decorated with :func:`openminion.tool` so the OpenMinion runtime
can call them with explicit approval-risk metadata.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import requests
from openminion import tool

GITHUB_API = "https://api.github.com"
USER_AGENT = "triagemate/0.1 (Cortensor Hackathon #5; +https://github.com/koomboecha/triagemate)"

ALLOWED_TYPES = ("bug", "feature", "docs", "question", "chore")
ALLOWED_SEVERITIES = ("critical", "high", "medium", "low")

# Where the triage memory file lives. Overridden by env in tests / CLI.
MEMORY_DIR = Path(os.environ.get("TRIAGEMATE_MEMORY_DIR", "memory"))
MEMORY_FILE = MEMORY_DIR / "triage-memory.json"


def _github_get(path: str, params: dict | None = None) -> dict | list:
    """One GitHub REST GET. Raises RuntimeError with a clear message on failure."""
    resp = requests.get(
        f"{GITHUB_API}{path}",
        params=params or {},
        headers={"Accept": "application/vnd.github+json", "User-Agent": USER_AGENT},
        timeout=30,
    )
    if resp.status_code == 403 and "rate limit" in resp.text.lower():
        raise RuntimeError("GitHub API rate limit reached (60 unauthenticated req/hour). Wait and retry.")
    if resp.status_code == 404:
        raise RuntimeError(f"GitHub resource not found: {path} (check owner/repo spelling).")
    if resp.status_code != 200:
        raise RuntimeError(f"GitHub API {path} returned HTTP {resp.status_code}: {resp.text[:200]}")
    return resp.json()


def _issue_summary(item: dict) -> dict:
    return {
        "number": item["number"],
        "title": item["title"],
        "labels": [label["name"] for label in item.get("labels", [])],
        "created_at": item["created_at"],
        "comments": item.get("comments", 0),
        "author": (item.get("user") or {}).get("login", "?"),
        "body_excerpt": (item.get("body") or "")[:300],
    }


@tool(min_scope="READ_ONLY", idempotent=True)
def list_open_issues(repo: str, limit: int = 8) -> str:
    """List the newest open issues of a public GitHub repo (pull requests excluded).

    Args:
        repo: "owner/name", e.g. "OpenMinion/openminion".
        limit: how many issues to return (1-20).
    Returns a JSON string: {"repo": ..., "count": ..., "issues": [...]}.
    """
    return json.dumps(_list_open_issues_impl(repo, limit))


def _list_open_issues_impl(repo: str, limit: int = 8) -> dict:
    limit = max(1, min(int(limit), 20))
    items = _github_get(f"/repos/{repo}/issues",
                        {"state": "open", "sort": "created", "direction": "desc", "per_page": limit + 10})
    issues = [item for item in items if "pull_request" not in item][:limit]
    return {"repo": repo, "count": len(issues), "issues": [_issue_summary(i) for i in issues]}


@tool(min_scope="READ_ONLY", idempotent=True)
def fetch_issue_details(repo: str, numbers: str) -> str:
    """Fetch full bodies + first comments for the given issue numbers.

    Args:
        repo: "owner/name".
        numbers: comma-separated issue numbers, e.g. "12,34,56".
    Returns a JSON string: {"repo": ..., "issues": [{number, title, labels, body, comments}]}.
    Bodies are truncated to 2000 chars, comments to 500 chars each (max 3).
    """
    return json.dumps(_fetch_issue_details_impl(repo, numbers))


def _fetch_issue_details_impl(repo: str, numbers: str) -> dict:
    parsed = []
    for raw in numbers.split(","):
        raw = raw.strip()
        if raw.isdigit():
            parsed.append(int(raw))
    out = []
    for number in parsed:
        item = _github_get(f"/repos/{repo}/issues/{number}")
        comments = _github_get(f"/repos/{repo}/issues/{number}/comments", {"per_page": 3})
        out.append({
            "number": item["number"],
            "title": item["title"],
            "labels": [label["name"] for label in item.get("labels", [])],
            "created_at": item["created_at"],
            "body": (item.get("body") or "")[:2000],
            "comments": [
                {"author": (c.get("user") or {}).get("login", "?"), "body": (c.get("body") or "")[:500]}
                for c in comments
            ],
        })
    return {"repo": repo, "issues": out}


@tool(min_scope="READ_ONLY", idempotent=True)
def load_triage_memory(repo: str) -> str:
    """Load past triage verdicts for this repo from the local memory file.

    Returns a JSON string: {"repo": ..., "past_verdicts": {issue_number: {...}}}.
    Empty when the repo was never triaged before.
    """
    if not MEMORY_FILE.exists():
        return json.dumps({"repo": repo, "past_verdicts": {}})
    try:
        data = json.loads(MEMORY_FILE.read_text())
    except (json.JSONDecodeError, OSError):
        return json.dumps({"repo": repo, "past_verdicts": {}})
    past = (data.get("repos", {}) or {}).get(repo, {})
    return json.dumps({"repo": repo, "past_verdicts": past})


@tool(min_scope="WRITE_SAFE", dangerous=True)
def write_triage_brief(path: str, content: str) -> str:
    """Write the Markdown triage brief to a file inside the working directory.

    This is the only tool with a side effect, so the OpenMinion runtime routes
    it through the human approval callback before it runs.
    """
    target = (Path.cwd() / path).resolve()
    if Path.cwd() not in target.parents and target != Path.cwd():
        return f"REFUSED: {path} is outside the working directory."
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return f"WROTE {target} ({len(content)} bytes)"
