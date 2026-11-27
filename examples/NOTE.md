# About this sample brief

`sample-brief.md` is the verbatim output of TriageMate's first successful
end-to-end run (2026-11-27, repo `OpenMinion/openminion`, 8 newest open
issues, model `nvidia/nemotron-3-ultra-550b-a55b:free` via OpenRouter).
The run log is in `demo/run-diagnostics.json` (same run: 10 LLM calls,
3 tool calls counted, 159,613 ms, approval gate fired for
`write_triage_brief`).

## The honest part

This brief is **not** clean. TriageMate's deterministic verifier
(`triagemate/brief.py:verify_brief`) **rejected** it:

- The brief covers issues **#883, #884, #885, #886, #887, #888, #889, #891**.
- The repo's actual 8 newest open issues were
  **#881, #882, #883, #884, #887, #888, #889, #891**.
- The model **invented #885 and #886** (with invented titles) and **dropped
  #881 and #882**. We confirmed via the GitHub API that #885/#886 are real
  numbers — but they are **pull requests** (the fix PRs for #881/#882), not
  issues. The model "completed the sequence" 883–891 and confabulated titles
  for the two PR numbers.
- It also used its own section names instead of the specified
  `## Verdicts` table + `## Priority queue`.

The six overlapping verdicts (#883, #884, #887, #888, #889, #891) are
grounded in the real fetched issue data. The brief is kept here as-is —
including its flaw — because the flaw is the point: the verifier caught a
hallucination that a human skimming the brief would likely have missed.
The fix (deterministic pre-list injected into the prompt + a strict
"triaged ONLY these numbers" rule) is already in `triagemate/agent.py`;
a re-run with it is pending the OpenRouter free-tier daily reset
(49/50 requests used on 2026-11-27, three later runs died on
`EMPTY_PROVIDER_RESPONSE` from the overloaded free model).

See `BUILDING_BLOCKS_TESTED.md` and `WHAT_WE_LEARNED.md` for the full story.
