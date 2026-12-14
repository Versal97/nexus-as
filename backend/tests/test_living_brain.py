import unittest
from pydantic import ValidationError

from backend.app.living_brain import TaskStatusIn


class LivingBrainTests(unittest.TestCase):
    def test_terminal_task_states_are_accepted(self):
        for status in ("completed", "failed", "cancelled"):
            self.assertEqual(TaskStatusIn(status=status).status, status)

    def test_non_terminal_or_unknown_states_are_rejected(self):
        for status in ("planned", "running", "deleted", "anything"):
            with self.assertRaises(ValidationError):
                TaskStatusIn(status=status)


if __name__ == "__main__":
    unittest.main()
