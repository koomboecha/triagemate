"""Durable triage memory: past verdicts per repo, stored as plain JSON.

The agent loads this at the start of a run (tool ``load_triage_memory``) so a
re-run can note when an issue was already triaged, and the CLI merges the new
verdicts back in after a verified run. Plain JSON on disk — no service, no
embeddings — because the memory only needs exact recall of past decisions.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path


def load_memory(memory_file: Path) -> dict:
    if not memory_file.exists():
        return {"repos": {}}
    try:
        return json.loads(memory_file.read_text())
    except (json.JSONDecodeError, OSError):
        return {"repos": {}}


def merge_verdicts(memory_file: Path, repo: str, verdicts: list[dict]) -> dict:
    """Merge new verdicts into the memory file. Returns the full memory dict."""
    data = load_memory(memory_file)
    repos = data.setdefault("repos", {})
    repo_memory = repos.setdefault(repo, {})
    stamped = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    for verdict in verdicts:
        repo_memory[str(verdict["number"])] = {
            "type": verdict["type"],
            "severity": verdict["severity"],
            "triaged_on": stamped,
        }
    memory_file.parent.mkdir(parents=True, exist_ok=True)
    memory_file.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")
    return data
