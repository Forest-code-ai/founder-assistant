"""Ollama planner (plan only, never direct execution)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any
from urllib import request


ALLOWED_TOOLS = {"safe_command", "browser"}


class PlannerError(ValueError):
    """Raised when planner output cannot be trusted."""


@dataclass
class OllamaPlanner:
    model: str = "qwen2.5:3b"
    host: str = "http://127.0.0.1:11434"
    timeout_seconds: int = 60

    def plan_task(self, task: dict[str, Any], memory_context: dict[str, Any]) -> dict[str, Any]:
        prompt = self._build_prompt(task=task, memory_context=memory_context)
        payload = {
            "model": self.model,
            "stream": False,
            "format": "json",
            "prompt": prompt,
            "options": {
                "temperature": 0,
                "top_p": 0.1,
                "num_predict": 220,
            },
        }
        body = json.dumps(payload).encode("utf-8")
        req = request.Request(
            url=f"{self.host.rstrip('/')}/api/generate",
            method="POST",
            headers={"Content-Type": "application/json"},
            data=body,
        )
        with request.urlopen(req, timeout=self.timeout_seconds) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
        return parse_plan_payload(raw)

    def _build_prompt(self, task: dict[str, Any], memory_context: dict[str, Any]) -> str:
        return (
            "You are a planning model for a bounded founder assistant.\n"
            "RULES (strict):\n"
            "- Return EXACTLY ONE JSON object. No markdown. No code fences. No explanations. No extra keys.\n"
            "- Never execute anything. Plan only.\n"
            "- Allowed tools: safe_command, browser.\n"
            "- External or network actions MUST set requires_approval=true.\n"
            "- If unsure, return a single safe_command action with name=founder_daily_brief.\n"
            "REQUIRED SCHEMA (all keys mandatory):\n"
            '{"plan_summary":"<string, max 400 chars>",'
            '"actions":[{"id":"a1","tool":"safe_command|browser","reason":"<string>","requires_approval":true|false,"params":{...}}]}\n'
            "safe_command params: {\"name\":\"founder_daily_brief|founder_weekly_review|founder_show_commitments|git_status_repo|list_runtime_memory\",\"args\":{...}}\n"
            "browser params: {\"job\":\"open_public_url\",\"url\":\"https://...\"}\n"
            "Every action MUST contain: id, tool, reason, requires_approval, params.\n"
            "Do NOT include any key not listed above.\n"
            f"TASK_JSON: {json.dumps(task, ensure_ascii=True)}\n"
            f"MEMORY_CONTEXT_JSON: {json.dumps(memory_context, ensure_ascii=True)}\n"
        )


def parse_plan_payload(payload: dict[str, Any] | str) -> dict[str, Any]:
    """Parse and validate planner payload into strict plan dict."""
    raw: dict[str, Any]
    if isinstance(payload, str):
        raw = json.loads(payload)
    else:
        raw = payload

    # Ollama /api/generate typically returns {"response": "<json string>", ...}
    if "response" in raw and isinstance(raw["response"], str):
        plan = json.loads(raw["response"])
    else:
        plan = raw

    _validate_plan_schema(plan)
    return plan


def _validate_plan_schema(plan: dict[str, Any]) -> None:
    if not isinstance(plan, dict):
        raise PlannerError("Plan must be a JSON object.")
    if not isinstance(plan.get("plan_summary"), str) or not plan["plan_summary"].strip():
        raise PlannerError("Plan missing non-empty plan_summary.")
    if len(plan["plan_summary"]) > 400:
        raise PlannerError("plan_summary too long.")
    actions = plan.get("actions")
    if not isinstance(actions, list) or not actions:
        raise PlannerError("Plan must contain at least one action.")
    if len(actions) > 5:
        raise PlannerError("Plan action count exceeds limit.")

    ids: set[str] = set()
    for action in actions:
        if not isinstance(action, dict):
            raise PlannerError("Each action must be an object.")
        action_id = action.get("id")
        if not isinstance(action_id, str) or not action_id.strip():
            raise PlannerError("Each action requires id.")
        if action_id in ids:
            raise PlannerError("Action ids must be unique.")
        ids.add(action_id)

        tool = action.get("tool")
        if tool not in ALLOWED_TOOLS:
            raise PlannerError(f"Unknown tool in plan: {tool}")
        if not isinstance(action.get("reason"), str) or not action["reason"].strip():
            raise PlannerError(f"Action {action_id} missing reason.")
        if not isinstance(action.get("requires_approval"), bool):
            raise PlannerError(f"Action {action_id} missing requires_approval boolean.")
        if not isinstance(action.get("params"), dict):
            raise PlannerError(f"Action {action_id} params must be object.")
