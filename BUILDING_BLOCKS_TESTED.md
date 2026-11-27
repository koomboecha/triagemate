# Building Blocks Tested

Which OpenMinion 0.1 building blocks TriageMate exercises, and what actually
happened when we ran them. All tests below are from the real demo run on
2026-11-27 against `OpenMinion/openminion` (8 newest open issues), model
`nvidia/nemotron-3-ultra-550b-a55b:free` via OpenRouter (free tier).

## 1. Python SDK — Agent + @tool (declarative, typed)

- `from openminion import Agent, tool` — works as documented in the
  quickstart (`openminion==0.1.24`, Python 3.12).
- Tools are plain decorated functions with docstrings; the SDK builds the
  JSON schema from the signature. All four tools were discovered and called
  by the model with no extra registration code.
- `Agent(instructions=..., tools=[...], forced_tools=["list_open_issues"],
  session_id=..., agent_id="triagemate", model=..., config_path=...)`.

## 2. Provider via OpenRouter (not Cortensor Portal)

- Configured with `openminion setup --provider openrouter --model <id>
  --agent triagemate --no-focus`. No provider request is made during setup.
- The config lands in `~/.openminion/.openminion/agents.json` with
  `base_url: https://openrouter.ai/api/v1` and the model id.
- `OPENROUTER_API_KEY` is read from the environment at run time.

## 3. Tool metadata: min_scope / idempotent / dangerous

- Read tools: `min_scope="READ_ONLY", idempotent=True` — run without prompts.
- Write tool: `min_scope="WRITE_SAFE", dangerous=True` — the runtime routes
  it through `approval_callback(tool_name, args, approval_id)`.
- The approval gate fired exactly once, for `write_triage_brief`, and the run
  only wrote the file after approval (auto-approved in the demo via
  `--auto-approve yes`, the same pattern as the quickstart's `--auto-approve`).

## 4. Forced tools

- `forced_tools=["list_open_issues"]` guaranteed the run started from real
  repo data instead of the model answering from memory. Confirmed in the run:
  the first tool call was `list_open_issues`.

## 5. Sessions

- `session_id="triage-OpenMinion-openminion-20261127"` — one isolated session
  per run, so a re-run starts clean and does not inherit earlier turns.

## 6. Memory (local JSON)

- `load_triage_memory` reads `memory/triage-memory.json` (empty on the first
  run — the tool returned `{}` and the agent noted it).
- After a verified run, the CLI merges the new verdicts into the memory file,
  so the next run sees them. Pure JSON on disk, no service.
- The tool is implemented and unit-tested, but it is currently NOT in the
  default Agent tool list: it cost an extra LLM round-trip per run and the
  free-tier budget (50 requests/day) is the binding constraint. The CLI still
  merges verified verdicts into memory after every run.

## 7. Deterministic verification (outside the model)

- `triagemate/brief.py:verify_brief` re-parses the written brief and checks:
  coverage of exactly the fetched issue numbers, type/severity in the allowed
  sets, no duplicate rows, `Priority queue` section present.
- Demo run: the brief **failed** verification — coverage mismatch
  (brief #883–#891 vs actual #881, #882, #883, #884, #887, #888, #889, #891)
  plus a missing `Priority queue` section. The verifier did exactly what it
  was built for: it caught the model's hallucination instead of letting a
  clean-looking brief through. See `examples/NOTE.md`.

## 8. Diagnostics

- Run stats printed and saved to `demo/run-diagnostics.json`:
  LLM calls, tool calls, input/output tokens, elapsed ms, model, session id.

## What did NOT work (honest notes)

- **The model invented issues — and the verifier caught it.** The first
  successful run (2026-11-27, 10 LLM calls, 159,613 ms) wrote a good-looking
  brief that covered #883–#891 as a tidy consecutive range — but the repo's
  actual newest 8 open issues were #881, #882, #883, #884, #887, #888, #889,
  #891. The model invented #885/#886 (with invented titles) and dropped
  #881/#882. We verified via the GitHub API that #885/#886 are real numbers
  but **pull requests** (the fix PRs for #881/#882), not issues. The fix —
  deterministic pre-list injected into the prompt + "triaged ONLY these
  numbers" rule — is in `triagemate/agent.py`; a re-run with it is pending
  the free-tier daily reset (see below).
- **Three later runs died on `EMPTY_PROVIDER_RESPONSE`.** After the first
  successful run, three consecutive full runs (with the prompt fix) failed
  the same way: the provider returned no usable response (no content, no
  tool call) after the configured retries, burning 7–8 requests each. We
  first suspected the `auto_fact_extraction: false` config change (the
  HackeNoon author recommends it), but re-enabling it did NOT fix the
  failure — that hypothesis is dead. Remaining suspects: the longer prompt
  (authoritative issue list injected) or free-tier overload of the 550B
  model later in the day. OpenRouter free-tier usage ended the day at
  **49/50 requests**, so no further runs were possible on 2026-11-27.
  Next step: after the daily reset, smoke-test the model with one raw call,
  then re-run with the prompt fix.
- **Reasoning model + tool calls:** `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free`
  completed a chat turn but never emitted a tool call (`tool_calls: 0` even
  with `forced_tools`). The 550B ultra model called tools correctly, so
  TriageMate defaults to it.
- **Gemma 4 31B on OpenRouter free tier:** `RATE_LIMITED` at the time of the
  test — the free tier is shared and per-model limits bite. Retried later or
  switched model; not a code problem.
- **Turn timeout:** the default 90 s turn timeout is too short for the 550B
  model (a trivial "hello" took ~75 s). `agent.run(..., timeout_seconds=900)`
  fixes it; the first run timed out at 90 s before this was set.
- **httpx + proxy env:** the sandbox's `no_proxy` contains bracketed IPv6
  literals (`[::1]`, `[fd8b:...]`), which make httpx (used by the SDK's
  transport) fail with `InvalidURL: Invalid port: ':1]'`. Workaround, scoped
  to the TriageMate process only: `no_proxy=localhost` / `NO_PROXY=localhost`
  in `triagemate.py`. No system change.
- **`Agent(output_type=BaseModel)`:** deliberately not used — during research
  we found the SDK's own issue tracker lists `Agent(output_type=BaseModel)`
  raising `AgentOutputValidationError` on policy conflict (issue #883 in the
  very repo we triaged). Structured output is enforced instead by the
  deterministic brief verifier (item 7).
