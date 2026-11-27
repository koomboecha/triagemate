"""TriageMate orchestration: build the OpenMinion Agent and run one triage turn.

Building blocks exercised, all through the OpenMinion 0.1 Python SDK:
- Agent + run-scoped decorated tools (``triagemate.github_tools``)
- isolated session per run (``session_id``)
- human approval callback on the one side-effecting tool (write_triage_brief)
- forced first tool (list_open_issues) so the run starts from real repo data
- diagnostics from the run stats (LLM calls, tool calls, tokens, duration)
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from openminion import Agent

from .brief import parse_verdicts, render_brief_skeleton, verify_brief
from .github_tools import (
    _list_open_issues_impl,
    fetch_issue_details,
    list_open_issues,
    write_triage_brief,
)
from .memory import merge_verdicts

DEFAULT_MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"
DEFAULT_REPO = "OpenMinion/openminion"


def resolve_config_path() -> str | None:
    """Find the OpenMinion agents.json written by `openminion setup`."""
    candidates = [
        os.environ.get("OPENMINION_CONFIG_PATH", ""),
        os.path.expanduser("~/.openminion/.openminion/agents.json"),
        os.path.expanduser("~/.openminion/agents.json"),
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return candidate
    return None


INSTRUCTIONS = """You are TriageMate, a GitHub issue triage agent built on the OpenMinion 0.1 Python SDK.
Your job: triage the newest open issues of one public GitHub repository and write a Markdown triage brief.

Follow these steps exactly, in order:
1. Call list_open_issues for the repo with the requested limit.
2. Call fetch_issue_details once with ALL issue numbers from step 1, comma-separated.
3. Classify every fetched issue from its title, labels, body and comments:
   - type: bug | feature | docs | question | chore
   - severity: critical | high | medium | low
   - area: the subsystem or topic (e.g. runtime, CLI, docs, provider, tools)
   - duplicate_of: the number of another fetched issue describing the same problem, or empty
   - rationale: one short sentence grounded in the issue text
4. Call write_triage_brief ONCE with the complete brief, using exactly this shape:
   # Triage Brief — <repo>
   Generated: <UTC timestamp> (model: <model id>)
   Scope: <N> newest open issues (GitHub API, unauthenticated)
   ## Verdicts
   | # | Title | Type | Severity | Area | Duplicate of | Rationale |
   |---|-------|------|----------|------|--------------|-----------|
   (one row per issue, in the same order as listed)
   ## Priority queue
   (numbered, highest severity first; one line per issue: "#<n> — <one-line reason>")
   ## Notes
   (2-4 bullets: anything surprising, duplicates found, or issues that need a maintainer decision)
   The brief MUST contain the '## Verdicts' table with exactly that header and
   a '## Priority queue' section. Do not use any other section names for them.
5. Reply with a one-paragraph summary: how many issues, the type/severity counts, and any duplicates found.

Rules:
- The user message lists the EXACT issues to triage, by number and title.
  Triage ONLY those numbers. Never add, renumber, or drop any of them, and
  never invent a title — copy each title from the list you were given.
  (Pull requests are NOT issues: if a number is not in your list, do not
  include it, even if it looks like it belongs to the sequence.)
- Never invent issue numbers, titles, or labels. Only use what the tools returned.
- If a tool call fails, say so in your reply and stop — do not guess.
- Do not call write_triage_brief more than once. Do not write anything else to disk.
"""


def run_triage(
    repo: str,
    limit: int = 8,
    model: str = DEFAULT_MODEL,
    out_path: str | None = None,
    auto_approve: bool = False,
    memory_file: Path | None = None,
    approve_fn=None,
) -> dict:
    """Run one triage turn. Returns a diagnostics dict (and the brief path)."""
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    owner, name = repo.split("/", 1)
    out_path = out_path or f"triage-brief-{owner}-{name}-{stamp}.md"
    # Session id includes HHMM so a retry after a timed-out turn starts a
    # fresh session instead of inheriting a half-recovered transcript.
    session_id = f"triage-{owner}-{name}-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M')}"

    def approval_callback(tool_name: str, args: dict, approval_id: str) -> bool:
        if approve_fn is not None:
            return approve_fn(tool_name, args, approval_id)
        if auto_approve:
            print(f"[approval] auto-approved {tool_name} ({approval_id})")
            return True
        answer = input(f"Approve {tool_name} with args {json.dumps(args)[:300]}? [y/N] ").strip().lower()
        return answer in ("y", "yes")

    started = time.monotonic()
    # Authoritative issue list, fetched deterministically before the model
    # runs: the prompt carries the exact numbers + titles, so the model
    # cannot "tidy up" the sequence by inventing or dropping issues.
    try:
        authoritative = _list_open_issues_impl(repo, limit)
        issue_lines = "\n".join(
            f"  - #{i['number']} — {i['title']}" for i in authoritative["issues"]
        )
        numbers_csv = ",".join(str(i["number"]) for i in authoritative["issues"])
    except Exception as exc:  # noqa: BLE001 - fall back to a tool-only prompt
        authoritative = {"issues": []}
        issue_lines = "(could not pre-list issues; use list_open_issues)"
        numbers_csv = ""
    with Agent(
        instructions=INSTRUCTIONS,
        tools=[list_open_issues, fetch_issue_details, write_triage_brief],
        forced_tools=["list_open_issues"],
        session_id=session_id,
        agent_id="triagemate",
        model=model,
        config_path=resolve_config_path(),
    ) as agent:
        prompt = (
            f"Triage EXACTLY these {limit} newest open issues of {repo} — no others:\n"
            f"{issue_lines}\n"
            f"Call fetch_issue_details once with exactly these numbers: {numbers_csv}. "
            f"Write the brief to {out_path}. Model: {model}."
        )
        result = agent.run(
            prompt,
            approval_callback=approval_callback,
            # The default turn timeout is 90s; the 550B model needs several
            # minutes for a full triage turn (a trivial hello already took ~75s).
            timeout_seconds=900,
        )
    elapsed_ms = int((time.monotonic() - started) * 1000)

    diagnostics: dict = {
        "repo": repo,
        "model": model,
        "session_id": session_id,
        "out_path": out_path,
        "reply": result.text,
        "stats": result.stats,
        "elapsed_ms": elapsed_ms,
        "generated_at": generated_at,
    }

    brief_path = Path.cwd() / out_path
    if brief_path.exists():
        brief_text = brief_path.read_text(encoding="utf-8")
        # Expected numbers come from the authoritative pre-list, not from the
        # brief itself — the brief must cover exactly the issues it was given.
        expected = [i["number"] for i in authoritative["issues"]]
        if not expected:
            try:
                expected = [i["number"] for i in _list_open_issues_impl(repo, limit)["issues"]]
            except Exception as exc:  # noqa: BLE001 - verification must not crash the run
                diagnostics["brief_errors"] = [f"could not re-list issues for verification: {exc}"]
        verdicts = parse_verdicts(brief_text)
        ok, errors = verify_brief(brief_text, expected)
        diagnostics["brief_bytes"] = len(brief_text)
        diagnostics["verdicts"] = verdicts
        diagnostics["expected_numbers"] = expected
        diagnostics["brief_verified"] = ok
        diagnostics["brief_errors"] = diagnostics.get("brief_errors", []) + errors
        if ok and memory_file is not None:
            merge_verdicts(memory_file, repo, verdicts)
            diagnostics["memory_updated"] = str(memory_file)
    else:
        diagnostics["brief_bytes"] = 0
        diagnostics["brief_verified"] = False
        diagnostics["brief_errors"] = [f"brief file not written: {out_path}"]
    diagnostics["brief_skeleton"] = render_brief_skeleton(
        repo, generated_at, model, f"{limit} newest open issues (GitHub API, unauthenticated)"
    )
    return diagnostics
