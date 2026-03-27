"""Heuristics for turning messy founder notes into structured updates."""

from __future__ import annotations

import re
from typing import Any

from .utils import today_iso

COMMITMENT_PREFIXES = (
    "todo",
    "to do",
    "next",
    "follow up",
    "i will",
    "we will",
    "ship",
    "send",
    "call",
)

ARTIFACT_HINTS = ("doc", "deck", "prd", "spec", "prototype", "repo", "memo", "notion")


def normalize_note(raw_text: str, captured_on: str | None = None) -> dict[str, Any]:
    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    summary = lines[0] if lines else ""

    initiatives = _dedupe(_extract_initiatives(raw_text, lines))
    people = _dedupe(_extract_people(raw_text))
    commitments = _extract_commitments(lines)
    decisions = _dedupe(_extract_decisions(lines))
    artifacts = _dedupe(_extract_artifacts(lines))
    priorities = _dedupe(_extract_priorities(lines))

    return {
        "captured_on": captured_on or today_iso(),
        "summary": summary,
        "initiatives": initiatives,
        "people": people,
        "commitments": commitments,
        "decision_candidates": decisions,
        "artifacts": artifacts,
        "priorities": priorities,
        "raw_text": raw_text.strip(),
    }


def _extract_initiatives(raw_text: str, lines: list[str]) -> list[str]:
    tags = [match.group(1).strip() for match in re.finditer(r"#initiative:([a-zA-Z0-9 _-]+)", raw_text)]
    for line in lines:
        low = line.lower()
        if low.startswith("initiative:"):
            tags.append(line.split(":", 1)[1].strip())
    return [t for t in tags if t]


def _extract_people(raw_text: str) -> list[str]:
    names = [f"@{m.group(1)}" for m in re.finditer(r"@([a-zA-Z][a-zA-Z0-9_-]*)", raw_text)]
    return names


def _extract_commitments(lines: list[str]) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    for line in lines:
        clean = _trim_bullet(line)
        low = clean.lower()
        if any(low.startswith(prefix) for prefix in COMMITMENT_PREFIXES):
            due_hint = _extract_due_hint(clean)
            items.append({"text": clean, "due_hint": due_hint})
    return items


def _extract_decisions(lines: list[str]) -> list[str]:
    out: list[str] = []
    for line in lines:
        clean = _trim_bullet(line)
        low = clean.lower()
        if "decision:" in low or "decide" in low or "we chose" in low or "we choose" in low:
            out.append(clean)
    return out


def _extract_artifacts(lines: list[str]) -> list[str]:
    out: list[str] = []
    for line in lines:
        clean = _trim_bullet(line)
        low = clean.lower()
        if any(hint in low for hint in ARTIFACT_HINTS):
            out.append(clean)
    return out


def _extract_priorities(lines: list[str]) -> list[str]:
    out: list[str] = []
    for line in lines:
        clean = _trim_bullet(line)
        low = clean.lower()
        if low.startswith(("priority:", "p0", "focus:")):
            out.append(clean)
    return out


def _extract_due_hint(line: str) -> str:
    match = re.search(
        r"\b(by|before)\s+([A-Za-z]{3,9}\s+\d{1,2}|tomorrow|monday|tuesday|wednesday|thursday|friday|next week)\b",
        line,
        re.IGNORECASE,
    )
    return match.group(0) if match else ""


def _trim_bullet(value: str) -> str:
    return re.sub(r"^[\-\*\d\.\)\s]+", "", value).strip()


def _dedupe(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        key = value.strip().lower()
        if not key or key in seen:
            continue
        seen.add(key)
        result.append(value.strip())
    return result
