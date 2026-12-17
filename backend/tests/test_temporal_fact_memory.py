import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from backend.app import world_model


class TemporalFactMemoryTests(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        def connect():
            db = sqlite3.connect(self.path)
            db.row_factory = sqlite3.Row
            return db
        self.patch = patch.object(world_model, "connect", side_effect=connect)
        self.patch.start()
        world_model.init_world_model_db()

    def tearDown(self):
        self.patch.stop()
        os.unlink(self.path)

    def test_conflicting_overlapping_facts_are_preserved_for_review(self):
        first = world_model.add_temporal_fact(world_model.TemporalFactIn(
            session_id="s1", fact_key="home_city", fact_value="Stockholm",
            valid_from="2026-01-01T00:00:00Z", evidence="observed",
        ))
        second = world_model.add_temporal_fact(world_model.TemporalFactIn(
            session_id="s1", fact_key="home_city", fact_value="Gothenburg",
            valid_from="2026-06-01T00:00:00Z", evidence="hypothesis",
        ))
        self.assertEqual(first["status"], "active")
        self.assertEqual(second["status"], "conflict")
        self.assertEqual(second["conflicts_with"], [first["fact_id"]])
        data = world_model.list_temporal_facts(session_id="s1", limit=100, include_history=True)
        self.assertEqual(data["count"], 2)
        self.assertEqual(data["conflict_count"], 2)
        self.assertGreaterEqual(len(data["history"]), 3)
        self.assertFalse(data["policy"]["conflicts_are_auto_resolved"])

    def test_duplicate_overlapping_fact_is_not_written_twice(self):
        first = world_model.add_temporal_fact(world_model.TemporalFactIn(
            session_id="s1", fact_key="profile.name", fact_value="Alex",
            valid_from="2026-01-01T00:00:00Z",
        ))
        duplicate = world_model.add_temporal_fact(world_model.TemporalFactIn(
            session_id="s1", fact_key="profile.name", fact_value="Alex",
            valid_from="2026-02-01T00:00:00Z",
        ))
        self.assertTrue(duplicate["duplicate"])
        self.assertFalse(duplicate["created"])
        self.assertEqual(duplicate["fact_id"], first["fact_id"])
        data = world_model.list_temporal_facts(session_id="s1", limit=100)
        self.assertEqual(data["count"], 1)

    def test_non_overlapping_facts_do_not_conflict(self):
        world_model.add_temporal_fact(world_model.TemporalFactIn(
            session_id="s1", fact_key="role", fact_value="Student",
            valid_from="2025-01-01T00:00:00Z", valid_to="2025-06-01T00:00:00Z",
        ))
        result = world_model.add_temporal_fact(world_model.TemporalFactIn(
            session_id="s1", fact_key="role", fact_value="Engineer",
            valid_from="2025-06-01T00:00:00Z",
        ))
        self.assertEqual(result["status"], "active")
        self.assertFalse(result["requires_human_review"])

    def test_resolution_is_audited_and_keeps_original_fact(self):
        item = world_model.add_temporal_fact(world_model.TemporalFactIn(
            session_id="s1", fact_key="status", fact_value="old",
        ))
        result = world_model.resolve_temporal_fact(
            item["fact_id"],
            world_model.TemporalFactResolutionIn(
                session_id="s1", status="superseded", note="Подтверждено новое значение",
            ),
        )
        self.assertTrue(result["history_preserved"])
        data = world_model.list_temporal_facts(session_id="s1", limit=100, include_history=True)
        self.assertEqual(data["items"][0]["status"], "superseded")
        self.assertTrue(any(x["action"] == "human_superseded" for x in data["history"]))

    def test_confirming_one_conflict_supersedes_overlapping_competitor_with_audit(self):
        older = world_model.add_temporal_fact(world_model.TemporalFactIn(
            session_id="s1", fact_key="home_city", fact_value="Stockholm",
            valid_from="2026-01-01T00:00:00Z",
        ))
        newer = world_model.add_temporal_fact(world_model.TemporalFactIn(
            session_id="s1", fact_key="home_city", fact_value="Gothenburg",
            valid_from="2026-06-01T00:00:00Z",
        ))
        world_model.resolve_temporal_fact(
            newer["fact_id"],
            world_model.TemporalFactResolutionIn(
                session_id="s1", status="confirmed", note="Подтверждено пользователем",
            ),
        )
        data = world_model.list_temporal_facts(session_id="s1", limit=100, include_history=True)
        statuses = {item["id"]: item["status"] for item in data["items"]}
        self.assertEqual(statuses[newer["fact_id"]], "confirmed")
        self.assertEqual(statuses[older["fact_id"]], "superseded")
        self.assertTrue(any(x["action"] == "human_superseded_by_confirmation" for x in data["history"]))

    def test_fact_isolation_and_invalid_interval(self):
        world_model.add_temporal_fact(world_model.TemporalFactIn(
            session_id="s1", fact_key="secret", fact_value="one",
        ))
        self.assertEqual(world_model.list_temporal_facts(session_id="s2", limit=100)["count"], 0)
        with self.assertRaises(HTTPException) as error:
            world_model.add_temporal_fact(world_model.TemporalFactIn(
                session_id="s1", fact_key="x", fact_value="y",
                valid_from="2026-05-01T00:00:00Z", valid_to="2026-04-01T00:00:00Z",
            ))
        self.assertEqual(error.exception.status_code, 422)

    def test_invalid_date_is_rejected(self):
        with self.assertRaises(HTTPException) as error:
            world_model.add_temporal_fact(world_model.TemporalFactIn(
                session_id="s1", fact_key="x", fact_value="y", valid_from="tomorrow",
            ))
        self.assertEqual(error.exception.status_code, 422)


if __name__ == "__main__":
    unittest.main()
