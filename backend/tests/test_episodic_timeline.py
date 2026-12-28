import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from backend.app import world_model


class EpisodicTimelineTests(unittest.TestCase):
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

    def test_timeline_preserves_observations_and_labels_declared_links(self):
        first = world_model.create_entity(world_model.EntityIn(
            session_id="session-a", name="Service", entity_type="system",
        ))
        second = world_model.create_entity(world_model.EntityIn(
            session_id="session-a", name="Database", entity_type="system",
        ))
        world_model.add_observation(world_model.ObservationIn(
            session_id="session-a", entity_id=first["entity_id"],
            content="Service reported a timeout", source="user", evidence="observed",
        ))
        world_model.create_relation(world_model.RelationIn(
            session_id="session-a", source_id=first["entity_id"],
            target_id=second["entity_id"], relation_type="causes",
            evidence="hypothesis", confidence=0.65,
        ))
        world_model.create_relation(world_model.RelationIn(
            session_id="session-a", source_id=first["entity_id"],
            target_id=second["entity_id"], relation_type="contradicts",
            evidence="assumption", confidence=0.4,
        ))
        world_model.add_temporal_fact(world_model.TemporalFactIn(
            session_id="session-a", fact_key="service.status",
            fact_value="degraded", source="monitor", evidence="source_supported",
        ))
        world_model.add_temporal_fact(world_model.TemporalFactIn(
            session_id="session-b", fact_key="service.status",
            fact_value="healthy", source="monitor", evidence="observed",
        ))

        result = world_model.world_model_timeline(session_id="session-a", limit=20)

        self.assertEqual(len(result["events"]), 1)
        self.assertEqual(result["events"][0]["content"], "Service reported a timeout")
        self.assertEqual(result["events"][0]["evidence"], "observed")
        self.assertEqual(len(result["causal_hypotheses"]), 1)
        self.assertEqual(result["causal_hypotheses"][0]["evidence"], "hypothesis")
        self.assertFalse(result["causal_hypotheses"][0]["independently_verified"])
        self.assertEqual(len(result["conflict_links"]), 1)
        self.assertEqual(len(result["temporal_facts"]), 1)
        self.assertEqual(result["temporal_facts"][0]["fact_key"], "service.status")
        self.assertEqual(result["temporal_facts"][0]["fact_value"], "degraded")
        self.assertEqual(result["counts"]["temporal_facts"], 1)
        self.assertGreaterEqual(result["counts"]["fact_history"], 1)
        self.assertEqual(result["fact_history"][0]["action"], "created")
        self.assertFalse(result["interpretation_policy"]["fact_history_is_append_only_audit_context"] is False)
        self.assertFalse(result["interpretation_policy"]["temporal_facts_are_verified_truth"])
        self.assertFalse(result["interpretation_policy"]["causation_inferred_automatically"])
        self.assertFalse(result["interpretation_policy"]["conflicts_resolved_automatically"])

    def test_timeline_is_session_isolated_and_bounded(self):
        world_model.add_observation(world_model.ObservationIn(
            session_id="session-a", content="Private event A",
        ))
        world_model.add_observation(world_model.ObservationIn(
            session_id="session-b", content="Private event B",
        ))

        result = world_model.world_model_timeline(session_id="session-a", limit=1)

        self.assertEqual(len(result["events"]), 1)
        self.assertEqual(result["events"][0]["content"], "Private event A")
        self.assertNotIn("Private event B", str(result))


if __name__ == "__main__":
    unittest.main()
