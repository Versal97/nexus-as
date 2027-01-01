import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from backend.app import world_model
from backend.app.session_authorization import account_session_auth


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

    def test_status_counts_are_isolated_by_session(self):
        a1 = world_model.create_entity(world_model.EntityIn(
            session_id="session-a", name="A1", entity_type="node",
        ))
        a2 = world_model.create_entity(world_model.EntityIn(
            session_id="session-a", name="A2", entity_type="node",
        ))
        world_model.create_entity(world_model.EntityIn(
            session_id="session-b", name="B1", entity_type="node",
        ))
        world_model.create_relation(world_model.RelationIn(
            session_id="session-a", source_id=a1["entity_id"],
            target_id=a2["entity_id"], relation_type="related_to",
        ))
        world_model.add_observation(world_model.ObservationIn(
            session_id="session-a", entity_id=a1["entity_id"],
            content="Private observation",
        ))
        world_model.add_temporal_fact(world_model.TemporalFactIn(
            session_id="session-a", fact_key="private", fact_value="A",
            valid_from="2026-01-01T00:00:00Z", source="owner",
        ))
        status_a = world_model.world_model_status(session_id="session-a")
        status_b = world_model.world_model_status(session_id="session-b")
        self.assertEqual(status_a["counts"]["entities"], 2)
        self.assertEqual(status_a["counts"]["relations"], 1)
        self.assertEqual(status_a["counts"]["observations"], 1)
        self.assertEqual(status_a["counts"]["temporal_facts"], 1)
        self.assertGreaterEqual(status_a["counts"]["fact_history_entries"], 1)
        self.assertEqual(status_b["counts"]["entities"], 1)
        self.assertEqual(status_b["counts"]["relations"], 0)
        self.assertEqual(status_b["counts"]["observations"], 0)
        self.assertEqual(status_b["counts"]["temporal_facts"], 0)
        self.assertEqual(status_b["counts"]["fact_history_entries"], 0)

    def test_malformed_relation_confidence_is_reported_and_timeline_fails_safe(self):
        with world_model.connect() as db:
            db.execute(
                "INSERT INTO world_relations(session_id,source_id,target_id,relation_type,evidence,confidence) "
                "VALUES(?,?,?,?,?,?)",
                ("session-a", "missing-source", "missing-target", "causes", "corrupt confidence", "not-a-number"),
            )
        audit = world_model.world_model_integrity_audit(session_id="session-a", limit=20)
        self.assertIn(1, audit["issues"]["relations_with_malformed_confidence"])
        self.assertEqual(audit["status"], "issues_found")

        timeline = world_model.world_model_timeline(session_id="session-a", limit=20)
        link = timeline["causal_hypotheses"][0]
        self.assertIsNone(link["confidence"])
        self.assertTrue(link["confidence_data_warning"])

    def test_integrity_audit_detects_session_local_dangling_records_and_time_conflicts(self):
        with world_model.connect() as db:
            db.execute(
                "INSERT INTO world_observations(session_id, entity_id, content, source, evidence) VALUES (?, ?, ?, ?, ?)",
                ("session-a", "missing-entity", "Dangling observation", "test", "observed"),
            )
            db.execute(
                "INSERT INTO world_relations(session_id, source_id, target_id, relation_type, evidence, confidence) VALUES (?, ?, ?, ?, ?, ?)",
                ("session-a", "missing-source", "missing-target", "related_to", "hypothesis", 0.5),
            )
            db.execute(
                "INSERT INTO world_causal_evaluations(session_id, relation_id, outcome, study_design, evidence_summary) VALUES (?, ?, ?, ?, ?)",
                ("session-a", 987654, "inconclusive", "observational", "Legacy orphan evaluation"),
            )
            db.execute(
                "INSERT INTO world_facts(session_id, fact_key, fact_value, valid_from, valid_to, source, evidence, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                ("session-a", "service.invalid", "bad", "2026-02-01T00:00:00Z", "2026-01-01T00:00:00Z", "test", "observed", "active"),
            )
            db.execute(
                "INSERT INTO world_facts(session_id, fact_key, fact_value, valid_from, valid_to, source, evidence, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                ("session-a", "service.state", "degraded", "2026-01-01T00:00:00Z", "2026-03-01T00:00:00Z", "test", "observed", "active"),
            )
            db.execute(
                "INSERT INTO world_facts(session_id, fact_key, fact_value, valid_from, valid_to, source, evidence, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                ("session-a", "service.invalid", "good", "2025-12-01T00:00:00Z", None, "test", "observed", "active"),
            )
            db.execute(
                "INSERT INTO world_facts(session_id, fact_key, fact_value, valid_from, valid_to, source, evidence, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                ("session-a", "service.state", "healthy", "2026-02-01T00:00:00Z", None, "test", "observed", "conflict"),
            )
            db.execute(
                "INSERT INTO world_facts(session_id, fact_key, fact_value, valid_from, source, evidence, status) VALUES (?, ?, ?, ?, ?, ?, ?)",
                ("session-b", "service.state", "foreign", "2026-01-01T00:00:00Z", "test", "observed", "active"),
            )
            db.execute(
                "INSERT INTO world_fact_history(session_id, fact_id, action, snapshot_json) VALUES (?, ?, ?, ?)",
                ("session-a", 987654, "legacy", "{}"),
            )
            db.execute(
                "INSERT INTO world_entities(id, session_id, name, entity_type, properties_json) "
                "VALUES (?, ?, ?, ?, ?)",
                ("bad-properties", "session-a", "Broken entity", "node", "{not-json"),
            )
            db.execute(
                "INSERT INTO world_causal_evaluations(session_id, relation_id, outcome, study_design, evidence_summary, confounders_json) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                ("session-a", 987654, "inconclusive", "observational", "Broken confounders", "{not-json"),
            )
            before = {
                table: db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                for table in (
                    "world_entities", "world_relations", "world_observations",
                    "world_causal_evaluations", "world_facts", "world_fact_history",
                )
            }

        result = world_model.world_model_integrity_audit(session_id="session-a", limit=100)

        with world_model.connect() as db:
            after = {
                table: db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                for table in before
            }
        self.assertEqual(before, after)
        self.assertTrue(result["read_only"])
        self.assertEqual(result["status"], "issues_found")
        self.assertEqual(len(result["issues"]["observations_with_missing_or_foreign_entities"]), 1)
        self.assertEqual(len(result["issues"]["relations_with_missing_or_foreign_entities"]), 1)
        self.assertEqual(len(result["issues"]["causal_evaluations_with_missing_relations"]), 2)
        self.assertEqual(len(result["issues"]["fact_history_with_missing_facts"]), 1)
        self.assertEqual(result["issues"]["entities_with_malformed_properties"], ["bad-properties"])
        self.assertEqual(len(result["issues"]["causal_evaluations_with_malformed_confounders"]), 1)
        self.assertEqual(len(result["issues"]["invalid_fact_intervals"]), 1)
        self.assertEqual(len(result["issues"]["overlapping_conflicting_facts"]), 1)
        self.assertNotIn("secret-from-session-b", str(result))
        self.assertFalse(result["policy"]["automatic_repairs_performed"])

    def test_timeline_route_remains_registered_to_timeline_handler(self):
        routes = {
            route.path: route
            for route in world_model.router.routes
            if getattr(route, "path", None) in {
                "/v1/world-model/timeline",
                "/v1/world-model/integrity-audit",
            }
        }
        self.assertIn("/v1/world-model/timeline", routes)
        self.assertIn("/v1/world-model/integrity-audit", routes)
        self.assertIs(routes["/v1/world-model/timeline"].endpoint, world_model.world_model_timeline)
        self.assertIs(routes["/v1/world-model/integrity-audit"].endpoint, world_model.world_model_integrity_audit_endpoint)

    def test_integrity_audit_route_requires_signed_account_session(self):
        route = next(
            route for route in world_model.router.routes
            if route.path == "/v1/world-model/integrity-audit"
        )
        dependencies = {dependency.call for dependency in route.dependant.dependencies}
        self.assertIn(account_session_auth, dependencies)

    def test_integrity_audit_reports_clean_session_without_cross_session_leakage(self):
        world_model.create_entity(world_model.EntityIn(
            session_id="session-a", name="Local", entity_type="system",
        ))
        world_model.create_entity(world_model.EntityIn(
            session_id="session-b", name="Other", entity_type="system",
        ))
        result = world_model.world_model_integrity_audit(session_id="session-a", limit=100)
        self.assertEqual(result["status"], "no_issues_detected")
        self.assertEqual(result["issue_count"], 0)
        self.assertTrue(result["complete_within_limit"])
        self.assertNotIn("Other", str(result))


    def test_integrity_audit_marks_source_tables_over_limit_as_incomplete(self):
        world_model.create_entity(world_model.EntityIn(
            session_id="session-a", name="First", entity_type="system",
        ))
        world_model.create_entity(world_model.EntityIn(
            session_id="session-a", name="Second", entity_type="system",
        ))

        result = world_model.world_model_integrity_audit(session_id="session-a", limit=1)

        self.assertEqual(result["status"], "incomplete_scan")
        self.assertFalse(result["complete_within_limit"])
        self.assertEqual(result["record_counts"]["world_entities"], 2)
        self.assertEqual(result["record_scan_limit"], 1)

    def test_integrity_audit_keeps_findings_when_source_scan_is_incomplete(self):
        world_model.create_entity(world_model.EntityIn(
            session_id="session-a", name="First", entity_type="system",
        ))
        world_model.create_entity(world_model.EntityIn(
            session_id="session-a", name="Second", entity_type="system",
        ))
        with world_model.connect() as db:
            db.execute(
                "INSERT INTO world_observations(session_id, entity_id, content, source, evidence) VALUES (?, ?, ?, ?, ?)",
                ("session-a", "missing-entity", "Dangling", "test", "observed"),
            )

        result = world_model.world_model_integrity_audit(session_id="session-a", limit=1)

        self.assertEqual(result["status"], "issues_found")
        self.assertFalse(result["complete_within_limit"])
        self.assertEqual(result["issue_count"], 1)

    def test_integrity_audit_marks_fact_scan_at_limit_as_incomplete(self):
        world_model.add_temporal_fact(world_model.TemporalFactIn(
            session_id="session-a", fact_key="bounded.fact", fact_value="one",
            valid_from="2026-01-01T00:00:00Z", source="test", evidence="observed",
        ))
        result = world_model.world_model_integrity_audit(session_id="session-a", limit=1)
        self.assertEqual(result["fact_records_scanned"], 1)
        self.assertEqual(result["fact_scan_limit"], 1)
        self.assertEqual(result["record_counts"]["world_facts"], 1)
        # COUNT(*) proves that exactly one row exists, so LIMIT=1 did not
        # truncate the source table and the scan is complete.
        self.assertTrue(result["complete_within_limit"])
        self.assertEqual(result["status"], "no_issues_detected")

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


    def test_scenario_projection_applies_explicit_rules_without_database_writes(self):
        def table_counts():
            with world_model.connect() as db:
                return {
                    table: db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                    for table in (
                        "world_entities", "world_relations", "world_observations",
                        "world_causal_evaluations", "world_facts", "world_fact_history",
                    )
                }

        before = table_counts()
        body = world_model.ScenarioProjectionIn(
            session_id="session-a",
            initial_state={"load": 4, "capacity": 10, "status": "normal"},
            transitions=[
                world_model.ScenarioTransitionIn(
                    transition_id="increase-load",
                    conditions={"status": "normal"},
                    add_values={"load": 2},
                    note="Explicit load increase supplied by caller.",
                ),
                world_model.ScenarioTransitionIn(
                    transition_id="mark-overload",
                    conditions={"load": 6},
                    set_values={"status": "overloaded"},
                ),
            ],
        )
        result = world_model.world_model_scenario_projection(body)
        after = table_counts()
        self.assertEqual(result["final_state"], {"load": 6.0, "capacity": 10, "status": "overloaded"})
        self.assertEqual(result["counts"]["transitions_applied"], 2)
        self.assertEqual(result["counts"]["transitions_skipped"], 0)
        self.assertTrue(result["read_only"])
        self.assertFalse(result["policy"]["causality_verified"])
        self.assertTrue(result["policy"]["results_are_conditional_on_supplied_rules"])
        self.assertEqual(before, after)

    def test_scenario_projection_skips_transitions_when_conditions_do_not_match(self):
        result = world_model.world_model_scenario_projection(
            world_model.ScenarioProjectionIn(
                session_id="session-a",
                initial_state={"load": 4},
                transitions=[
                    world_model.ScenarioTransitionIn(
                        transition_id="only-if-overloaded",
                        conditions={"load": 10},
                        set_values={"status": "overloaded"},
                    ),
                ],
            )
        )
        self.assertEqual(result["counts"]["transitions_skipped"], 1)
        self.assertEqual(result["final_state"], {"load": 4})
        self.assertEqual(result["trace"][0]["status"], "skipped_condition_not_met")

    def test_scenario_projection_rejects_nested_state_and_invalid_numeric_delta(self):
        with self.assertRaises(HTTPException) as nested:
            world_model.world_model_scenario_projection(
                world_model.ScenarioProjectionIn(
                    session_id="session-a",
                    initial_state={"nested": {"value": 1}},
                    transitions=[world_model.ScenarioTransitionIn(transition_id="noop")],
                )
            )
        self.assertEqual(nested.exception.status_code, 422)
        with self.assertRaises(HTTPException) as delta:
            world_model.world_model_scenario_projection(
                world_model.ScenarioProjectionIn(
                    session_id="session-a",
                    initial_state={"load": "unknown"},
                    transitions=[
                        world_model.ScenarioTransitionIn(
                            transition_id="add-load",
                            add_values={"load": 1},
                        ),
                    ],
                )
            )
        self.assertEqual(delta.exception.status_code, 422)
        with self.assertRaises(HTTPException) as boolean_delta:
            world_model.world_model_scenario_projection(
                world_model.ScenarioProjectionIn(
                    session_id="session-a",
                    initial_state={"load": 1},
                    transitions=[
                        world_model.ScenarioTransitionIn(
                            transition_id="boolean-delta",
                            add_values={"load": True},
                        ),
                    ],
                )
            )
        self.assertEqual(boolean_delta.exception.status_code, 422)

    def test_scenario_projection_route_requires_signed_account_session(self):
        route = next(
            route for route in world_model.router.routes
            if route.path == "/v1/world-model/scenarios/project"
        )
        dependencies = {dependency.call for dependency in route.dependant.dependencies}
        self.assertIn(account_session_auth, dependencies)


if __name__ == "__main__":
    unittest.main()
