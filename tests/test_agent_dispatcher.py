import tempfile
import unittest
from pathlib import Path

from founder_assistant.agent_runner.dispatcher import ToolDispatcher
from founder_assistant.agent_runner.policy import PolicyViolation
from founder_assistant.agent_runner.safe_exec import SafeCommandExecutor


class _FakeBrowserTool:
    def run_open_public_url(self, url: str):  # type: ignore[no-untyped-def]
        return {"ok": True, "url": url, "title": "Fake Title", "screenshot_path": "/tmp/fake.png"}


class DispatcherTests(unittest.TestCase):
    def test_dispatch_safe_command(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            memory = root / "runtime_memory"
            memory.mkdir(parents=True, exist_ok=True)
            dispatcher = ToolDispatcher(
                safe_exec=SafeCommandExecutor(memory_root=memory, repo_root=root),
                browser_tool=_FakeBrowserTool(),  # type: ignore[arg-type]
            )
            action = {
                "id": "a1",
                "tool": "safe_command",
                "reason": "Show commitments",
                "requires_approval": False,
                "params": {"name": "founder_show_commitments", "args": {}},
            }
            result = dispatcher.dispatch(action, run_artifacts_dir=root / "artifacts")
            self.assertTrue(result["ok"])
            self.assertIn("output", result)

    def test_dispatch_browser_with_fake_tool(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            dispatcher = ToolDispatcher(
                safe_exec=SafeCommandExecutor(memory_root=root / "runtime_memory", repo_root=root),
                browser_tool=_FakeBrowserTool(),  # type: ignore[arg-type]
            )
            action = {
                "id": "a1",
                "tool": "browser",
                "reason": "Capture page",
                "requires_approval": True,
                "params": {"job": "open_public_url", "url": "https://example.com"},
            }
            result = dispatcher.dispatch(action, run_artifacts_dir=root / "artifacts")
            self.assertEqual(result["title"], "Fake Title")

    def test_dispatch_rejects_unknown_safe_command(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            dispatcher = ToolDispatcher(
                safe_exec=SafeCommandExecutor(memory_root=root / "runtime_memory", repo_root=root),
                browser_tool=_FakeBrowserTool(),  # type: ignore[arg-type]
            )
            action = {
                "id": "a1",
                "tool": "safe_command",
                "reason": "Bad command",
                "requires_approval": False,
                "params": {"name": "rm_rf_everything", "args": {}},
            }
            with self.assertRaises(PolicyViolation):
                dispatcher.dispatch(action, run_artifacts_dir=root / "artifacts")


if __name__ == "__main__":
    unittest.main()
