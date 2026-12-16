import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from backend.app import training_data


class TrainingDataGateTests(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)

        def connect():
            db = sqlite3.connect(self.path)
            db.row_factory = sqlite3.Row
            return db

        self.patcher = patch.object(training_data, "connect", side_effect=connect)
        self.patcher.start()
        training_data.init_training_data_db()

    def tearDown(self):
        self.patcher.stop()
        os.unlink(self.path)

    def body(self, session="s1", consent=True, text="Проверенный ответ."):
        return training_data.TrainingExampleIn(
            session_id=session,
            messages=[
                training_data.TrainingMessage(role="user", content="Вопрос?"),
                training_data.TrainingMessage(role="assistant", content=text),
            ],
            provenance="user_authored",
            consent_confirmed=consent,
        )

    def test_submission_is_pending_and_not_exportable_until_approved(self):
        saved = training_data.submit_training_example(self.body())
        self.assertEqual(saved["status"], "pending")
        with self.assertRaises(HTTPException):
            training_data.export_approved_training_data("s1")
        training_data.review_training_example(
            saved["id"], training_data.TrainingReviewIn(
                session_id="s1", decision="approved",
            ),
        )
        response = training_data.export_approved_training_data("s1")
        self.assertIn('"role": "assistant"', response.body.decode("utf-8"))

    def test_explicit_consent_is_required(self):
        with self.assertRaises(HTTPException) as error:
            training_data.submit_training_example(self.body(consent=False))
        self.assertEqual(error.exception.status_code, 403)

    def test_review_is_session_scoped(self):
        saved = training_data.submit_training_example(self.body(session="private-a"))
        with self.assertRaises(HTTPException) as error:
            training_data.review_training_example(
                saved["id"], training_data.TrainingReviewIn(
                    session_id="private-b", decision="approved",
                ),
            )
        self.assertEqual(error.exception.status_code, 404)

    def test_rejected_example_never_exports(self):
        saved = training_data.submit_training_example(self.body())
        training_data.review_training_example(
            saved["id"], training_data.TrainingReviewIn(
                session_id="s1", decision="rejected",
            ),
        )
        with self.assertRaises(HTTPException):
            training_data.export_approved_training_data("s1")

    def test_invalid_message_order_is_rejected(self):
        body = self.body()
        body.messages = [
            training_data.TrainingMessage(role="assistant", content="Сначала ответ"),
            training_data.TrainingMessage(role="user", content="Вопрос"),
        ]
        with self.assertRaises(HTTPException):
            training_data.submit_training_example(body)

    def test_system_message_only_allowed_at_start(self):
        body = self.body()
        body.messages = [
            training_data.TrainingMessage(role="user", content="Вопрос"),
            training_data.TrainingMessage(role="system", content="Нельзя здесь"),
            training_data.TrainingMessage(role="assistant", content="Ответ"),
        ]
        with self.assertRaises(HTTPException):
            training_data.submit_training_example(body)

    def test_list_returns_messages_and_status_for_current_session(self):
        saved = training_data.submit_training_example(self.body(session="s1"))
        items = training_data.list_training_examples("s1", status="pending")
        self.assertEqual(items["count"], 1)
        self.assertEqual(items["items"][0]["id"], saved["id"])
        self.assertEqual(items["items"][0]["messages"][0]["role"], "user")
        self.assertEqual(training_data.list_training_examples("s2")["count"], 0)

    def test_list_status_filter_is_validated(self):
        with self.assertRaises(HTTPException):
            training_data.list_training_examples("s1", status="unknown")

    def test_export_is_session_isolated(self):
        saved = training_data.submit_training_example(self.body(session="s1"))
        training_data.review_training_example(
            saved["id"], training_data.TrainingReviewIn(
                session_id="s1", decision="approved",
            ),
        )
        with self.assertRaises(HTTPException):
            training_data.export_approved_training_data("s2")


if __name__ == "__main__":
    unittest.main()
