import tempfile
import unittest
from pathlib import Path

from founder_assistant.service import FounderAssistant


class ServiceTests(unittest.TestCase):
    def test_add_note_creates_structured_records(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            app = FounderAssistant(memory_root=Path(td) / "memory")
            result = app.add_note(
                text=(
                    "initiative: Founder-led Sales\n"
                    "Met with @sara\n"
                    "TODO send pilot proposal by Friday\n"
                    "Decision: we chose a narrower onboarding scope\n"
                    "Wrote PRD draft"
                ),
                note_date="2026-03-27",
            )

            self.assertIn("note_path", result)
            self.assertGreaterEqual(result["created_commitments"], 1)
            self.assertGreaterEqual(result["created_decisions"], 1)
            self.assertGreaterEqual(result["created_artifacts"], 1)
            self.assertGreaterEqual(result["updated_people"], 1)
            self.assertGreaterEqual(result["updated_initiatives"], 1)

    def test_generators_produce_markdown_and_files(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            app = FounderAssistant(memory_root=Path(td) / "memory")
            app.add_note(
                text="initiative: Growth\nTODO call 3 users by Friday\nMet with @maya",
                note_date="2026-03-27",
            )
            app.add_decision(
                title="Pricing test",
                context="Need fast signal.",
                decision="Run one paid pilot.",
                rationale="Better quality feedback.",
                initiative="Growth",
                decision_date="2026-03-27",
            )

            daily = app.daily_brief(for_date="2026-03-27", persist=True)
            weekly = app.weekly_review(week_ending="2026-03-27", persist=True)

            self.assertIn("# Daily Brief", daily["markdown"])
            self.assertIn("# Weekly Review", weekly["markdown"])
            self.assertTrue(Path(daily["path"]).exists())
            self.assertTrue(Path(weekly["path"]).exists())

    def test_ask_fast_lane_answers_required_questions(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            app = FounderAssistant(memory_root=Path(td) / "memory")
            app.add_note(
                text=(
                    "initiative: Growth Engine\n"
                    "Met with @alice\n"
                    "TODO follow up with design partner\n"
                    "Decision: choose onboarding v2 framing\n"
                    "Updated pitch deck"
                ),
                note_date="2026-03-27",
            )
            app.add_decision(
                title="Pilot packaging",
                context="Need clear packaging.",
                decision="Ship one default package.",
                rationale="Faster sales calls.",
                initiative="Growth Engine",
                decision_date="2026-03-27",
            )
            app.weekly_review(week_ending="2026-03-27", persist=True)

            self.assertIn("What matters this week", app.ask("What matters this week?"))
            self.assertIn("Open commitments:", app.ask("What commitments are open?"))
            self.assertIn("Unresolved decisions:", app.ask("What decisions are still unresolved?"))
            self.assertIn("Initiative summary: Growth Engine", app.ask("Summarize initiative Growth Engine"))
            self.assertIn("What you are likely forgetting:", app.ask("What am I likely forgetting?"))

    def test_commitment_lifecycle_commands_update_status_and_due_dates(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            app = FounderAssistant(memory_root=Path(td) / "memory")
            app.add_note(
                text="initiative: Labs\nTODO send update to pilot users",
                note_date="2026-03-27",
            )
            open_commitments = app.query.open_commitments()
            self.assertEqual(len(open_commitments), 1)
            commitment_id = open_commitments[0]["path"].name

            app.defer_commitment(commitment_id=commitment_id, until="2026-04-05", reason="Awaiting feedback")
            refreshed = app.store.find_record_by_filename("commitments", commitment_id)
            assert refreshed is not None
            self.assertEqual(refreshed["metadata"].get("due_date"), "2026-04-05")

            app.redate_commitment(commitment_id=commitment_id, new_date="2026-04-07")
            refreshed = app.store.find_record_by_filename("commitments", commitment_id)
            assert refreshed is not None
            self.assertEqual(refreshed["metadata"].get("due_date"), "2026-04-07")

            app.close_commitment(commitment_id=commitment_id, note="Done")
            self.assertEqual(len(app.query.open_commitments()), 0)

    def test_set_initiative_status_updates_initiative(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            app = FounderAssistant(memory_root=Path(td) / "memory")
            app.set_initiative_status("Ops Hardening", "planning", status_date="2026-03-27")
            app.set_initiative_status("Ops Hardening", "active", status_date="2026-03-28")

            rec = app.query.find_initiative("Ops Hardening")
            assert rec is not None
            self.assertEqual(rec["metadata"].get("status"), "active")


if __name__ == "__main__":
    unittest.main()
