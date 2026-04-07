"""Policy checks for bounded agent actions."""

from __future__ import annotations

import ipaddress
from typing import Any
from urllib.parse import urlparse


ALLOWED_TOOLS = {"safe_command", "browser"}
ALLOWED_SAFE_COMMANDS = {
    "founder_daily_brief",
    "founder_weekly_review",
    "founder_show_commitments",
    "git_status_repo",
    "list_runtime_memory",
}
ALLOWED_BROWSER_JOBS = {"open_public_url"}


class PolicyViolation(ValueError):
    """Raised when plan or action violates safety policy."""


def validate_plan(plan: dict[str, Any], approved_external_actions: set[str] | None = None) -> None:
    approved = approved_external_actions or set()
    actions = plan.get("actions", [])
    if not isinstance(actions, list) or not actions:
        raise PolicyViolation("Plan must contain actions.")

    for action in actions:
        validate_action(action)
        if action_has_external_side_effect(action) and action["id"] not in approved:
            raise PolicyViolation(
                f"Action {action['id']} requires explicit human approval (approved_external_actions missing)."
            )


def validate_action(action: dict[str, Any]) -> None:
    tool = action.get("tool")
    params = action.get("params")
    if tool not in ALLOWED_TOOLS:
        raise PolicyViolation(f"Tool not allowed: {tool}")
    if not isinstance(params, dict):
        raise PolicyViolation("Action params must be an object.")

    if tool == "safe_command":
        name = params.get("name")
        if name not in ALLOWED_SAFE_COMMANDS:
            raise PolicyViolation(f"Safe command not allowlisted: {name}")
        if not isinstance(params.get("args", {}), dict):
            raise PolicyViolation("safe_command args must be an object.")
        return

    if tool == "browser":
        if action.get("requires_approval") is not True:
            raise PolicyViolation("Browser actions must set requires_approval=true.")
        job = params.get("job")
        if job not in ALLOWED_BROWSER_JOBS:
            raise PolicyViolation(f"Browser job not allowlisted: {job}")
        url = params.get("url")
        if not isinstance(url, str) or not url.strip():
            raise PolicyViolation("Browser job must include a non-empty url.")
        if not _is_public_http_url(url):
            raise PolicyViolation(f"URL not allowed for browser job: {url}")
        return

    raise PolicyViolation(f"Unhandled tool policy: {tool}")


def action_has_external_side_effect(action: dict[str, Any]) -> bool:
    # Browser navigation is network egress and always requires human approval.
    return action.get("tool") == "browser"


def _is_public_http_url(raw_url: str) -> bool:
    parsed = urlparse(raw_url.strip())
    if parsed.scheme not in {"http", "https"}:
        return False
    if not parsed.hostname:
        return False
    host = parsed.hostname.strip().lower()
    if host in {"localhost", "127.0.0.1", "::1"}:
        return False
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            return False
    except ValueError:
        # Non-IP host is acceptable unless obviously local-network named.
        if host.endswith(".local") or host.endswith(".internal"):
            return False
    return True
