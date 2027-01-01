import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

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

    def test_read_only_retrieval_does_not_update_access_metadata(self):
        self.add("readonly", "s1", "VERSAL long-term memory context")
        items = retrieve_session_memories(
            self.db,
            "s1",
            "VERSAL memory context",
            record_access=False,
        )
        self.assertEqual([item["id"] for item in items], ["readonly"])
        row = self.db.execute(
            "SELECT access_count,last_accessed_at FROM hypermemory_records WHERE id='readonly'"
        ).fetchone()
        self.assertEqual(row["access_count"], 0)
        self.assertIsNone(row["last_accessed_at"])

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


    def test_nested_non_string_tags_do_not_crash_retrieval(self):
        self.add(
            "nested-tags",
            "s1",
            "VERSAL memory architecture",
            tags='[{"nested": true}, ["not", "a", "tag"], "reasoning", "", 7]',
        )
        items = retrieve_session_memories(self.db, "s1", "VERSAL memory")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["tags"], ["reasoning"])

    def test_valid_non_list_tags_and_malformed_numeric_metadata_are_safe(self):
        self.add("bad-metadata", "s1", "VERSAL memory")
        self.db.execute(
            "UPDATE hypermemory_records SET tags_json=?, confidence=?, importance=? WHERE id=?",
            ('{"unexpected":"object"}', "NaN", "not-a-number", "bad-metadata"),
        )
        self.db.commit()
        items = retrieve_session_memories(self.db, "s1", "VERSAL memory")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["tags"], [])
        self.assertEqual(items[0]["confidence"], 0.0)
        self.assertEqual(items[0]["importance"], 1)
        self.assertFalse(items[0]["is_verified_fact"])

    def test_access_analytics_failure_does_not_hide_retrieved_memories(self):
        self.add("read-only", "s1", "VERSAL memory architecture")

        class ReadOnlyMetadataDB:
            def execute(inner_self, *args, **kwargs):
                return self.db.execute(*args, **kwargs)

            def executemany(inner_self, *args, **kwargs):
                raise RuntimeError("metadata store is read-only")

        items = retrieve_session_memories(ReadOnlyMetadataDB(), "s1", "VERSAL memory")
        self.assertEqual([item["id"] for item in items], ["read-only"])
        row = self.db.execute(
            "SELECT access_count,last_accessed_at FROM hypermemory_records WHERE id='read-only'"
        ).fetchone()
        self.assertEqual(row["access_count"], 0)
        self.assertIsNone(row["last_accessed_at"])

    def test_non_string_query_fails_closed(self):
        self.add("typed", "s1", "VERSAL memory architecture")
        self.assertEqual(retrieve_session_memories(self.db, "s1", None), [])


    def test_retrieves_relevant_memory_older_than_500_newer_records(self):
        self.add("old-relevant", "s1", "VERSAL rare memory from the older archive")
        self.db.execute(
            "UPDATE hypermemory_records SET created_at=? WHERE id=?",
            ("2020-01-01T00:00:00+00:00", "old-relevant"),
        )
        self.db.executemany(
            "INSERT INTO hypermemory_records "
            "(id,session_id,content,memory_type,tags_json,confidence,importance,source,status,created_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            [
                (f"new-{index:04d}", "s1", f"Unrelated recent note {index}", "fact",
                 "[]", 0.8, 3, "user_confirmed", "active",
                 f"2026-12-{(index % 28) + 1:02d}T12:00:00+00:00")
                for index in range(501)
            ],
        )
        self.db.commit()
        items = retrieve_session_memories(self.db, "s1", "VERSAL rare memory")
        self.assertIn("old-relevant", [item["id"] for item in items])


    def test_scan_budget_is_enforced_and_reported_as_incomplete(self):
        self.add("000-old", "s1", "VERSAL rare memory from the older archive")
        self.db.execute(
            "UPDATE hypermemory_records SET created_at=? WHERE id=?",
            ("2020-01-01T00:00:00+00:00", "000-old"),
        )
        self.db.executemany(
            "INSERT INTO hypermemory_records "
            "(id,session_id,content,memory_type,tags_json,confidence,importance,source,status,created_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            [
                (f"new-{index:02d}", "s1", f"Unrelated recent note {index}", "fact",
                 "[]", 0.8, 3, "user_confirmed", "active",
                 f"2026-12-{(index % 28) + 1:02d}T12:00:00+00:00")
                for index in range(8)
            ],
        )
        self.db.commit()
        with patch("backend.app.companion_memory.RETRIEVAL_SCAN_LIMIT", 5):
            result = retrieve_session_memories(
                self.db, "s1", "VERSAL rare memory", return_metadata=True,
            )
        self.assertEqual(result["coverage"]["available_records"], 9)
        self.assertEqual(result["coverage"]["scanned_records"], 5)
        self.assertFalse(result["coverage"]["complete"])
        self.assertNotIn("000-old", [item["id"] for item in result["items"]])



if __name__ == "__main__":
    unittest.main()
