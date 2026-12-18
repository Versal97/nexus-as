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


    def test_causal_evaluation_is_append_only_and_session_scoped(self):
        a = world_model.create_entity(world_model.EntityIn(session_id="a", name="A", entity_type="event"))
        b = world_model.create_entity(world_model.EntityIn(session_id="a", name="B", entity_type="event"))
        relation = world_model.create_relation(world_model.RelationIn(
            session_id="a", source_id=a["entity_id"], target_id=b["entity_id"],
            relation_type="causes", evidence="hypothesis",
        ))
        saved = world_model.evaluate_causal_hypothesis(relation["relation_id"], world_model.CausalEvaluationIn(
            session_id="a", outcome="inconclusive", study_design="observational",
            evidence_summary="Временная связь есть, но альтернативы не исключены.",
            confounders_considered=["Сезонность", "Общий внешний фактор"],
        ))
        self.assertTrue(saved["append_only"])
        self.assertFalse(saved["causation_verified"])
        listed = world_model.list_causal_hypothesis_evaluations(
            relation["relation_id"], session_id="a", limit=10,
        )
        self.assertEqual(listed["count"], 1)
        self.assertEqual(listed["items"][0]["confounders_considered"], ["Сезонность", "Общий внешний фактор"])
        with self.assertRaises(HTTPException) as error:
            world_model.list_causal_hypothesis_evaluations(
                relation["relation_id"], session_id="other", limit=10,
            )
        self.assertEqual(error.exception.status_code, 404)

    def test_only_causal_relations_can_be_evaluated(self):
        a = world_model.create_entity(world_model.EntityIn(session_id="a", name="A", entity_type="event"))
        b = world_model.create_entity(world_model.EntityIn(session_id="a", name="B", entity_type="event"))
        relation = world_model.create_relation(world_model.RelationIn(
            session_id="a", source_id=a["entity_id"], target_id=b["entity_id"],
            relation_type="related_to",
        ))
        with self.assertRaises(HTTPException) as error:
            world_model.evaluate_causal_hypothesis(relation["relation_id"], world_model.CausalEvaluationIn(
                session_id="a", outcome="supported",
                evidence_summary="Проверка.",
            ))
        self.assertEqual(error.exception.status_code, 422)

    def test_causal_evaluation_rejects_empty_evidence(self):
        a = world_model.create_entity(world_model.EntityIn(session_id="a", name="A", entity_type="event"))
        b = world_model.create_entity(world_model.EntityIn(session_id="a", name="B", entity_type="event"))
        relation = world_model.create_relation(world_model.RelationIn(
            session_id="a", source_id=a["entity_id"], target_id=b["entity_id"],
            relation_type="causes",
        ))
        with self.assertRaises(HTTPException) as error:
            world_model.evaluate_causal_hypothesis(relation["relation_id"], world_model.CausalEvaluationIn(
                session_id="a", outcome="supported", evidence_summary="   ",
            ))
        self.assertEqual(error.exception.status_code, 422)

    def test_observation_cannot_reference_another_sessions_entity(self):
        a = world_model.create_entity(world_model.EntityIn(session_id="a", name="A", entity_type="node"))
        with self.assertRaises(HTTPException) as error:
            world_model.add_observation(world_model.ObservationIn(
                session_id="b", entity_id=a["entity_id"], content="Observation",
            ))
        self.assertEqual(error.exception.status_code, 404)

    def test_new_fact_conflicts_with_confirmed_fact_without_downgrading_it(self):
        first = world_model.add_temporal_fact(world_model.TemporalFactIn(
            session_id="a", fact_key="preferred_language", fact_value="Russian",
            valid_from="2026-01-01T00:00:00Z", source="owner", evidence="observed",
        ))
        world_model.resolve_temporal_fact(first["fact_id"], world_model.TemporalFactResolutionIn(
            session_id="a", status="confirmed", note="Подтверждено владельцем.",
        ))
        second = world_model.add_temporal_fact(world_model.TemporalFactIn(
            session_id="a", fact_key="preferred_language", fact_value="English",
            valid_from="2026-02-01T00:00:00Z", source="owner", evidence="observed",
        ))
        self.assertEqual(second["status"], "conflict")
        self.assertEqual(second["conflicts_with"], [first["fact_id"]])
        facts = world_model.list_temporal_facts(session_id="a", limit=10)
        by_id = {item["id"]: item for item in facts["items"]}
        self.assertEqual(by_id[first["fact_id"]]["status"], "confirmed")
        self.assertEqual(by_id[second["fact_id"]]["status"], "conflict")
        self.assertTrue(second["requires_human_review"])

    def test_conflicting_fact_cannot_be_confirmed_while_another_value_is_confirmed(self):
        original = world_model.add_temporal_fact(world_model.TemporalFactIn(
            session_id="a", fact_key="preferred_language", fact_value="Russian",
            valid_from="2026-01-01T00:00:00Z", source="owner", evidence="observed",
        ))
        world_model.resolve_temporal_fact(original["fact_id"], world_model.TemporalFactResolutionIn(
            session_id="a", status="confirmed", note="Подтверждено владельцем.",
        ))
        conflicting = world_model.add_temporal_fact(world_model.TemporalFactIn(
            session_id="a", fact_key="preferred_language", fact_value="English",
            valid_from="2026-02-01T00:00:00Z", source="owner", evidence="observed",
        ))
        with self.assertRaises(HTTPException) as error:
            world_model.resolve_temporal_fact(
                conflicting["fact_id"],
                world_model.TemporalFactResolutionIn(
                    session_id="a", status="confirmed",
                    note="Попытка подтвердить противоречие.",
                ),
            )
        self.assertEqual(error.exception.status_code, 409)
        facts = world_model.list_temporal_facts(session_id="a", limit=10)
        by_id = {item["id"]: item for item in facts["items"]}
        self.assertEqual(by_id[original["fact_id"]]["status"], "confirmed")
        self.assertEqual(by_id[conflicting["fact_id"]]["status"], "conflict")

        world_model.resolve_temporal_fact(
            original["fact_id"],
            world_model.TemporalFactResolutionIn(
                session_id="a", status="superseded",
                note="Владелец явно заменил прежнее значение.",
            ),
        )
        resolved = world_model.resolve_temporal_fact(
            conflicting["fact_id"],
            world_model.TemporalFactResolutionIn(
                session_id="a", status="confirmed",
                note="Новое значение подтверждено после разрешения старого.",
            ),
        )
        self.assertEqual(resolved["status"], "confirmed")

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


    def test_causal_review_summarizes_assessments_without_claiming_proof(self):
        source = world_model.create_entity(world_model.EntityIn(
            session_id="session-a", name="Rainfall", entity_type="weather_event",
        ))
        target = world_model.create_entity(world_model.EntityIn(
            session_id="session-a", name="Harvest", entity_type="outcome",
        ))
        relation = world_model.create_relation(world_model.RelationIn(
            session_id="session-a", source_id=source["entity_id"], target_id=target["entity_id"],
            relation_type="causes", evidence="hypothesis", confidence=0.8,
        ))
        world_model.evaluate_causal_hypothesis(relation["relation_id"], world_model.CausalEvaluationIn(
            session_id="session-a", outcome="supported", study_design="interventional",
            evidence_summary="Controlled intervention observed higher yield.",
            confounders_considered=["soil quality"],
        ))
        world_model.evaluate_causal_hypothesis(relation["relation_id"], world_model.CausalEvaluationIn(
            session_id="session-a", outcome="contradicted", study_design="observational",
            evidence_summary="A separate sample did not reproduce the association.",
        ))
        with world_model.connect() as db:
            review = world_model.build_causal_evidence_review(db, "session-a", "Rainfall", limit=6)
            other = world_model.build_causal_evidence_review(db, "session-b", "Rainfall", limit=6)
        self.assertEqual(review["count"], 1)
        item = review["items"][0]
        self.assertEqual(item["assessment"], "mixed_assessments")
        self.assertEqual(item["assessment_counts"]["supported"], 1)
        self.assertEqual(item["assessment_counts"]["contradicted"], 1)
        self.assertEqual(item["study_designs"], ["interventional", "observational"])
        self.assertEqual(item["assessments_with_confounders"], 1)
        self.assertFalse(item["causation_verified"])
        self.assertFalse(review["causation_verified"])
        self.assertEqual(other["count"], 0)

    def test_causal_review_marks_unassessed_hypothesis(self):
        source = world_model.create_entity(world_model.EntityIn(session_id="a", name="Trigger", entity_type="event"))
        target = world_model.create_entity(world_model.EntityIn(session_id="a", name="Outcome", entity_type="event"))
        world_model.create_relation(world_model.RelationIn(
            session_id="a", source_id=source["entity_id"], target_id=target["entity_id"],
            relation_type="triggers", evidence="hypothesis", confidence=0.4,
        ))
        with world_model.connect() as db:
            review = world_model.build_causal_evidence_review(db, "a", "", limit=6)
        self.assertEqual(review["items"][0]["assessment"], "unassessed")
        self.assertEqual(review["items"][0]["assessment_count"], 0)
if __name__ == "__main__":
    unittest.main()
