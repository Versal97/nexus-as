import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from backend.app import world_model
from backend.app.versal_ai6 import (
    AI6AssessmentIn,
    AI6SessionAssessmentIn,
    build_ai6_session_coordinated_assessment,
)


class CrossModuleWorldModelIntegrationTests(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)

        def connect():
            db = sqlite3.connect(self.path)
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
            return db

        self.connect_patch = patch.object(world_model, "connect", side_effect=connect)
        self.connect_patch.start()
        world_model.init_world_model_db()

    def tearDown(self):
        self.connect_patch.stop()
        os.unlink(self.path)

    def _table_counts(self):
        with world_model.connect() as db:
            return {
                table: db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                for table in (
                    "world_entities",
                    "world_relations",
                    "world_observations",
                    "world_causal_evaluations",
                    "world_facts",
                    "world_fact_history",
                )
            }

    def test_ai6_reads_only_current_session_world_model_without_writes(self):
        own = world_model.create_entity(world_model.EntityIn(
            session_id="integration-session-a",
            name="Own system",
            entity_type="service",
        ))
        foreign = world_model.create_entity(world_model.EntityIn(
            session_id="integration-session-b",
            name="Foreign system secret",
            entity_type="service",
        ))
        world_model.add_observation(world_model.ObservationIn(
            session_id="integration-session-a",
            entity_id=own["entity_id"],
            content="Own session observation",
            source="integration-test",
            evidence="observed",
        ))
        world_model.add_observation(world_model.ObservationIn(
            session_id="integration-session-b",
            entity_id=foreign["entity_id"],
            content="Foreign session secret observation",
            source="integration-test",
            evidence="observed",
        ))
        world_model.create_relation(world_model.RelationIn(
            session_id="integration-session-a",
            source_id=own["entity_id"],
            target_id=own["entity_id"],
            relation_type="related_to",
            evidence="hypothesis",
            confidence=0.5,
        ))

        before = self._table_counts()
        result = build_ai6_session_coordinated_assessment(
            AI6SessionAssessmentIn(
                session_id="integration-session-a",
                assessment=AI6AssessmentIn(task="Проверь согласованность контекста сессии"),
                world_model_limit=50,
            )
        )
        after = self._table_counts()

        check = next(
            item for item in result["checks"]
            if item["adapter_id"] == "world_model_session_timeline"
        )
        timeline = check["result"]
        serialized = str(timeline)

        self.assertEqual(timeline["session_id"], "integration-session-a")
        self.assertIn("Own session observation", serialized)
        self.assertNotIn("Foreign session secret", serialized)
        self.assertEqual(result["execution"]["world_model_reads"], 1)
        self.assertTrue(result["omega_execution"]["world_model_read_only"])
        self.assertFalse(result["execution"]["memory_write"])
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()


    def test_world_model_integrity_audit_reports_overlapping_conflicts_without_writes(self):
        with world_model.connect() as db:
            db.execute(
                "INSERT INTO world_facts(session_id, fact_key, fact_value, valid_from, valid_to, source, evidence, status) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                ("integrity-session", "service_state", "online", "2026-01-01T00:00:00Z",
                 "2026-01-10T00:00:00Z", "integration-test", "observed", "active"),
            )
            db.execute(
                "INSERT INTO world_facts(session_id, fact_key, fact_value, valid_from, valid_to, source, evidence, status) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                ("integrity-session", "service_state", "offline", "2026-01-05T00:00:00Z",
                 "2026-01-15T00:00:00Z", "integration-test", "observed", "active"),
            )
            db.execute(
                "INSERT INTO world_facts(session_id, fact_key, fact_value, valid_from, valid_to, source, evidence, status) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                ("integrity-session", "service_state", "degraded", "2026-01-16T00:00:00Z",
                 "2026-01-20T00:00:00Z", "integration-test", "observed", "active"),
            )

        before = self._table_counts()
        audit = world_model.world_model_integrity_audit(
            session_id="integrity-session",
            limit=100,
        )
        after = self._table_counts()

        self.assertEqual(audit["status"], "issues_found")
        self.assertTrue(audit["read_only"])
        conflicts = audit["issues"]["overlapping_conflicting_facts"]
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(conflicts[0]["fact_key"], "service_state")
        self.assertEqual(before, after)

    def test_world_model_rejects_cross_session_entity_references(self):
        foreign = world_model.create_entity(world_model.EntityIn(
            session_id="foreign-session",
            name="Foreign entity",
            entity_type="service",
        ))

        with self.assertRaises(world_model.HTTPException) as raised:
            world_model.add_observation(world_model.ObservationIn(
                session_id="local-session",
                entity_id=foreign["entity_id"],
                content="Should not attach across sessions",
                source="integration-test",
            ))

        self.assertEqual(raised.exception.status_code, 404)
        self.assertEqual(
            world_model.list_observations(session_id="local-session")["count"],
            0,
        )
