"""Core founder assistant workflows (advisory only, local writes only)."""

from __future__ import annotations

import re
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from .normalize import normalize_note
from .query import MemoryQuery
from .storage import FileMemoryStore
from .utils import now_iso, parse_iso_date, slugify, today_iso


class FounderAssistant:
    def __init__(self, memory_root: str | Path = "memory") -> None:
        self.store = FileMemoryStore(memory_root)
        self.store.ensure_schema()
        self.query = MemoryQuery(self.store)

    def add_note(self, text: str, note_date: str | None = None, source: str = "cli") -> dict[str, Any]:
        normalized = normalize_note(text, captured_on=note_date or today_iso())
        title = normalized["summary"][:80] or "Untitled Founder Note"

        note_body = self._render_normalized_note(normalized)
        note_path = self.store.write_markdown(
            "daily_notes",
            title=title,
            metadata={"date": normalized["captured_on"], "source": source, "kind": "founder_note"},
            body=note_body,
        )

        created_commitments = 0
        created_decisions = 0
        created_artifacts = 0
        updated_people = 0
        updated_initiatives = 0

        for initiative in normalized["initiatives"]:
            self.store.write_or_update_markdown(
                "initiatives",
                slug=slugify(initiative),
                title=initiative,
                metadata={"status": "active", "last_seen_at": note_date or today_iso()},
                body=f"Mentioned in note: {title}",
            )
            updated_initiatives += 1

        for person in normalized["people"]:
            self.store.write_or_update_markdown(
                "people",
                slug=slugify(person),
                title=person,
                metadata={"last_seen_at": note_date or today_iso()},
                body=f"Mentioned in note: {title}",
            )
            updated_people += 1

        for commitment in normalized["commitments"]:
            self.store.write_markdown(
                "commitments",
                title=commitment["text"][:80],
                metadata={
                    "status": "open",
                    "due_hint": commitment.get("due_hint", ""),
                    "date": normalized["captured_on"],
                    "source_note": str(note_path.name),
                },
                body=commitment["text"],
            )
            created_commitments += 1

        for decision in normalized["decision_candidates"]:
            self.store.write_markdown(
                "decisions",
                title=decision[:80],
                metadata={"status": "proposed", "date": normalized["captured_on"], "source_note": str(note_path.name)},
                body=decision,
            )
            created_decisions += 1

        for artifact in normalized["artifacts"]:
            self.store.write_markdown(
                "artifacts",
                title=artifact[:80],
                metadata={"date": normalized["captured_on"], "source_note": str(note_path.name)},
                body=artifact,
            )
            created_artifacts += 1

        self.store.append_event(
            "note_added",
            {
                "note_path": str(note_path),
                "captured_on": normalized["captured_on"],
                "created_commitments": created_commitments,
                "created_decisions": created_decisions,
                "created_artifacts": created_artifacts,
                "updated_people": updated_people,
                "updated_initiatives": updated_initiatives,
            },
        )
        return {
            "note_path": str(note_path),
            "captured_on": normalized["captured_on"],
            "created_commitments": created_commitments,
            "created_decisions": created_decisions,
            "created_artifacts": created_artifacts,
            "updated_people": updated_people,
            "updated_initiatives": updated_initiatives,
        }

    def add_decision(
        self,
        title: str,
        context: str,
        decision: str,
        rationale: str,
        initiative: str | None = None,
        decision_date: str | None = None,
    ) -> dict[str, Any]:
        stamp = decision_date or today_iso()
        body = "\n".join(
            [
                "## Context",
                context.strip(),
                "",
                "## Decision",
                decision.strip(),
                "",
                "## Rationale",
                rationale.strip(),
            ]
        )

        record = self.store.write_markdown(
            "decisions",
            title=title,
            metadata={"status": "decided", "initiative": initiative or "", "date": stamp},
            body=body,
        )

        if initiative:
            self.store.write_or_update_markdown(
                "initiatives",
                slug=slugify(initiative),
                title=initiative,
                metadata={"status": "active", "last_seen_at": stamp},
                body=f"Decision linked: {title}",
            )

        self.store.append_event("decision_added", {"path": str(record), "date": stamp, "initiative": initiative or ""})
        return {"decision_path": str(record), "date": stamp}

    def priorities(self) -> list[str]:
        lines: list[str] = []
        for rec in self.query.active_initiatives():
            lines.append(f"initiative | {rec['metadata'].get('title', 'Untitled')} | {rec['metadata'].get('status', 'active')}")
        for rec in self._sorted_open_commitments():
            title = rec["metadata"].get("title", "Untitled")
            due_text = rec["metadata"].get("due_date") or rec["metadata"].get("due_hint") or "no due hint"
            lines.append(f"commitment | {title} | {due_text} | id={rec['path'].name}")
        return lines

    def commitments(self) -> list[str]:
        out: list[str] = []
        for rec in self._sorted_open_commitments():
            title = rec["metadata"].get("title", "Untitled")
            due_text = rec["metadata"].get("due_date") or rec["metadata"].get("due_hint") or "n/a"
            out.append(f"id={rec['path'].name} | {title} | status=open | due={due_text}")
        return out

    def close_commitment(self, commitment_id: str, note: str = "", closed_on: str | None = None) -> dict[str, Any]:
        rec = self._get_commitment_by_id(commitment_id)
        stamp = closed_on or today_iso()
        append_body = f"Lifecycle update ({stamp}): closed."
        if note.strip():
            append_body += f" Note: {note.strip()}"
        path = self.store.update_markdown(
            rec["path"],
            metadata_updates={"status": "closed", "closed_at": stamp},
            append_body=append_body,
        )
        self.store.append_event("commitment_closed", {"id": commitment_id, "path": str(path), "closed_at": stamp})
        return {"id": commitment_id, "path": str(path), "closed_at": stamp}

    def defer_commitment(
        self,
        commitment_id: str,
        until: str,
        reason: str = "",
        deferred_on: str | None = None,
    ) -> dict[str, Any]:
        rec = self._get_commitment_by_id(commitment_id)
        stamp = deferred_on or today_iso()
        append_body = f"Lifecycle update ({stamp}): deferred until {until}."
        if reason.strip():
            append_body += f" Reason: {reason.strip()}"
        path = self.store.update_markdown(
            rec["path"],
            metadata_updates={"status": "open", "deferred_until": until, "due_date": until, "last_deferred_at": stamp},
            append_body=append_body,
        )
        self.store.append_event(
            "commitment_deferred",
            {"id": commitment_id, "path": str(path), "deferred_until": until, "deferred_on": stamp},
        )
        return {"id": commitment_id, "path": str(path), "deferred_until": until}

    def redate_commitment(self, commitment_id: str, new_date: str, updated_on: str | None = None) -> dict[str, Any]:
        rec = self._get_commitment_by_id(commitment_id)
        stamp = updated_on or today_iso()
        path = self.store.update_markdown(
            rec["path"],
            metadata_updates={"status": "open", "due_date": new_date, "redated_at": stamp},
            append_body=f"Lifecycle update ({stamp}): due date set to {new_date}.",
        )
        self.store.append_event(
            "commitment_redated",
            {"id": commitment_id, "path": str(path), "due_date": new_date, "updated_on": stamp},
        )
        return {"id": commitment_id, "path": str(path), "due_date": new_date}

    def set_initiative_status(self, initiative: str, status: str, status_date: str | None = None) -> dict[str, Any]:
        stamp = status_date or today_iso()
        normalized_status = status.strip().lower()
        path = self.store.write_or_update_markdown(
            "initiatives",
            slug=slugify(initiative),
            title=initiative,
            metadata={"status": normalized_status, "last_seen_at": stamp},
            body=f"Lifecycle update ({stamp}): status -> {normalized_status}",
        )
        self.store.append_event(
            "initiative_status_set",
            {"initiative": initiative, "status": normalized_status, "path": str(path), "status_date": stamp},
        )
        return {"initiative": initiative, "status": normalized_status, "path": str(path)}

    def ask(self, question: str) -> str:
        q = question.strip()
        ql = q.lower()

        if "what matters this week" in ql:
            return self._answer_matters_this_week()
        if "what commitments are open" in ql:
            return self._answer_open_commitments()
        if "what decisions are still unresolved" in ql:
            return self._answer_unresolved_decisions()
        if ql.startswith("summarize initiative"):
            target = re.sub(r"^summarize initiative\s*[:\-]?\s*", "", q, flags=re.IGNORECASE).strip().strip("\"'")
            return self._answer_summarize_initiative(target)
        if "what am i likely forgetting" in ql:
            return self._answer_likely_forgetting()

        return "\n".join(
            [
                "Advisory Fast Lane",
                "recognized asks:",
                "- What matters this week?",
                "- What commitments are open?",
                "- What decisions are still unresolved?",
                "- Summarize initiative X",
                "- What am I likely forgetting?",
            ]
        )

    def daily_brief(self, for_date: str | None = None, persist: bool = True) -> dict[str, Any]:
        stamp = for_date or today_iso()
        active = self.query.active_initiatives()[:5]
        commitments = self.query.open_commitments()[:8]
        decisions = self.query.recent_decisions(days=7)[:5]
        people = self.query.recent_people(days=7)[:8]
        artifacts = self.query.recent_artifacts(days=7)[:8]

        lines = [
            f"# Daily Brief ({stamp})",
            "",
            "## Top Initiatives",
            *self._to_bullets(active, "title"),
            "",
            "## Open Commitments",
            *self._to_commitment_bullets(commitments),
            "",
            "## Recent Decisions",
            *self._to_bullets(decisions, "title"),
            "",
            "## People In Motion",
            *self._to_bullets(people, "title"),
            "",
            "## Artifact Momentum",
            *self._to_bullets(artifacts, "title"),
            "",
            "## Advisory Focus",
            "- Tighten today's top 1-2 initiatives before adding net-new work.",
            "- Resolve or re-scope stale commitments without clear due hints.",
        ]
        markdown = "\n".join(lines)

        path = None
        if persist:
            path = self.store.write_markdown(
                "daily_notes",
                title=f"Daily Brief {stamp}",
                metadata={"date": stamp, "kind": "daily_brief", "generated_at": now_iso()},
                body=markdown,
            )
            self.store.append_event("daily_brief_generated", {"date": stamp, "path": str(path)})

        return {"markdown": markdown, "path": str(path) if path else ""}

    def weekly_review(self, week_ending: str | None = None, persist: bool = True) -> dict[str, Any]:
        end = date.fromisoformat(week_ending) if week_ending else date.today()
        start = end - timedelta(days=6)

        notes = self.query.notes_between(start, end)
        decisions = self.query.recent_decisions(days=7)
        commitments = self.query.open_commitments()
        initiatives = self.query.active_initiatives()
        artifacts = self.query.recent_artifacts(days=7)

        lines = [
            f"# Weekly Review ({start.isoformat()} to {end.isoformat()})",
            "",
            "## What Moved",
            f"- Notes captured: {len(notes)}",
            f"- Decisions logged: {len(decisions)}",
            f"- Artifacts referenced: {len(artifacts)}",
            "",
            "## Active Initiatives",
            *self._to_bullets(initiatives, "title"),
            "",
            "## Open Commitments",
            *self._to_commitment_bullets(commitments),
            "",
            "## Decision Log (Last 7 Days)",
            *self._to_bullets(decisions, "title"),
            "",
            "## Next Week Advisory",
            "- Keep initiative scope tight; avoid parallelizing too many fronts.",
            "- Explicitly close, defer, or re-date commitments still open after this review.",
        ]
        markdown = "\n".join(lines)

        path = None
        if persist:
            path = self.store.write_markdown(
                "weekly_reviews",
                title=f"Weekly Review ending {end.isoformat()}",
                metadata={
                    "date_start": start.isoformat(),
                    "date_end": end.isoformat(),
                    "kind": "weekly_review",
                    "generated_at": now_iso(),
                },
                body=markdown,
            )
            self.store.append_event(
                "weekly_review_generated",
                {"date_start": start.isoformat(), "date_end": end.isoformat(), "path": str(path)},
            )

        return {"markdown": markdown, "path": str(path) if path else ""}

    def _answer_matters_this_week(self) -> str:
        initiatives = sorted(self.query.active_initiatives(), key=lambda r: r["metadata"].get("title", "").lower())[:5]
        commitments = self._sorted_open_commitments()[:8]
        unresolved = sorted(self.query.unresolved_decisions(), key=self._record_date_key, reverse=True)[:5]
        people = sorted(self.query.recent_people(days=7), key=lambda r: r["metadata"].get("title", "").lower())[:5]
        artifacts = sorted(self.query.recent_artifacts(days=7), key=self._record_date_key, reverse=True)[:5]
        latest_weekly = self._latest_record("weekly_reviews")
        latest_note = self._latest_record("daily_notes")

        lines = [
            "What matters this week",
            "Initiatives:",
            *self._to_bullets(initiatives, "title"),
            "Open commitments:",
            *self._to_commitment_bullets(commitments),
            "Unresolved decisions:",
            *self._to_bullets(unresolved, "title"),
            "People in motion:",
            *self._to_bullets(people, "title"),
            "Recent artifacts:",
            *self._to_bullets(artifacts, "title"),
            "Recent memory anchors:",
            f"- latest weekly review: {self._record_title_with_date(latest_weekly)}",
            f"- latest daily note: {self._record_title_with_date(latest_note)}",
        ]
        return "\n".join(lines)

    def _answer_open_commitments(self) -> str:
        commitments = self._sorted_open_commitments()
        lines = ["Open commitments:"]
        if not commitments:
            lines.append("- none")
            return "\n".join(lines)

        for rec in commitments:
            due = rec["metadata"].get("due_date") or rec["metadata"].get("due_hint") or "n/a"
            lines.append(f"- {rec['metadata'].get('title', 'Untitled')} | due={due} | id={rec['path'].name}")
        return "\n".join(lines)

    def _answer_unresolved_decisions(self) -> str:
        decisions = sorted(self.query.unresolved_decisions(), key=self._record_date_key, reverse=True)
        lines = ["Unresolved decisions:"]
        if not decisions:
            lines.append("- none")
            return "\n".join(lines)

        for rec in decisions:
            status = rec["metadata"].get("status", "unknown")
            linked = rec["metadata"].get("initiative", "")
            init_text = f" | initiative={linked}" if linked else ""
            lines.append(f"- {rec['metadata'].get('title', 'Untitled')} | status={status}{init_text}")
        return "\n".join(lines)

    def _answer_summarize_initiative(self, initiative_name: str) -> str:
        if not initiative_name:
            return "Summarize initiative X requires a name, for example: ask \"Summarize initiative Growth Engine\""

        initiative = self.query.find_initiative(initiative_name)
        if not initiative:
            names = sorted([r["metadata"].get("title", "Untitled") for r in self.store.list_records("initiatives")])
            if not names:
                return f'No initiative found for "{initiative_name}". No initiatives are currently in memory.'
            return (
                f'No initiative found for "{initiative_name}". '
                f"Known initiatives: {', '.join(names[:8])}"
            )

        name = initiative["metadata"].get("title", initiative_name)
        related = self.query.related_to_initiative(name)
        open_related = [r for r in related["commitments"] if r["metadata"].get("status", "open").lower() == "open"]

        lines = [
            f"Initiative summary: {name}",
            f"- status: {initiative['metadata'].get('status', 'active')}",
            f"- last_seen_at: {initiative['metadata'].get('last_seen_at', 'n/a')}",
            f"- related open commitments: {len(open_related)}",
            f"- related decisions: {len(related['decisions'])}",
            f"- related artifacts: {len(related['artifacts'])}",
            f"- related notes: {len(related['notes'])}",
            "Open commitments:",
            *self._to_commitment_bullets(open_related[:5]),
            "Related decisions:",
            *self._to_bullets(related["decisions"][:5], "title"),
        ]
        return "\n".join(lines)

    def _answer_likely_forgetting(self) -> str:
        missing_due = self.query.commitments_missing_due_date()
        unresolved = sorted(self.query.unresolved_decisions(), key=self._record_date_key)
        stale_unresolved = [r for r in unresolved if self._older_than_days(r, 7)]
        stale_initiatives = sorted(self.query.stale_active_initiatives(days=7), key=lambda r: r["metadata"].get("title", "").lower())
        latest_weekly = self._latest_record("weekly_reviews")
        stale_weekly = latest_weekly is None or self._record_older_than_days(latest_weekly, 7)

        lines = ["What you are likely forgetting:"]
        if not missing_due and not stale_unresolved and not stale_initiatives and not stale_weekly:
            lines.append("- no obvious gaps from current memory.")
            return "\n".join(lines)

        if missing_due:
            lines.append("- commitments missing due date/hint:")
            for rec in missing_due[:5]:
                lines.append(f"  - {rec['metadata'].get('title', 'Untitled')} | id={rec['path'].name}")

        if stale_unresolved:
            lines.append("- unresolved decisions older than 7 days:")
            for rec in stale_unresolved[:5]:
                lines.append(f"  - {rec['metadata'].get('title', 'Untitled')} | status={rec['metadata'].get('status', 'unknown')}")

        if stale_initiatives:
            lines.append("- active initiatives with no recent touchpoint:")
            for rec in stale_initiatives[:5]:
                lines.append(
                    f"  - {rec['metadata'].get('title', 'Untitled')} | last_seen_at={rec['metadata'].get('last_seen_at', 'n/a')}"
                )

        if stale_weekly:
            lines.append("- weekly review appears missing or stale (older than 7 days).")

        return "\n".join(lines)

    def _get_commitment_by_id(self, commitment_id: str) -> dict[str, Any]:
        record = self.store.find_record_by_filename("commitments", commitment_id)
        if record:
            return record

        matches = self.store.find_records_containing("commitments", commitment_id)
        if len(matches) == 1:
            return matches[0]

        open_ids = [rec["path"].name for rec in self._sorted_open_commitments()[:8]]
        if len(matches) > 1:
            raise ValueError(f"Ambiguous commitment id '{commitment_id}'. Use exact id. Matches: {', '.join(open_ids)}")
        raise ValueError(f"Commitment '{commitment_id}' not found. Open ids: {', '.join(open_ids) or 'none'}")

    def _sorted_open_commitments(self) -> list[dict[str, Any]]:
        records = self.query.open_commitments()
        return sorted(
            records,
            key=lambda rec: (
                rec["metadata"].get("due_date", "9999-99-99"),
                rec["metadata"].get("title", "").lower(),
            ),
        )

    @staticmethod
    def _record_date_key(record: dict[str, Any]) -> str:
        return record["metadata"].get("date") or record["metadata"].get("created_at") or ""

    @staticmethod
    def _older_than_days(record: dict[str, Any], days: int) -> bool:
        stamp = record["metadata"].get("date") or record["metadata"].get("created_at")
        parsed = parse_iso_date(stamp)
        if not parsed:
            return True
        return parsed <= (date.today() - timedelta(days=days))

    def _record_older_than_days(self, record: dict[str, Any], days: int) -> bool:
        return self._older_than_days(record, days)

    def _latest_record(self, entity: str) -> dict[str, Any] | None:
        records = self.store.list_records(entity)
        if not records:
            return None
        return sorted(records, key=self._record_date_key, reverse=True)[0]

    @staticmethod
    def _record_title_with_date(record: dict[str, Any] | None) -> str:
        if not record:
            return "none"
        title = record["metadata"].get("title", "Untitled")
        stamp = record["metadata"].get("date") or record["metadata"].get("date_end") or "n/a"
        return f"{title} ({stamp})"

    @staticmethod
    def _to_bullets(records: list[dict[str, Any]], field: str) -> list[str]:
        if not records:
            return ["- none"]
        out: list[str] = []
        for rec in records:
            title = rec["metadata"].get(field, "Untitled")
            out.append(f"- {title}")
        return out

    @staticmethod
    def _to_commitment_bullets(records: list[dict[str, Any]]) -> list[str]:
        if not records:
            return ["- none"]
        out: list[str] = []
        for rec in records:
            title = rec["metadata"].get("title", "Untitled")
            due_text = rec["metadata"].get("due_date") or rec["metadata"].get("due_hint") or "no due hint"
            out.append(f"- {title} ({due_text})")
        return out

    @staticmethod
    def _render_normalized_note(normalized: dict[str, Any]) -> str:
        lines = [
            f"# Founder Note ({normalized['captured_on']})",
            "",
            "## Raw",
            normalized["raw_text"] or "(empty)",
            "",
            "## Structured Update",
            f"- Summary: {normalized['summary'] or 'n/a'}",
            f"- Initiatives: {', '.join(normalized['initiatives']) or 'none'}",
            f"- People: {', '.join(normalized['people']) or 'none'}",
            f"- Priorities: {', '.join(normalized['priorities']) or 'none'}",
            "",
            "### Commitments",
        ]
        if normalized["commitments"]:
            for item in normalized["commitments"]:
                lines.append(f"- {item['text']} ({item.get('due_hint', '') or 'no due hint'})")
        else:
            lines.append("- none")

        lines.extend(["", "### Decision Candidates"])
        if normalized["decision_candidates"]:
            for item in normalized["decision_candidates"]:
                lines.append(f"- {item}")
        else:
            lines.append("- none")

        lines.extend(["", "### Artifacts"])
        if normalized["artifacts"]:
            for item in normalized["artifacts"]:
                lines.append(f"- {item}")
        else:
            lines.append("- none")

        return "\n".join(lines)
