# Founder Assistant Repo Rules

This repo builds a thin local founder assistant for startup operations.

## Product scope
- advisory only
- no autonomous outreach
- no email sending
- no calendar writing
- no CRM mutation
- memory first

## Architecture priorities
1. durable founder memory
2. fast CLI workflows
3. inspectable file-based state
4. simple normalization of messy notes
5. useful daily and weekly outputs

## Storage rules
- markdown for human-readable records
- JSONL for append-only logs
- no database unless explicitly requested later

## Engineering rules
- write tests for core behaviors
- prefer small pure functions
- avoid framework sprawl
- keep file/folder names obvious
- do not overbuild

## Founder focus
The system must help answer:
- What matters now?
- What have I committed to?
- What should I do next?