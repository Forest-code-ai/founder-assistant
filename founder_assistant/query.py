"""Query helpers for founder-centric views."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from .storage import FileMemoryStore
from .utils import parse_iso_date, today_iso


class MemoryQuery:
    """Derived views over the markdown + jsonl memory."""

    def __init__(self, store: FileMemoryStore) -> None:
        self.store = store

    def active_initiatives(self) -> list[dict[str, Any]]:
        records = self.store.list_records("initiatives")
        out: list[dict[str, Any]] = []
        for rec in records:
            status = rec["metadata"].get("status", "active").lower()
            if status in {"active", "planning"}:
                out.append(rec)
        return out

    def open_commitments(self) -> list[dict[str, Any]]:
        records = self.store.list_records("commitments")
        out: list[dict[str, Any]] = []
        for rec in records:
            status = rec["metadata"].get("status", "open").lower()
            if status == "open":
                out.append(rec)
        return out

    def recent_decisions(self, days: int = 14) -> list[dict[str, Any]]:
        cutoff = date.today() - timedelta(days=days)
        records = self.store.list_records("decisions")
        out: list[dict[str, Any]] = []
        for rec in records:
            created = parse_iso_date(rec["metadata"].get("date")) or parse_iso_date(rec["metadata"].get("created_at"))
            if created and created >= cutoff:
                out.append(rec)
        return out

    def recent_people(self, days: int = 7) -> list[dict[str, Any]]:
        cutoff = date.today() - timedelta(days=days)
        records = self.store.list_records("people")
        out: list[dict[str, Any]] = []
        for rec in records:
            seen = parse_iso_date(rec["metadata"].get("last_seen_at"))
            if seen and seen >= cutoff:
                out.append(rec)
        return out

    def recent_artifacts(self, days: int = 7) -> list[dict[str, Any]]:
        cutoff = date.today() - timedelta(days=days)
        records = self.store.list_records("artifacts")
        out: list[dict[str, Any]] = []
        for rec in records:
            created = parse_iso_date(rec["metadata"].get("date")) or parse_iso_date(rec["metadata"].get("created_at"))
            if created and created >= cutoff:
                out.append(rec)
        return out

    def notes_between(self, start: date, end: date) -> list[dict[str, Any]]:
        records = self.store.list_records("daily_notes")
        out: list[dict[str, Any]] = []
        for rec in records:
            stamp = rec["metadata"].get("date") or rec["metadata"].get("created_at") or today_iso()
            parsed = parse_iso_date(stamp)
            if parsed and start <= parsed <= end:
                out.append(rec)
        return out

    def unresolved_decisions(self) -> list[dict[str, Any]]:
        records = self.store.list_records("decisions")
        out: list[dict[str, Any]] = []
        for rec in records:
            status = rec["metadata"].get("status", "").strip().lower()
            if status != "decided":
                out.append(rec)
        return out

    def commitments_missing_due_date(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for rec in self.open_commitments():
            if rec["metadata"].get("due_date"):
                continue
            if rec["metadata"].get("due_hint"):
                continue
            out.append(rec)
        return out

    def stale_active_initiatives(self, days: int = 7) -> list[dict[str, Any]]:
        cutoff = date.today() - timedelta(days=days)
        out: list[dict[str, Any]] = []
        for rec in self.active_initiatives():
            seen = parse_iso_date(rec["metadata"].get("last_seen_at"))
            if not seen or seen < cutoff:
                out.append(rec)
        return out

    def find_initiative(self, name: str) -> dict[str, Any] | None:
        needle = name.strip().lower()
        if not needle:
            return None
        matches: list[dict[str, Any]] = []
        for rec in self.store.list_records("initiatives"):
            title = rec["metadata"].get("title", "").strip().lower()
            if title == needle:
                return rec
            if needle in title:
                matches.append(rec)
        if matches:
            return matches[-1]
        return None

    def related_to_initiative(self, name: str) -> dict[str, list[dict[str, Any]]]:
        needle = name.strip().lower()
        decisions: list[dict[str, Any]] = []
        commitments: list[dict[str, Any]] = []
        artifacts: list[dict[str, Any]] = []
        notes: list[dict[str, Any]] = []

        for rec in self.store.list_records("decisions"):
            linked = rec["metadata"].get("initiative", "").strip().lower()
            if linked and needle in linked:
                decisions.append(rec)
                continue
            title = rec["metadata"].get("title", "").lower()
            body = rec["body"].lower()
            if needle in title or needle in body:
                decisions.append(rec)

        for rec in self.store.list_records("commitments"):
            title = rec["metadata"].get("title", "").lower()
            body = rec["body"].lower()
            if needle in title or needle in body:
                commitments.append(rec)

        for rec in self.store.list_records("artifacts"):
            title = rec["metadata"].get("title", "").lower()
            body = rec["body"].lower()
            if needle in title or needle in body:
                artifacts.append(rec)

        for rec in self.store.list_records("daily_notes"):
            title = rec["metadata"].get("title", "").lower()
            body = rec["body"].lower()
            if needle in title or needle in body:
                notes.append(rec)

        return {
            "decisions": decisions,
            "commitments": commitments,
            "artifacts": artifacts,
            "notes": notes,
        }
