import unittest

from founder_assistant.agent_runner.policy import PolicyViolation, validate_plan


class PolicyValidationTests(unittest.TestCase):
    def test_safe_command_plan_passes_without_external_approval(self) -> None:
        plan = {
            "plan_summary": "Show commitments",
            "actions": [
                {
                    "id": "a1",
                    "tool": "safe_command",
                    "reason": "Local read",
                    "requires_approval": False,
                    "params": {"name": "founder_show_commitments", "args": {}},
                }
            ],
        }
        validate_plan(plan, approved_external_actions=set())

    def test_browser_action_requires_human_approval(self) -> None:
        plan = {
            "plan_summary": "Open public URL",
            "actions": [
                {
                    "id": "a1",
                    "tool": "browser",
                    "reason": "Capture page",
                    "requires_approval": True,
                    "params": {"job": "open_public_url", "url": "https://example.com"},
                }
            ],
        }
        with self.assertRaises(PolicyViolation):
            validate_plan(plan, approved_external_actions=set())

        # Explicit approval unlocks exactly this action id.
        validate_plan(plan, approved_external_actions={"a1"})

    def test_localhost_browser_url_is_rejected(self) -> None:
        plan = {
            "plan_summary": "Open localhost",
            "actions": [
                {
                    "id": "a1",
                    "tool": "browser",
                    "reason": "Unsafe target",
                    "requires_approval": True,
                    "params": {"job": "open_public_url", "url": "http://localhost:3000"},
                }
            ],
        }
        with self.assertRaises(PolicyViolation):
            validate_plan(plan, approved_external_actions={"a1"})

    def test_browser_action_without_requires_approval_flag_is_rejected(self) -> None:
        plan = {
            "plan_summary": "Open public site unsafely",
            "actions": [
                {
                    "id": "a1",
                    "tool": "browser",
                    "reason": "Capture page",
                    "requires_approval": False,
                    "params": {"job": "open_public_url", "url": "https://example.com"},
                }
            ],
        }
        with self.assertRaises(PolicyViolation):
            validate_plan(plan, approved_external_actions={"a1"})


if __name__ == "__main__":
    unittest.main()
