"""Founder Assistant command line interface."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence

from .service import FounderAssistant


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="founder-assistant",
        description="Thin local founder assistant (file-based, advisory only).",
    )
    parser.add_argument(
        "--memory-root",
        default="memory",
        help="Local memory directory (default: ./memory)",
    )

    sub = parser.add_subparsers(dest="command", required=True)

    add_note = sub.add_parser("add-note", help="Capture a messy founder note and normalize it.")
    group = add_note.add_mutually_exclusive_group(required=True)
    group.add_argument("--text", help="Raw note text.")
    group.add_argument("--file", help="Path to a file containing raw note text.")
    add_note.add_argument("--date", help="Capture date (YYYY-MM-DD).")
    add_note.add_argument("--source", default="cli", help="Capture source tag.")

    add_decision = sub.add_parser("add-decision", help="Record a concrete decision.")
    add_decision.add_argument("--title", required=True)
    add_decision.add_argument("--context", required=True)
    add_decision.add_argument("--decision", required=True)
    add_decision.add_argument("--rationale", required=True)
    add_decision.add_argument("--initiative", help="Related initiative.")
    add_decision.add_argument("--date", help="Decision date (YYYY-MM-DD).")

    sub.add_parser("show-priorities", help="Show founder priorities from initiatives + commitments.")
    sub.add_parser("show-commitments", help="Show open commitments.")

    ask = sub.add_parser("ask", help="Ask advisory questions against founder memory.")
    ask.add_argument("question", nargs="+", help="Question text, e.g. ask \"What matters this week?\"")

    close = sub.add_parser("close-commitment", help="Close a commitment by id.")
    close.add_argument("--id", required=True, help="Commitment file id from show-commitments.")
    close.add_argument("--note", default="", help="Optional closure note.")
    close.add_argument("--date", help="Closure date (YYYY-MM-DD).")

    defer = sub.add_parser("defer-commitment", help="Defer a commitment to a later date.")
    defer.add_argument("--id", required=True, help="Commitment file id from show-commitments.")
    defer.add_argument("--until", required=True, help="New target date (YYYY-MM-DD).")
    defer.add_argument("--reason", default="", help="Optional defer reason.")
    defer.add_argument("--date", help="Defer action date (YYYY-MM-DD).")

    redate = sub.add_parser("redate-commitment", help="Set or update a commitment due date.")
    redate.add_argument("--id", required=True, help="Commitment file id from show-commitments.")
    redate.add_argument("--due-date", required=True, help="New due date (YYYY-MM-DD).")
    redate.add_argument("--date", help="Update action date (YYYY-MM-DD).")

    initiative = sub.add_parser("set-initiative-status", help="Set initiative lifecycle status.")
    initiative.add_argument("--initiative", required=True, help="Initiative name.")
    initiative.add_argument(
        "--status",
        required=True,
        choices=["planning", "active", "paused", "blocked", "completed", "dropped"],
        help="New initiative status.",
    )
    initiative.add_argument("--date", help="Status change date (YYYY-MM-DD).")

    daily = sub.add_parser("daily-brief", help="Generate daily founder brief.")
    daily.add_argument("--date", help="Date for brief (YYYY-MM-DD).")
    daily.add_argument("--no-write", action="store_true", help="Print only; do not persist markdown.")

    weekly = sub.add_parser("weekly-review", help="Generate weekly review markdown.")
    weekly.add_argument("--week-ending", help="Week end date (YYYY-MM-DD).")
    weekly.add_argument("--no-write", action="store_true", help="Print only; do not persist markdown.")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    app = FounderAssistant(memory_root=Path(args.memory_root))

    if args.command == "add-note":
        text = args.text
        if args.file:
            text = Path(args.file).read_text(encoding="utf-8")
        assert text is not None
        result = app.add_note(text=text, note_date=args.date, source=args.source)
        print(f"saved note: {result['note_path']}")
        print(
            "structured: commitments={created_commitments}, decisions={created_decisions}, "
            "artifacts={created_artifacts}, people={updated_people}, initiatives={updated_initiatives}".format(**result)
        )
        return 0

    if args.command == "add-decision":
        result = app.add_decision(
            title=args.title,
            context=args.context,
            decision=args.decision,
            rationale=args.rationale,
            initiative=args.initiative,
            decision_date=args.date,
        )
        print(f"saved decision: {result['decision_path']}")
        return 0

    if args.command == "show-priorities":
        lines = app.priorities()
        if not lines:
            print("no priorities yet")
            return 0
        for line in lines:
            print(line)
        return 0

    if args.command == "show-commitments":
        lines = app.commitments()
        if not lines:
            print("no open commitments")
            return 0
        for line in lines:
            print(line)
        return 0

    if args.command == "ask":
        question = " ".join(args.question).strip()
        print(app.ask(question))
        return 0

    if args.command == "close-commitment":
        try:
            result = app.close_commitment(commitment_id=args.id, note=args.note, closed_on=args.date)
        except ValueError as exc:
            print(str(exc))
            return 2
        print(f"closed commitment: {result['id']}")
        return 0

    if args.command == "defer-commitment":
        try:
            result = app.defer_commitment(
                commitment_id=args.id,
                until=args.until,
                reason=args.reason,
                deferred_on=args.date,
            )
        except ValueError as exc:
            print(str(exc))
            return 2
        print(f"deferred commitment: {result['id']} -> {result['deferred_until']}")
        return 0

    if args.command == "redate-commitment":
        try:
            result = app.redate_commitment(commitment_id=args.id, new_date=args.due_date, updated_on=args.date)
        except ValueError as exc:
            print(str(exc))
            return 2
        print(f"redated commitment: {result['id']} -> {result['due_date']}")
        return 0

    if args.command == "set-initiative-status":
        result = app.set_initiative_status(
            initiative=args.initiative,
            status=args.status,
            status_date=args.date,
        )
        print(f"initiative status set: {result['initiative']} -> {result['status']}")
        return 0

    if args.command == "daily-brief":
        result = app.daily_brief(for_date=args.date, persist=not args.no_write)
        if result["path"]:
            print(f"saved brief: {result['path']}")
            print("")
        print(result["markdown"])
        return 0

    if args.command == "weekly-review":
        result = app.weekly_review(week_ending=args.week_ending, persist=not args.no_write)
        if result["path"]:
            print(f"saved review: {result['path']}")
            print("")
        print(result["markdown"])
        return 0

    parser.error(f"Unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
