# Founder Assistant Memory Schema (v0.1)

## Goals
- Human-readable durable records in Markdown.
- Append-only operational history in JSONL.
- Local-only writes.
- Advisory-only behavior.

## Directory Layout
```text
memory/
  initiatives/
  people/
  decisions/
  commitments/
  artifacts/
  daily_notes/
  weekly_reviews/
  logs/
    events.jsonl
```

## Markdown Record Contract
Each record is one `.md` file with frontmatter-like metadata:

```markdown
---
created_at: 2026-03-27T11:45:00
date: 2026-03-27
status: open
title: Call 5 design partners
---

Record body in Markdown.
```

### Entity Expectations
- `initiatives`: strategic workstreams (`status`, `last_seen_at`).
- `people`: founder-relevant contacts (`last_seen_at`).
- `decisions`: `status` (`proposed` or `decided`), plus context/rationale in body.
- `commitments`: founder promises/tasks (`status=open`, optional `due_hint`).
- `artifacts`: docs/specs/decks/prototypes produced or referenced.
- `daily_notes`: raw + normalized founder captures, and generated daily briefs.
- `weekly_reviews`: generated weekly synthesis.

## JSONL Event Log
`memory/logs/events.jsonl` is append-only:

```json
{"ts":"2026-03-27T11:46:00","event_type":"note_added","payload":{"note_path":"..."}}
```

Used for auditability and deterministic local inspection from terminal tools (`cat`, `tail`, `rg`).
