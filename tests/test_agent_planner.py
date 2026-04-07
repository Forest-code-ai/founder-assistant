import json
import unittest

from founder_assistant.agent_runner.planner import PlannerError, parse_plan_payload


class PlannerParsingTests(unittest.TestCase):
    def test_parse_valid_wrapped_ollama_response(self) -> None:
        payload = {
            "response": (
                '{"plan_summary":"Generate daily brief","actions":['
                '{"id":"a1","tool":"safe_command","reason":"produce brief","requires_approval":false,'
                '"params":{"name":"founder_daily_brief","args":{"date":"2026-03-27"}}}'
                "]}"
            )
        }
        plan = parse_plan_payload(payload)
        self.assertEqual(plan["plan_summary"], "Generate daily brief")
        self.assertEqual(plan["actions"][0]["tool"], "safe_command")

    def test_parse_invalid_plan_raises(self) -> None:
        payload = {"response": '{"plan_summary":"","actions":[]}'}
        with self.assertRaises(PlannerError):
            parse_plan_payload(payload)

    def test_fenced_code_block_fails(self) -> None:
        """Model output wrapped in a code fence must fail cleanly (no silent repair)."""
        fenced = (
            "```json\n"
            '{"plan_summary":"brief","actions":['
            '{"id":"a1","tool":"safe_command","reason":"x","requires_approval":false,'
            '"params":{"name":"founder_daily_brief","args":{}}}'
            "]}\n"
            "```"
        )
        payload = {"response": fenced}
        with self.assertRaises(Exception):
            parse_plan_payload(payload)

    def test_missing_plan_summary_fails(self) -> None:
        """Plan without plan_summary must fail cleanly."""
        plan = {
            "actions": [
                {
                    "id": "a1",
                    "tool": "safe_command",
                    "reason": "x",
                    "requires_approval": False,
                    "params": {"name": "founder_daily_brief", "args": {}},
                }
            ]
        }
        payload = {"response": json.dumps(plan)}
        with self.assertRaises(PlannerError):
            parse_plan_payload(payload)

    def test_missing_requires_approval_fails(self) -> None:
        """Action missing requires_approval must fail cleanly."""
        plan = {
            "plan_summary": "brief",
            "actions": [
                {
                    "id": "a1",
                    "tool": "safe_command",
                    "reason": "x",
                    "params": {"name": "founder_daily_brief", "args": {}},
                }
            ],
        }
        payload = {"response": json.dumps(plan)}
        with self.assertRaises(PlannerError):
            parse_plan_payload(payload)

    def test_valid_minimal_safe_command_passes(self) -> None:
        """Minimal valid safe_command plan must pass validation."""
        plan = {
            "plan_summary": "Run daily brief",
            "actions": [
                {
                    "id": "a1",
                    "tool": "safe_command",
                    "reason": "produce brief",
                    "requires_approval": False,
                    "params": {"name": "founder_daily_brief", "args": {}},
                }
            ],
        }
        payload = {"response": json.dumps(plan)}
        result = parse_plan_payload(payload)
        self.assertEqual(result["plan_summary"], "Run daily brief")
        self.assertFalse(result["actions"][0]["requires_approval"])


if __name__ == "__main__":
    unittest.main()
