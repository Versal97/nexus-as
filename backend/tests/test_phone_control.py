import unittest

from backend.app.phone_control import validate_phone_plan


class PhonePlanValidationTests(unittest.TestCase):
    def test_allowed_actions_are_normalized(self):
        plan = validate_phone_plan({"actions": [
            {"type": "search_web", "params": {"query": "погода в Стокгольме"}},
            {"type": "create_note", "params": {"body": "Купить молоко"}},
            {"type": "set_timer", "params": {"seconds": 60}},
        ]})
        self.assertEqual([x["type"] for x in plan["actions"]], ["search_web", "create_note", "set_timer"])
        self.assertFalse(any(x["requires_confirmation"] for x in plan["actions"]))

    def test_message_and_call_always_require_confirmation(self):
        plan = validate_phone_plan({"actions": [
            {"type": "compose_message", "params": {"recipient": "Анна", "message": "Привет"}},
            {"type": "make_call", "params": {"contact": "Анна"}},
        ]})
        self.assertTrue(all(x["requires_confirmation"] for x in plan["actions"]))

    def test_unsafe_url_becomes_unsupported(self):
        plan = validate_phone_plan({"actions": [
            {"type": "open_url", "params": {"url": "javascript:alert(1)"}}
        ]})
        self.assertEqual(plan["actions"][0]["type"], "unsupported")

    def test_unknown_action_is_never_passed_through(self):
        plan = validate_phone_plan({"actions": [
            {"type": "run_shell", "params": {"command": "rm -rf /"}}
        ]})
        self.assertEqual(plan["actions"][0]["type"], "unsupported")
        self.assertEqual(plan["actions"][0]["params"], {})

    def test_empty_plan_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_phone_plan({"actions": []})


if __name__ == "__main__":
    unittest.main()
