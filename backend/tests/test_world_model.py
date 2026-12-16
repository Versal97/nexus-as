import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from backend.app import world_model


class PersistentWorldModelTests(unittest.TestCase):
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

    def test_entities_are_persisted_and_session_scoped(self):
        created = world_model.create_entity(world_model.EntityIn(
            session_id="session-a", name="Earth", entity_type="planet",
            properties={"population": 8000000000},
        ))
        own = world_model.list_entities(session_id="session-a", limit=100)
        other = world_model.list_entities(session_id="session-b", limit=100)
        self.assertEqual(created["entity_id"], own["items"][0]["id"])
        self.assertEqual(own["items"][0]["properties"]["population"], 8000000000)
        self.assertEqual(other["count"], 0)

    def test_relation_requires_both_entities_in_same_session(self):
        a = world_model.create_entity(world_model.EntityIn(session_id="a", name="A", entity_type="node"))
        with self.assertRaises(HTTPException) as error:
            world_model.create_relation(world_model.RelationIn(
                session_id="a", source_id=a["entity_id"], target_id="missing",
                relation_type="connected_to",
            ))
        self.assertEqual(error.exception.status_code, 404)

    def test_relation_persists_evidence_and_confidence(self):
        a = world_model.create_entity(world_model.EntityIn(session_id="a", name="A", entity_type="node"))
        b = world_model.create_entity(world_model.EntityIn(session_id="a", name="B", entity_type="node"))
        world_model.create_relation(world_model.RelationIn(
            session_id="a", source_id=a["entity_id"], target_id=b["entity_id"],
            relation_type="causes", evidence="hypothesis", confidence=0.7,
        ))
        rows = world_model.list_relations(session_id="a", limit=200)
        self.assertEqual(rows["items"][0]["evidence"], "hypothesis")
        self.assertEqual(rows["items"][0]["confidence"], 0.7)

    def test_observation_cannot_reference_another_sessions_entity(self):
        a = world_model.create_entity(world_model.EntityIn(session_id="a", name="A", entity_type="node"))
        with self.assertRaises(HTTPException) as error:
            world_model.add_observation(world_model.ObservationIn(
                session_id="b", entity_id=a["entity_id"], content="Observation",
            ))
        self.assertEqual(error.exception.status_code, 404)

    def test_invalid_non_json_properties_are_rejected(self):
        with self.assertRaises(HTTPException) as error:
            world_model._json_properties({"not_json": object()})
        self.assertEqual(error.exception.status_code, 422)

    def test_duplicate_entity_id_is_conflict(self):
        world_model.create_entity(world_model.EntityIn(
            session_id="a", entity_id="fixed", name="A", entity_type="node",
        ))
        with self.assertRaises(HTTPException) as error:
            world_model.create_entity(world_model.EntityIn(
                session_id="a", entity_id="fixed", name="B", entity_type="node",
            ))
        self.assertEqual(error.exception.status_code, 409)


if __name__ == "__main__":
    unittest.main()
