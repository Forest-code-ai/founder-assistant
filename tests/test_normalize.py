import unittest

from founder_assistant.normalize import normalize_note


class NormalizeTests(unittest.TestCase):
    def test_normalize_note_extracts_founder_entities(self) -> None:
        text = """
        initiative: Growth Engine
        Met with @alice and @bob
        TODO call 5 users by Friday
        Decision: we chose to narrow onboarding scope
        Built PRD draft in Notion
        Priority: close 2 pilot customers
        """
        normalized = normalize_note(text, captured_on="2026-03-27")

        self.assertEqual(normalized["captured_on"], "2026-03-27")
        self.assertIn("Growth Engine", normalized["initiatives"])
        self.assertIn("@alice", normalized["people"])
        self.assertIn("@bob", normalized["people"])
        self.assertTrue(normalized["commitments"])
        self.assertTrue(normalized["decision_candidates"])
        self.assertTrue(normalized["artifacts"])
        self.assertTrue(normalized["priorities"])


if __name__ == "__main__":
    unittest.main()
