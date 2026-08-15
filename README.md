# Founder Assistant (v0.1)

Thin local founder assistant for an HP lab workflow.

Design goals:
- Python CLI project.
- File-based memory first (no SQLite).
- Markdown for durable records, JSONL for append-only logs.
- Advisory only; no external write actions.
- Startup founder workflow focus (initiatives, commitments, decisions, execution rhythm).
- Simple architecture that is easy to inspect from terminal.

## What It Supports
- Entities: `initiatives`, `people`, `decisions`, `commitments`, `artifacts`, `daily_notes`, `weekly_reviews`
- Note capture normalization from messy founder notes into structured updates
- Daily brief generation
- Weekly review generation
- CLI commands:
  - `add-note`
  - `add-decision`
  - `show-priorities`
  - `show-commitments`
  - `ask`
  - `close-commitment`
  - `defer-commitment`
  - `redate-commitment`
  - `set-initiative-status`
  - `daily-brief`
  - `weekly-review`

## Install / Run
From project root:

```bash
python -m founder_assistant.cli --help
```

Optional editable install:

```bash
pip install -e .
founder-assistant --help
```

## Usage Examples
Capture messy founder notes:

```bash
python -m founder_assistant.cli \
  --memory-root ./memory \
  add-note \
  --date 2026-03-27 \
  --text "initiative: Growth Engine
Met with @sara
TODO call 5 design partners by Friday
Decision: we chose narrower onboarding
Updated PRD draft in Notion"
```

Record a concrete decision:

```bash
python -m founder_assistant.cli \
  --memory-root ./memory \
  add-decision \
  --title "Pilot pricing for design partners" \
  --context "Need faster signal on willingness to pay" \
  --decision "Run one paid pilot tier at $1,500/mo" \
  --rationale "Better qualification and clearer ROI conversations" \
  --initiative "Growth Engine"
```

Show priorities and commitments:

```bash
python -m founder_assistant.cli --memory-root ./memory show-priorities
python -m founder_assistant.cli --memory-root ./memory show-commitments
```

Advisory fast-lane ask:

```bash
python -m founder_assistant.cli --memory-root ./memory ask "What matters this week?"
python -m founder_assistant.cli --memory-root ./memory ask "What commitments are open?"
python -m founder_assistant.cli --memory-root ./memory ask "What decisions are still unresolved?"
python -m founder_assistant.cli --memory-root ./memory ask "Summarize initiative Growth Engine"
python -m founder_assistant.cli --memory-root ./memory ask "What am I likely forgetting?"
```

Commitment and initiative lifecycle:

```bash
python -m founder_assistant.cli --memory-root ./memory show-commitments
python -m founder_assistant.cli --memory-root ./memory close-commitment --id 20260327T120000-call-users.md --note "done"
python -m founder_assistant.cli --memory-root ./memory defer-commitment --id 20260327T120000-call-users.md --until 2026-04-02 --reason "waiting for input"
python -m founder_assistant.cli --memory-root ./memory redate-commitment --id 20260327T120000-call-users.md --due-date 2026-04-03
python -m founder_assistant.cli --memory-root ./memory set-initiative-status --initiative "Growth Engine" --status paused
```

Generate daily brief and weekly review:

```bash
python -m founder_assistant.cli --memory-root ./memory daily-brief --date 2026-03-27
python -m founder_assistant.cli --memory-root ./memory weekly-review --week-ending 2026-03-27
```

Print-only generation (no new files):

```bash
python -m founder_assistant.cli --memory-root ./memory daily-brief --no-write
python -m founder_assistant.cli --memory-root ./memory weekly-review --no-write
```

## Memory Layout
```text
memory/
  initiatives/
  people/
  decisions/
  commitments/
  artifacts/
  daily_notes/
  weekly_reviews/
  logs/events.jsonl
```

Schema details: [docs/memory_schema.md](docs/memory_schema.md)

## Architecture (Thin + Inspectable)
- `founder_assistant/storage.py`: filesystem schema, markdown persistence, append-only JSONL events.
- `founder_assistant/normalize.py`: messy founder note normalization heuristics.
- `founder_assistant/query.py`: founder-centric query views (active initiatives, open commitments, unresolved decisions, stale gaps).
- `founder_assistant/service.py`: workflow orchestration (`add_note`, `add_decision`, `ask`, lifecycle updates, brief/review generators).
- `founder_assistant/cli.py`: `argparse` command interface.

## Tests
Run:

```bash
python -m unittest discover -s tests -p "test_*.py"
```

## Notes
- No email/calendar integrations in v0.1.
- No web UI in v0.1.
- No autonomous agent loops in v0.1.

## Safe Local Agent Runner (Bounded)
This project now includes a bounded local task runner that uses Ollama for planning only.

Safety boundaries:
- Planner only: Ollama cannot execute tools directly.
- One queued task per run.
- All plans/actions are JSON schema-validated and policy-validated.
- No arbitrary shell execution (named allowlisted commands only).
- No unrestricted browser access (allowlisted browser job + public URL policy).
- Human approval required for external/network browser actions.
- No outbound communication features like email/calendar.
- Every run is logged.

Queue folders (created automatically under `runtime_memory/task_queue/`):
- `pending/`
- `running/`
- `done/`
- `failed/`

### Allowed tools
- `safe_command` with allowlisted names:
  - `founder_daily_brief`
  - `founder_weekly_review`
  - `founder_show_commitments`
  - `git_status_repo`
  - `list_runtime_memory`
- `browser` with allowlisted job:
  - `open_public_url` (captures page title, screenshot, text summary)

### Task file example
Drop a JSON task into `runtime_memory/task_queue/pending/`:

```json
{
  "task_id": "task-001",
  "created_at": "2026-03-27T14:00:00",
  "prompt": "Generate daily founder brief",
  "approved_external_actions": []
}
```

If a plan contains browser actions, explicitly approve action ids:

```json
{
  "task_id": "task-002",
  "created_at": "2026-03-27T14:05:00",
  "prompt": "Open https://example.com and capture screenshot",
  "approved_external_actions": ["a1"]
}
```

### Run one safe cycle
```bash
python -m founder_assistant.agent_runner.runner \
  --queue-root runtime_memory/task_queue \
  --memory-root runtime_memory \
  --repo-root .
```

Cron wrapper:
```bash
./scripts/run_agent_cycle.sh
```
