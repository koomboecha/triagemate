#!/usr/bin/env python3
"""TriageMate CLI — triage the newest open issues of a public GitHub repo.

Usage:
    python triagemate.py [owner/repo] [--limit N] [--auto-approve yes|no]
                         [--out FILE] [--model MODEL]

Model credentials: TriageMate talks to OpenRouter (OpenAI-compatible). Set
OPENROUTER_API_KEY in the environment, or run on a machine with the local
credential helper — the CLI refreshes the key from it when present. The key
is never printed or written to disk by this script.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

# The no_proxy env in this VM carries bracketed IPv6 literals that break
# httpx's proxy parsing ("Invalid port: ':1]'"). Neutralise them for this
# process only; the egress proxy itself is still used.
os.environ["no_proxy"] = "localhost"
os.environ["NO_PROXY"] = "localhost"

sys.path.insert(0, str(Path(__file__).resolve().parent))

from triagemate.agent import DEFAULT_MODEL, DEFAULT_REPO, run_triage  # noqa: E402
from triagemate.github_tools import MEMORY_FILE  # noqa: E402


def _refresh_openrouter_key() -> None:
    """Set OPENROUTER_API_KEY from the local credential helper if unset.

    The helper returns an ``hsurr:`` surrogate; the egress layer swaps it for
    the real key on requests to openrouter.ai. The value is only ever placed
    in this process's environment, never printed or stored.
    """
    if os.environ.get("OPENROUTER_API_KEY"):
        return
    helper = Path("/opt/muse/skills/custom-connector-setup/bin/dynamic_credentials.py")
    if not helper.exists():
        return
    sys.path.insert(0, str(helper.parent))
    try:
        from dynamic_credentials import dynamic_credential_entry

        entry = dynamic_credential_entry("custom.openrouter")
        os.environ["OPENROUTER_API_KEY"] = entry["surrogate"]
    except Exception as exc:  # noqa: BLE001 - fall through to the env-var check
        print(f"[triage] credential helper unavailable ({exc}); using env var as-is.", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="TriageMate — GitHub issue triage agent (OpenMinion 0.1)")
    parser.add_argument("repo", nargs="?", default=DEFAULT_REPO, help="owner/name (default: OpenMinion/openminion)")
    parser.add_argument("--limit", type=int, default=8, help="newest open issues to triage (default: 8)")
    parser.add_argument("--auto-approve", choices=["yes", "no"], default="no",
                        help="auto-approve writing the brief file (default: ask)")
    parser.add_argument("--out", default=None, help="brief output path (default: triage-brief-<repo>-<date>.md)")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="OpenRouter model id")
    parser.add_argument("--diagnostics", default=None, help="write run diagnostics JSON to this path")
    args = parser.parse_args(argv)

    _refresh_openrouter_key()
    if not os.environ.get("OPENROUTER_API_KEY"):
        print("ERROR: set OPENROUTER_API_KEY (OpenRouter key) before running.", file=sys.stderr)
        return 2

    print(f"[triage] repo={args.repo} limit={args.limit} model={args.model}")
    diagnostics = run_triage(
        repo=args.repo,
        limit=args.limit,
        model=args.model,
        out_path=args.out,
        auto_approve=(args.auto_approve == "yes"),
        memory_file=MEMORY_FILE,
    )

    print("\n[triage] agent reply:")
    print(diagnostics["reply"])
    stats = diagnostics.get("stats", {})
    print(
        "\n[triage] diagnostics: "
        f"llm_calls={stats.get('llm_calls')} tool_calls={stats.get('tool_calls')} "
        f"input_tokens={stats.get('input_tokens')} output_tokens={stats.get('output_tokens')} "
        f"elapsed_ms={diagnostics['elapsed_ms']}"
    )
    print(f"[triage] brief: {diagnostics['out_path']} "
          f"({diagnostics.get('brief_bytes', 0)} bytes, verified={diagnostics.get('brief_verified')})")
    if diagnostics.get("brief_errors"):
        print(f"[triage] brief errors: {diagnostics['brief_errors']}")
    if args.diagnostics:
        Path(args.diagnostics).write_text(json.dumps(diagnostics, indent=2, default=str), encoding="utf-8")
        print(f"[triage] diagnostics saved to {args.diagnostics}")
    return 0 if diagnostics.get("brief_verified") else 1


if __name__ == "__main__":
    raise SystemExit(main())
