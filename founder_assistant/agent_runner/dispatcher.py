"""Policy-bound tool dispatcher."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .browser_tool import BrowserTool
from .policy import PolicyViolation, validate_action
from .safe_exec import SafeCommandExecutor


class ToolDispatcher:
    def __init__(
        self,
        safe_exec: SafeCommandExecutor,
        browser_tool: BrowserTool | None = None,
    ) -> None:
        self.safe_exec = safe_exec
        self.browser_tool = browser_tool

    def dispatch(self, action: dict[str, Any], run_artifacts_dir: str | Path) -> dict[str, Any]:
        validate_action(action)
        tool = action["tool"]
        params = action["params"]

        if tool == "safe_command":
            return self.safe_exec.run(name=params["name"], args=params.get("args", {}))

        if tool == "browser":
            if self.browser_tool is None:
                self.browser_tool = BrowserTool(artifacts_dir=run_artifacts_dir)
            job = params["job"]
            if job != "open_public_url":
                raise PolicyViolation(f"Unsupported browser job: {job}")
            return self.browser_tool.run_open_public_url(url=params["url"])

        raise PolicyViolation(f"Unknown tool dispatch: {tool}")
