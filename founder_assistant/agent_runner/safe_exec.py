"""Named, bounded local command execution."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from founder_assistant.service import FounderAssistant

from .policy import ALLOWED_SAFE_COMMANDS, PolicyViolation


class SafeCommandExecutor:
    """Dispatches only explicitly named allowlisted commands."""

    def __init__(self, memory_root: str | Path, repo_root: str | Path) -> None:
        self.memory_root = Path(memory_root)
        self.repo_root = Path(repo_root)

    def run(self, name: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = args or {}
        if name not in ALLOWED_SAFE_COMMANDS:
            raise PolicyViolation(f"Command not allowed: {name}")

        if name == "founder_daily_brief":
            app = FounderAssistant(memory_root=self.memory_root)
            result = app.daily_brief(for_date=payload.get("date"), persist=bool(payload.get("persist", True)))
            return {"ok": True, "command": name, "path": result.get("path", ""), "output": result["markdown"]}

        if name == "founder_weekly_review":
            app = FounderAssistant(memory_root=self.memory_root)
            result = app.weekly_review(week_ending=payload.get("week_ending"), persist=bool(payload.get("persist", True)))
            return {"ok": True, "command": name, "path": result.get("path", ""), "output": result["markdown"]}

        if name == "founder_show_commitments":
            app = FounderAssistant(memory_root=self.memory_root)
            lines = app.commitments()
            return {"ok": True, "command": name, "output": "\n".join(lines) if lines else "no open commitments"}

        if name == "git_status_repo":
            proc = subprocess.run(
                ["git", "-C", str(self.repo_root), "status", "--short"],
                check=False,
                capture_output=True,
                text=True,
            )
            return {
                "ok": proc.returncode == 0,
                "command": name,
                "returncode": proc.returncode,
                "output": proc.stdout.strip(),
                "stderr": proc.stderr.strip(),
            }

        if name == "list_runtime_memory":
            if not self.memory_root.exists():
                return {"ok": True, "command": name, "output": "memory root does not exist"}
            files = sorted(
                [str(path.relative_to(self.memory_root)) for path in self.memory_root.rglob("*") if path.is_file()]
            )
            return {"ok": True, "command": name, "output": "\n".join(files[:500])}

        raise PolicyViolation(f"Unhandled allowed command: {name}")
