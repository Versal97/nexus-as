import os
import sqlite3
import tempfile
import unittest

from backend.app.companion_memory import retrieve_session_memories


class CompanionMemoryRetrievalTests(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        self.db = sqlite3.connect(self.path)
        self.db.row_factory = sqlite3.Row
        self.db.execute("""CREATE TABLE hypermemory_records (
            id TEXT PRIMARY KEY, session_id TEXT NOT NULL, content TEXT NOT NULL,
            memory_type TEXT NOT NULL, tags_json TEXT NOT NULL, confidence REAL NOT NULL,
            importance INTEGER NOT NULL, source TEXT NOT NULL, status TEXT NOT NULL,
            access_count INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL,
            last_accessed_at TEXT)""")

    def tearDown(self):
        self.db.close()
        os.unlink(self.path)

    def add(self, record_id, session, content, *, tags="[]", status="active", importance=3):
        self.db.execute(
            "INSERT INTO hypermemory_records "
            "(id,session_id,content,memory_type,tags_json,confidence,importance,source,status,created_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            (record_id, session, content, "project", tags, 0.8, importance,
             "user_confirmed", status, "2026-12-18T12:00:00+00:00"),
        )
        self.db.commit()

    def test_retrieves_relevant_records_and_updates_access_metadata(self):
        self.add("a", "s1", "VERSAL long-term memory retrieval architecture")
        self.add("b", "s1", "Unrelated garden notes")
        items = retrieve_session_memories(self.db, "s1", "Improve VERSAL memory retrieval")
        self.assertEqual([item["id"] for item in items], ["a"])
        self.assertFalse(items[0]["is_verified_fact"])
        row = self.db.execute("SELECT access_count,last_accessed_at FROM hypermemory_records WHERE id='a'").fetchone()
        self.assertEqual(row["access_count"], 1)
        self.assertTrue(row["last_accessed_at"])

    def test_never_crosses_session_boundaries(self):
        self.add("private", "s2", "VERSAL memory architecture")
        self.assertEqual(retrieve_session_memories(self.db, "s1", "VERSAL memory"), [])

    def test_archived_records_are_not_retrieved(self):
        self.add("old", "s1", "VERSAL memory architecture", status="archived")
        self.assertEqual(retrieve_session_memories(self.db, "s1", "VERSAL memory"), [])

    def test_tags_improve_recall(self):
        self.add("tagged", "s1", "Project notes", tags='["metacognition","reasoning"]')
        items = retrieve_session_memories(self.db, "s1", "metacognition")
        self.assertEqual([item["id"] for item in items], ["tagged"])

    def test_limits_are_bounded_and_invalid_scope_fails_closed(self):
        for index in range(10):
            self.add(str(index), "s1", "VERSAL memory reasoning " + str(index))
        items = retrieve_session_memories(self.db, "s1", "VERSAL memory", limit=99, max_chars=256)
        self.assertLessEqual(len(items), 12)
        self.assertEqual(retrieve_session_memories(self.db, "", "VERSAL"), [])

    def test_malformed_tags_do_not_break_retrieval(self):
        self.add("bad-tags", "s1", "VERSAL memory")
        self.db.execute("UPDATE hypermemory_records SET tags_json='not-json' WHERE id='bad-tags'")
        self.db.commit()
        self.assertEqual(len(retrieve_session_memories(self.db, "s1", "VERSAL memory")), 1)


if __name__ == "__main__":
    unittest.main()
