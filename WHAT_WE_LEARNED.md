# What We Learned

Notes from building TriageMate on the OpenMinion 0.1 Python SDK
(Cortensor Hackathon #5, 27 Nov 2026).

## 1. The SDK is real and usable — but the model choice is the product

The declarative API works exactly as the quickstart shows: `Agent(...)`,
`@tool(...)`, `agent.run(...)`. The hard part is not the SDK, it is picking a
model that actually emits tool calls through it. A reasoning model
(`nemotron-3-nano-omni-30b-a3b-reasoning:free`) answered chat fine but never
called a tool, even when forced. The 550B ultra model called tools correctly.
Lesson: verify tool calling per model with a one-tool smoke test before
building anything on top of it — do not assume "supports function calling"
means "calls functions through this runtime".

## 2. Free-tier rate limits are the real budget, not tokens

OpenRouter's free tier (20 req/min, 50/day without a card) is the binding
constraint. The OpenMinion runtime is chatty — a trivial "hello" took 6 LLM
calls with the ultra model. So design for few tool round-trips: TriageMate
fetches all issue details in a single `fetch_issue_details` call instead of
one call per issue. Batching tools is not an optimization here, it is what
keeps a real run inside the daily budget.

## 3. The approval gate is the feature, not the friction

The one genuinely useful SDK behavior in this project is the approval
callback on the write tool. Triage is a read-mostly workflow; the only moment
anything irreversible happens is the file write, and that is exactly where
the runtime stops and asks. The `--auto-approve` escape hatch (same pattern
as the quickstart's Go-Live Gate) keeps demos and cron runs possible without
removing the gate from the default path.

## 4. Verify outside the model

A model-written brief can look perfect and still invent an issue number or
drop one. A 40-line deterministic verifier that re-parses the Markdown and
compares it against the repo's actual issue list catches that class of error
completely, with zero extra LLM calls. For agent output that must be exact,
a cheap verifier beats a bigger model.

## 5. The triage target taught us something too

We triaged the SDK's own repo. Two of its open issues describe real rough
edges we hit ourselves: `Agent(output_type=BaseModel)` raising a validation
error (#883), and a `@tool` returning a dataclass/Pydantic model failing a
turn (#887). That is why TriageMate keeps tool return values to plain JSON
strings and enforces structure with its own verifier instead of `output_type`.

## 6. Environment quirks are part of the build

- The sandbox egress proxy breaks httpx when `no_proxy` contains bracketed
  IPv6 literals; the fix is process-scoped env, not a system change.
- `openminion setup` writes config to `~/.openminion/.openminion/agents.json`
  (double directory) — resolve the path explicitly instead of assuming it.
- `openminion` 0.1.24 is newer than the 0.1.x in the docs; the quickstart
  API (`Agent`, `tool`, `min_scope`, `forced_tools`, `session_id`) is stable
  across it.

## 7. A second provider path (Cortensor Portal) is the fallback

- Add a second provider path (Cortensor Portal, `gpt-oss-20b`) as a fallback
  when OpenRouter free tier is exhausted — the SDK already has the provider
  config for it. On 2026-11-27 the OpenRouter free tier ran out (49/50) and
  three runs died on empty provider responses; a Portal fallback would have
  kept the demo moving.

## 8. The free-tier budget needs a pre-flight check

- Before a full run, query `GET /api/v1/auth/key` (free, no model request)
  and check `free_model_daily_requests.remaining`. A full triage run costs
  7–10 requests; do not start one with fewer than 10 remaining. On
  2026-11-27 we burned the last requests on three failed runs before
  checking — the final run started with 9 remaining and died with 1 left.
