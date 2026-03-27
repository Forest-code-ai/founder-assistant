import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from founder_assistant.cli import main


class CliTests(unittest.TestCase):
    def test_cli_add_note_and_show_commitments(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            memory = Path(td) / "memory"

            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = main(
                    [
                        "--memory-root",
                        str(memory),
                        "add-note",
                        "--text",
                        "TODO follow up with design partner by Friday\ninitiative: Labs",
                        "--date",
                        "2026-03-27",
                    ]
                )
            self.assertEqual(code, 0)
            self.assertIn("saved note:", buffer.getvalue())

            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = main(["--memory-root", str(memory), "show-commitments"])
            self.assertEqual(code, 0)
            self.assertIn("follow up", buffer.getvalue().lower())

    def test_cli_daily_brief_no_write(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            memory = Path(td) / "memory"
            out = io.StringIO()
            with redirect_stdout(out):
                code = main(["--memory-root", str(memory), "daily-brief", "--date", "2026-03-27", "--no-write"])
            self.assertEqual(code, 0)
            self.assertIn("# Daily Brief (2026-03-27)", out.getvalue())

    def test_cli_ask_and_lifecycle_commands(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            memory = Path(td) / "memory"

            with redirect_stdout(io.StringIO()):
                code = main(
                    [
                        "--memory-root",
                        str(memory),
                        "add-note",
                        "--text",
                        "initiative: Growth\nTODO call pilot customer\nDecision: choose onboarding v2",
                        "--date",
                        "2026-03-27",
                    ]
                )
            self.assertEqual(code, 0)

            ask_out = io.StringIO()
            with redirect_stdout(ask_out):
                code = main(["--memory-root", str(memory), "ask", "What", "commitments", "are", "open?"])
            self.assertEqual(code, 0)
            self.assertIn("Open commitments:", ask_out.getvalue())

            commitments_out = io.StringIO()
            with redirect_stdout(commitments_out):
                code = main(["--memory-root", str(memory), "show-commitments"])
            self.assertEqual(code, 0)
            row = commitments_out.getvalue().strip().splitlines()[0]
            commitment_id = row.split("|")[0].replace("id=", "").strip()

            out = io.StringIO()
            with redirect_stdout(out):
                code = main(
                    [
                        "--memory-root",
                        str(memory),
                        "defer-commitment",
                        "--id",
                        commitment_id,
                        "--until",
                        "2026-04-01",
                    ]
                )
            self.assertEqual(code, 0)
            self.assertIn("deferred commitment", out.getvalue())

            out = io.StringIO()
            with redirect_stdout(out):
                code = main(
                    [
                        "--memory-root",
                        str(memory),
                        "redate-commitment",
                        "--id",
                        commitment_id,
                        "--due-date",
                        "2026-04-03",
                    ]
                )
            self.assertEqual(code, 0)
            self.assertIn("redated commitment", out.getvalue())

            out = io.StringIO()
            with redirect_stdout(out):
                code = main(
                    [
                        "--memory-root",
                        str(memory),
                        "close-commitment",
                        "--id",
                        commitment_id,
                    ]
                )
            self.assertEqual(code, 0)
            self.assertIn("closed commitment", out.getvalue())

            out = io.StringIO()
            with redirect_stdout(out):
                code = main(
                    [
                        "--memory-root",
                        str(memory),
                        "set-initiative-status",
                        "--initiative",
                        "Growth",
                        "--status",
                        "paused",
                    ]
                )
            self.assertEqual(code, 0)
            self.assertIn("initiative status set", out.getvalue())


if __name__ == "__main__":
    unittest.main()
