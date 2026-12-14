import json
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from backend.app import phone_control


class PhonePlanValidationTests(unittest.TestCase):
    def test_allowed_actions_are_normalized(self):
        plan = phone_control.validate_phone_plan({"actions": [
            {"type": "search_web", "params": {"query": "погода в Стокгольме"}},
            {"type": "create_note", "params": {"body": "Купить молоко"}},
            {"type": "set_timer", "params": {"seconds": 60}},
        ]})
        self.assertEqual([x["type"] for x in plan["actions"]], ["search_web", "create_note", "set_timer"])
        self.assertFalse(any(x["requires_confirmation"] for x in plan["actions"]))

    def test_message_and_call_always_require_confirmation(self):
        plan = phone_control.validate_phone_plan({"actions": [
            {"type": "compose_message", "params": {"recipient": "Анна", "message": "Привет"}},
            {"type": "make_call", "params": {"contact": "Анна"}},
        ]})
        self.assertTrue(all(x["requires_confirmation"] for x in plan["actions"]))

    def test_unsafe_url_becomes_unsupported(self):
        plan = phone_control.validate_phone_plan({"actions": [
            {"type": "open_url", "params": {"url": "javascript:alert(1)"}}
        ]})
        self.assertEqual(plan["actions"][0]["type"], "unsupported")

    def test_unknown_action_is_never_passed_through(self):
        plan = phone_control.validate_phone_plan({"actions": [
            {"type": "run_shell", "params": {"command": "rm -rf /"}}
        ]})
        self.assertEqual(plan["actions"][0]["type"], "unsupported")
        self.assertEqual(plan["actions"][0]["params"], {})

    def test_empty_plan_is_rejected(self):
        with self.assertRaises(ValueError):
            phone_control.validate_phone_plan({"actions": []})

    def test_saved_routines_are_isolated_by_session(self):
        with tempfile.NamedTemporaryFile(suffix=".sqlite3") as tmp:
            def connection():
                db = sqlite3.connect(tmp.name)
                db.row_factory = sqlite3.Row
                return db
            with patch.object(phone_control, "connect", side_effect=connection):
                phone_control.init_phone_db()
                plan = {"actions": [
                    {"type": "create_note", "params": {"body": "Мой план"}}
                ]}
                saved = phone_control.save_phone_routine(
                    phone_control.PhoneRoutineIn(session_id="phone-A", name="Мой сценарий", plan=plan)
                )
                routine_id = saved["routine"]["id"]
                self.assertEqual(len(phone_control.list_phone_routines("phone-A")["routines"]), 1)
                self.assertEqual(phone_control.list_phone_routines("phone-B")["routines"], [])
                with self.assertRaises(HTTPException):
                    phone_control.delete_phone_routine(routine_id, "phone-B")
                self.assertEqual(len(phone_control.list_phone_routines("phone-A")["routines"]), 1)
                self.assertEqual(phone_control.delete_phone_routine(routine_id, "phone-A")["status"], "deleted")
                self.assertEqual(phone_control.list_phone_routines("phone-A")["routines"], [])


if __name__ == "__main__":
    unittest.main()
