# TriageMate — GitHub Issue Triage Agent

> Built for **Cortensor Hackathon #5** on DoraHacks (hackathon 2418).
> A small, working agent built with the **OpenMinion 0.1 Python SDK**.

TriageMate triages the newest open issues of any public GitHub repository:
it lists them, reads their bodies and comments, classifies each one
(type / severity / area / duplicate), and writes a Markdown triage brief —
with a human approval step before anything is written to disk.

## Demo

```
$ python triagemate.py OpenMinion/openminion --limit 8 --auto-approve yes
```

**Demo video (1 min 40 s, rendered reconstruction of the real run):**
https://muse.ai/files/1449742271547040/1393690382646979/up1a929c6xcklz0sqjty4zf3/triagemate-demo.mp4
(Muse file link, expires 2026-11-29 — re-upload to YouTube for the final submission.)

## How it works

Four tools, one turn, one approval gate:

| Tool | Scope | What it does |
|---|---|---|
| `list_open_issues` | `READ_ONLY`, idempotent | Newest open issues (GitHub REST, unauthenticated, PRs filtered out) |
| `fetch_issue_details` | `READ_ONLY`, idempotent | Full bodies + first comments for all listed issues, in one call |
| `write_triage_brief` | `WRITE_SAFE`, `dangerous=True` | Writes the brief — routed through the human approval callback |
| `load_triage_memory` | `READ_ONLY`, idempotent | Past verdicts for this repo (local JSON memory) — implemented and tested; not wired into the default run (see `WHAT_WE_LEARNED.md` §7) |

The agent runs in an isolated OpenMinion session (`session_id=triage-<owner>-<repo>-<date-HHMM>`),
with `forced_tools=["list_open_issues"]` so every run starts from real repo data.
The CLI pre-lists the issues deterministically and puts the exact numbers +
titles in the prompt, so the model cannot "tidy up" the sequence by inventing
or dropping issues. After the run, a deterministic verifier re-parses the
written brief and checks it against the issues the repo actually has — a brief
that invents or drops an issue fails verification. Verified verdicts are merged
into `memory/triage-memory.json` for the next run.

## Setup

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
export OPENROUTER_API_KEY=sk-or-...
python triagemate.py OpenMinion/openminion --limit 8
```

To configure the model/provider the OpenMinion way:

```bash
.venv/bin/python -m openminion setup --provider openrouter \
  --model nvidia/nemotron-3-ultra-550b-a55b:free --agent triagemate --no-focus
```

Default model: `nvidia/nemotron-3-ultra-550b-a55b:free` on OpenRouter
(free tier). Override with `--model`.

## Usage

```
python triagemate.py [owner/repo] [--limit N] [--auto-approve yes|no]
                     [--out FILE] [--model MODEL] [--diagnostics FILE]
```

- `--auto-approve no` (default) asks before writing the brief:
  `Approve write_triage_brief ...? [y/N]`
- `--auto-approve yes` approves automatically (demo / unattended mode — the
  Go-Live Gate pattern from the OpenMinion quickstart).
- The brief is written next to the repo by default:
  `triage-brief-<owner>-<repo>-<YYYYMMDD>.md`

## Tests

```bash
.venv/bin/python -m pytest tests/ -q
```

8 unit tests cover the pure logic: brief parsing/verification, memory
round-trips, and the GitHub helpers (mocked `requests.get` — no network).

## What the demo run produced

See [`examples/sample-brief.md`](examples/sample-brief.md) — the real brief from
the first successful end-to-end run against `OpenMinion/openminion`
(8 newest open issues), and [`demo/run-diagnostics.json`](demo/run-diagnostics.json)
for the run stats (10 LLM calls, 159,613 ms, approval gate fired).
**Read [`examples/NOTE.md`](examples/NOTE.md) first:** the verifier caught the
model inventing 2 issues (PRs #885/#886) and dropping 2 real ones — the brief
is kept as-is, flaw included, because the catch is the point. A re-run with
the prompt fix is pending the OpenRouter free-tier daily reset.

## License

MIT
