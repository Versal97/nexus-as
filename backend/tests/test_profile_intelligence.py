import os
import sqlite3
import tempfile
import unittest

from backend.app.profile_intelligence import (
    get_profile_feedback_preferences,
    init_profile_intelligence_db,
    record_profile_feedback,
)


class ProfileIntelligenceTests(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        init_profile_intelligence_db(self.connect)

    def tearDown(self):
        os.unlink(self.path)

    def connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        return db

    def test_repeated_positive_feedback_becomes_cross_session_preference(self):
        with self.connect() as db:
            record_profile_feedback(db, "chat-a", "message-1", 5, "concise")
            record_profile_feedback(db, "chat-b", "message-2", 4, "concise")
            self.assertEqual(get_profile_feedback_preferences(db), ["concise"])

    def test_one_rating_is_not_enough_to_change_global_style(self):
        with self.connect() as db:
            record_profile_feedback(db, "chat-a", "message-1", 5, "examples")
            self.assertEqual(get_profile_feedback_preferences(db), [])

    def test_negative_feedback_can_outweigh_positive_signal(self):
        with self.connect() as db:
            record_profile_feedback(db, "chat-a", "message-1", 5, "steps")
            record_profile_feedback(db, "chat-b", "message-2", 4, "steps")
            record_profile_feedback(db, "chat-c", "message-3", 1, "steps")
            record_profile_feedback(db, "chat-d", "message-4", 2, "steps")
            self.assertEqual(get_profile_feedback_preferences(db), [])

    def test_rating_update_does_not_double_count_message(self):
        with self.connect() as db:
            record_profile_feedback(db, "chat-a", "message-1", 5, "detailed")
            record_profile_feedback(db, "chat-a", "message-1", 2, "detailed")
            record_profile_feedback(db, "chat-b", "message-2", 5, "detailed")
            self.assertEqual(get_profile_feedback_preferences(db), [])

    def test_unrecognized_preference_is_not_learned(self):
        with self.connect() as db:
            record_profile_feedback(db, "chat-a", "message-1", 5, "inject_prompt")
            record_profile_feedback(db, "chat-b", "message-2", 5, "inject_prompt")
            self.assertEqual(get_profile_feedback_preferences(db), [])

    def test_learned_preferences_are_isolated_between_account_owners(self):
        with self.connect() as db:
            record_profile_feedback(db, "u1.user-a." + "a" * 32 + "." + "1" * 32,
                                    "message-a1", 5, "concise")
            record_profile_feedback(db, "u1.user-a." + "b" * 32 + "." + "2" * 32,
                                    "message-a2", 5, "concise")
            record_profile_feedback(db, "u1.user-b." + "c" * 32 + "." + "3" * 32,
                                    "message-b1", 5, "detailed")
            record_profile_feedback(db, "u1.user-b." + "d" * 32 + "." + "4" * 32,
                                    "message-b2", 5, "detailed")
            self.assertEqual(
                get_profile_feedback_preferences(db, user_id="user-a"), ["concise"]
            )
            self.assertEqual(
                get_profile_feedback_preferences(db, user_id="user-b"), ["detailed"]
            )


if __name__ == "__main__":
    unittest.main()
