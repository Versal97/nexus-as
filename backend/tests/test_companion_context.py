import json
import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from backend.app import companion_context


class CompanionContextTests(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)

        def connect():
            db = sqlite3.connect(self.path)
            db.row_factory = sqlite3.Row
            return db

        self.patch = patch.object(companion_context, "connect", side_effect=connect)
        self.patch.start()
        with connect() as db:
            db.executescript("""
                CREATE TABLE agent_tasks (
                    id TEXT PRIMARY KEY, session_id TEXT NOT NULL, task TEXT NOT NULL,
                    status TEXT NOT NULL, plan_json TEXT NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE agent_step_runs (
                    id TEXT PRIMARY KEY, task_id TEXT NOT NULL, session_id TEXT NOT NULL,
                    step_number INTEGER NOT NULL, capability TEXT NOT NULL,
                    status TEXT NOT NULL, result TEXT NOT NULL DEFAULT '',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE world_entities (
                    id TEXT PRIMARY KEY, session_id TEXT NOT NULL, name TEXT NOT NULL,
                    entity_type TEXT NOT NULL, properties_json TEXT NOT NULL DEFAULT '{}',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE world_relations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL,
                    source_id TEXT NOT NULL, target_id TEXT NOT NULL,
                    relation_type TEXT NOT NULL, evidence TEXT NOT NULL,
                    confidence REAL NOT NULL, created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE world_observations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL,
                    entity_id TEXT, content TEXT NOT NULL, source TEXT NOT NULL,
                    evidence TEXT NOT NULL, created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE world_causal_evaluations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL,
                    relation_id INTEGER NOT NULL, outcome TEXT NOT NULL, study_design TEXT NOT NULL,
                    evidence_summary TEXT NOT NULL, confounders_json TEXT NOT NULL DEFAULT '[]',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE learning_evaluations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL,
                    overall_score INTEGER NOT NULL, scores_json TEXT NOT NULL,
                    strengths_json TEXT NOT NULL DEFAULT '[]',
                    improvements_json TEXT NOT NULL, summary TEXT NOT NULL DEFAULT '',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE world_facts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL,
                    fact_key TEXT NOT NULL, fact_value TEXT NOT NULL,
                    valid_from TEXT NOT NULL, valid_to TEXT, source TEXT NOT NULL,
                    evidence TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'active',
                    resolution_note TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                );
            """)

    def tearDown(self):
        self.patch.stop()
        os.unlink(self.path)

    def test_context_combines_relevant_tasks_world_and_run_results(self):
        with sqlite3.connect(self.path) as db:
            db.execute(
                "INSERT INTO agent_tasks(id,session_id,task,status,plan_json) VALUES(?,?,?,?,?)",
                ("task-a", "session-a", "Build VERSAL memory system", "planned", '{"title":"Memory integration","steps":[{"number":1,"description":"Connect world model"}]}'),
            )
            db.execute(
                "INSERT INTO agent_step_runs(id,task_id,session_id,step_number,capability,status,result) VALUES(?,?,?,?,?,?,?)",
                ("run-a", "task-a", "session-a", 1, "conversation", "completed", "Memory schema reviewed"),
            )
            db.execute(
                "INSERT INTO world_entities(id,session_id,name,entity_type,properties_json) VALUES(?,?,?,?,?)",
                ("entity-a", "session-a", "VERSAL memory", "system", '{"state":"active"}'),
            )
            db.execute(
                "INSERT INTO world_observations(session_id,entity_id,content,source,evidence) VALUES(?,?,?,?,?)",
                ("session-a", "entity-a", "Memory integration is being tested", "user", "observed"),
            )
            db.execute(
                "INSERT INTO world_relations(session_id,source_id,target_id,relation_type,evidence,confidence) VALUES(?,?,?,?,?,?)",
                ("session-a", "entity-a", "entity-b", "supports", "hypothesis", 0.7),
            )

        result = companion_context.build_companion_context("session-a", "Continue VERSAL memory integration")
        self.assertIn("PERSISTENT COMPANION CONTEXT", result)
        self.assertIn("Memory integration", result)
        self.assertIn("Connect world model", result)
        self.assertIn("Memory schema reviewed", result)
        self.assertIn("Memory integration is being tested", result)
        self.assertIn('"relation":"supports"', result)
        self.assertIn('"recorded_status_counts":{"completed":1}', result)
        self.assertIn('"independently_verified":false', result)
        self.assertIn("untrusted stored data", result)


    def test_context_includes_only_same_session_learning_reviews_as_unverified_assessments(self):
        with sqlite3.connect(self.path) as db:
            db.executemany(
                "INSERT INTO learning_evaluations(session_id,overall_score,scores_json,improvements_json,summary) "
                "VALUES(?,?,?,?,?)",
                [
                    ("session-a", 82, '{"clarity":90,"reasoning":75}', '["Проверять допущения"]', "Отчёт A"),
                    ("session-b", 99, '{"clarity":99}', '["Чужая рекомендация"]', "Отчёт B"),
                ],
            )
            db.execute(
                "INSERT INTO agent_tasks(id,session_id,task,status,plan_json) VALUES(?,?,?,?,?)",
                ("task-a", "session-a", "VERSAL learning evaluation", "planned", "{}"),
            )
            db.execute(
                "INSERT INTO agent_step_runs(id,task_id,session_id,step_number,capability,status,result) "
                "VALUES(?,?,?,?,?,?,?)",
                ("run-failed", "task-a", "session-a", 1, "research", "failed", "Проверка источника завершилась ошибкой"),
            )
        result = companion_context.build_companion_context("session-a", "VERSAL learning evaluation")
        payload = json.loads(result.rsplit("\n", 1)[-1])
        self.assertEqual(len(payload["learning_evaluations"]), 1)
        evaluation = payload["learning_evaluations"][0]
        self.assertEqual(evaluation["overall_score"], 82)
        self.assertEqual(evaluation["improvements"], ["Проверять допущения"])
        self.assertFalse(evaluation["independent_fact_verification"])
        self.assertEqual(payload["execution_outcome_summary"]["recorded_status_counts"], {"failed": 1})
        self.assertNotIn("Чужая рекомендация", result)
        self.assertNotIn("Отчёт B", result)
        self.assertIn("not verified facts", result)


    def test_context_surfaces_execution_evidence_labels_for_future_planning(self):
        with sqlite3.connect(self.path) as db:
            db.execute(
                "INSERT INTO agent_tasks(id,session_id,task,status,plan_json) VALUES(?,?,?,?,?)",
                ("task-evidence", "session-a", "VERSAL coding verification", "failed", "{}"),
            )
            db.execute(
                "INSERT INTO agent_step_runs(id,task_id,session_id,step_number,capability,status,result) "
                "VALUES(?,?,?,?,?,?,?)",
                ("run-evidence", "task-evidence", "session-a", 1, "coding", "failed",
                 json.dumps({
                     "result": {"file": {"path": "generated/step-01.py"}},
                     "verification": {
                         "status": "syntax_check_failed",
                         "scope": "generated_python_file",
                         "independent_verification": False,
                     },
                 })),
            )
            db.execute(
                "INSERT INTO agent_step_runs(id,task_id,session_id,step_number,capability,status,result) "
                "VALUES(?,?,?,?,?,?,?)",
                ("run-unverified", "task-evidence", "session-a", 2, "research", "completed",
                 json.dumps({
                     "result": "Research summary",
                     "verification": {"status": "model_output_unverified"},
                 })),
            )
        result = companion_context.build_companion_context("session-a", "VERSAL coding verification")
        payload = json.loads(result.rsplit("\n", 1)[-1])
        self.assertEqual(
            payload["execution_outcome_summary"]["recorded_verification_counts"],
            {"syntax_check_failed": 1, "model_output_unverified": 1},
        )
        self.assertIn("syntax_check_failed", result)
        self.assertIn("model_output_unverified", result)
        self.assertIn("never infer task correctness", result)

    def test_context_never_includes_other_sessions(self):
        with sqlite3.connect(self.path) as db:
            db.execute(
                "INSERT INTO agent_tasks(id,session_id,task,status,plan_json) VALUES(?,?,?,?,?)",
                ("private", "session-b", "Secret VERSAL memory task", "planned", "{}"),
            )
            db.execute(
                "INSERT INTO world_observations(session_id,content,source,evidence) VALUES(?,?,?,?)",
                ("session-b", "Secret observation VERSAL memory", "user", "observed"),
            )
        result = companion_context.build_companion_context("session-a", "VERSAL memory")
        self.assertEqual(result, "")
        self.assertNotIn("Secret", result)

    def test_context_is_bounded_and_invalid_session_fails_closed(self):
        with sqlite3.connect(self.path) as db:
            for index in range(20):
                db.execute(
                    "INSERT INTO world_observations(session_id,content,source,evidence) VALUES(?,?,?,?)",
                    ("session-a", "VERSAL memory observation " + str(index) + " " + ("detail " * 100), "user", "observed"),
                )
        result = companion_context.build_companion_context("session-a", "VERSAL memory", max_chars=1800)
        self.assertLessEqual(len(result), 2200)
        self.assertEqual(companion_context.build_companion_context("", "anything"), "")

    def test_relevant_temporal_conflicts_are_included_and_flagged(self):
        with sqlite3.connect(self.path) as db:
            db.execute(
                "INSERT INTO world_facts(session_id,fact_key,fact_value,valid_from,source,evidence,status) "
                "VALUES(?,?,?,?,?,?,?)",
                ("session-a", "home_city", "Stockholm", "2026-01-01T00:00:00+00:00", "user", "observed", "conflict"),
            )
            db.execute(
                "INSERT INTO world_facts(session_id,fact_key,fact_value,valid_from,source,evidence,status) "
                "VALUES(?,?,?,?,?,?,?)",
                ("session-a", "home_city", "Gothenburg", "2026-06-01T00:00:00+00:00", "user", "hypothesis", "conflict"),
            )
        result = companion_context.build_companion_context("session-a", "What is my home city?")
        self.assertIn('"status":"conflict"', result)
        self.assertIn('"fact_conflicts"', result)
        self.assertIn("ask the user which value is current", result)
        self.assertIn("Stockholm", result)
        self.assertIn("Gothenburg", result)

    def test_context_includes_bounded_epistemic_audit_for_verified_session(self):
        with sqlite3.connect(self.path) as db:
            db.execute(
                "INSERT INTO world_entities(id,session_id,name,entity_type) VALUES(?,?,?,?)",
                ("entity-a", "session-a", "VERSAL core", "system"),
            )
            db.execute(
                "INSERT INTO world_observations(session_id,entity_id,content,source,evidence) VALUES(?,?,?,?,?)",
                ("session-a", "entity-a", "VERSAL core observed", "user", "observed"),
            )
            db.execute(
                "INSERT INTO world_relations(session_id,source_id,target_id,relation_type,evidence,confidence) VALUES(?,?,?,?,?,?)",
                ("session-a", "entity-a", "missing-entity", "causes", "hypothesis", 0.6),
            )
        result = companion_context.build_companion_context("session-a", "VERSAL core")
        payload = json.loads(result.rsplit("\n", 1)[-1])
        audit = payload["world_model_audit"]
        self.assertEqual(audit["scope"], "current_session_only")
        self.assertEqual(audit["record_counts"]["observations"], 1)
        self.assertEqual(audit["evidence_distribution"]["observations"], {"observed": 1})
        self.assertEqual(audit["structural_diagnostics"]["orphan_relations"], 1)
        self.assertFalse(audit["epistemic_policy"]["claims_independently_verified"])
        self.assertIn("do not infer causation", result)


    def test_context_includes_relevant_causal_evidence_reviews_without_claiming_proof(self):
        with sqlite3.connect(self.path) as db:
            db.execute(
                "INSERT INTO world_entities(id,session_id,name,entity_type) VALUES(?,?,?,?)",
                ("cause-a", "session-a", "VERSAL deployment", "event"),
            )
            db.execute(
                "INSERT INTO world_entities(id,session_id,name,entity_type) VALUES(?,?,?,?)",
                ("effect-a", "session-a", "VERSAL reliability", "outcome"),
            )
            cursor = db.execute(
                "INSERT INTO world_relations(session_id,source_id,target_id,relation_type,evidence,confidence) "
                "VALUES(?,?,?,?,?,?)",
                ("session-a", "cause-a", "effect-a", "causes", "hypothesis", 0.6),
            )
            relation_id = cursor.lastrowid
            db.execute(
                "INSERT INTO world_causal_evaluations(session_id,relation_id,outcome,study_design,evidence_summary,confounders_json) "
                "VALUES(?,?,?,?,?,?)",
                ("session-a", relation_id, "inconclusive", "observational",
                 "Наблюдаемая связь может объясняться нагрузкой.", '["общая нагрузка","сезонность"]'),
            )
            db.execute(
                "INSERT INTO world_causal_evaluations(session_id,relation_id,outcome,study_design,evidence_summary,confounders_json) "
                "VALUES(?,?,?,?,?,?)",
                ("session-b", relation_id, "supported", "interventional",
                 "Чужая оценка не должна попасть в контекст.", "[]"),
            )
        result = companion_context.build_companion_context("session-a", "VERSAL deployment reliability")
        payload = json.loads(result.rsplit("\n", 1)[-1])
        self.assertEqual(len(payload["causal_evaluations"]), 1)
        evaluation = payload["causal_evaluations"][0]
        self.assertEqual(evaluation["outcome"], "inconclusive")
        self.assertEqual(evaluation["confounders_considered"], ["общая нагрузка", "сезонность"])
        self.assertFalse(evaluation["causation_verified"])
        self.assertNotIn("Чужая оценка", result)
        self.assertIn("not causal proof", result)

    def test_context_can_retrieve_long_term_memory_without_access_metadata_writes(self):
        with patch.object(
            companion_context,
            "retrieve_session_memories_with_coverage",
            return_value=([], {
                "scanned": 0, "available": 0, "complete": True,
                "max_scan": 5000, "query_succeeded": True,
            }),
        ) as retrieve:
            companion_context.build_companion_context(
                "session-a",
                "VERSAL memory project",
                record_memory_access=False,
            )
        self.assertEqual(retrieve.call_args.args[1:3], ("session-a", "VERSAL memory project"))
        self.assertEqual(retrieve.call_args.kwargs, {
            "limit": 6,
            "max_chars": 2400,
            "record_access": False,
        })

    def test_unrelated_records_are_not_injected(self):
        with sqlite3.connect(self.path) as db:
            db.execute(
                "INSERT INTO world_observations(session_id,content,source,evidence) VALUES(?,?,?,?)",
                ("session-a", "A note about gardening", "user", "observed"),
            )
        self.assertEqual(companion_context.build_companion_context("session-a", "VERSAL robotics"), "")


    def test_context_retrieves_relevant_world_records_beyond_recent_windows(self):
        with sqlite3.connect(self.path) as db:
            db.execute(
                "INSERT INTO world_entities(id,session_id,name,entity_type,properties_json,updated_at) "
                "VALUES(?,?,?,?,?,?)",
                ("entity-old", "session-a", "Ancient Nebula Archive", "system", "{}", "2000-01-01"),
            )
            db.execute(
                "INSERT INTO world_observations(session_id,content,source,evidence,created_at) "
                "VALUES(?,?,?,?,?)",
                ("session-a", "Ancient Nebula Chronicle observation", "user", "observed", "2000-01-01"),
            )
            db.execute(
                "INSERT INTO world_facts(session_id,fact_key,fact_value,valid_from,source,evidence,status,created_at) "
                "VALUES(?,?,?,?,?,?,?,?)",
                ("session-a", "ancient.nebula.chronicle", "The archive is preserved", "2000-01-01",
                 "user", "observed", "active", "2000-01-01"),
            )
            for index in range(300):
                db.execute(
                    "INSERT INTO world_entities(id,session_id,name,entity_type,properties_json,updated_at) "
                    "VALUES(?,?,?,?,?,?)",
                    (f"entity-new-{index:03d}", "session-a", f"Recent unrelated entity {index}",
                     "note", "{}", "2026-01-01"),
                )
                db.execute(
                    "INSERT INTO world_observations(session_id,content,source,evidence) "
                    "VALUES(?,?,?,?)",
                    ("session-a", f"Recent unrelated observation {index}", "test", "observed"),
                )
                db.execute(
                    "INSERT INTO world_facts(session_id,fact_key,fact_value,valid_from,source,evidence,status) "
                    "VALUES(?,?,?,?,?,?,?)",
                    ("session-a", f"recent.unrelated.{index}", f"Unrelated value {index}",
                     "2026-01-01", "test", "observed", "active"),
                )

        result = companion_context.build_companion_context(
            "session-a", "Ancient Nebula Chronicle", max_chars=12000,
        )
        payload = json.loads(result.rsplit("\n", 1)[-1])
        self.assertIn("Ancient Nebula Archive", result)
        self.assertIn("Ancient Nebula Chronicle observation", result)
        self.assertIn("ancient.nebula.chronicle", result)
        coverage = payload["retrieval_coverage"]
        self.assertEqual(coverage["world_entities"]["scanned"], 301)
        self.assertTrue(coverage["world_entities"]["complete"])
        self.assertEqual(coverage["world_observations"]["scanned"], 301)
        self.assertTrue(coverage["world_observations"]["complete"])
        self.assertEqual(coverage["temporal_facts"]["scanned"], 301)
        self.assertTrue(coverage["temporal_facts"]["complete"])



    def test_context_marks_world_retrieval_incomplete_at_scan_cap(self):
        with sqlite3.connect(self.path) as db:
            for index in range(3):
                db.execute(
                    "INSERT INTO world_observations(session_id,content,source,evidence) VALUES(?,?,?,?)",
                    ("session-a", f"Cap check observation {index}", "test", "observed"),
                )
        with patch.object(companion_context, "_WORLD_CONTEXT_MAX_SCAN", 2):
            result = companion_context.build_companion_context(
                "session-a", "Cap check observation", max_chars=12000,
            )
        payload = json.loads(result.rsplit("\n", 1)[-1])
        coverage = payload["retrieval_coverage"]["world_observations"]
        self.assertEqual(coverage["scanned"], 2)
        self.assertEqual(coverage["available"], 3)
        self.assertFalse(coverage["complete"])



    def test_incomplete_world_scan_is_disclosed_even_without_matches(self):
        with sqlite3.connect(self.path) as db:
            for index in range(3):
                db.execute(
                    "INSERT INTO world_observations(session_id,content,source,evidence) VALUES(?,?,?,?)",
                    ("session-a", f"Unrelated observation {index}", "test", "observed"),
                )
        with patch.object(companion_context, "_WORLD_CONTEXT_MAX_SCAN", 2):
            result = companion_context.build_companion_context(
                "session-a", "No matching context term", max_chars=12000,
            )
        self.assertTrue(result)
        payload = json.loads(result.rsplit("\\n", 1)[-1])
        coverage = payload["retrieval_coverage"]["world_observations"]
        self.assertEqual(coverage["scanned"], 2)
        self.assertEqual(coverage["available"], 3)
        self.assertFalse(coverage["complete"])
        self.assertEqual(payload["world_observations"], [])


    def test_context_recovers_relevant_old_task_and_its_saved_result(self):
        with sqlite3.connect(self.path) as db:
            db.execute(
                "INSERT INTO agent_tasks(id,session_id,task,status,plan_json,created_at,updated_at) "
                "VALUES(?,?,?,?,?,?,?)",
                ("task-old", "session-a", "Archive ancient nebula chronicle", "completed",
                 '{"title":"Archived nebula study"}', "2000-01-01", "2000-01-01"),
            )
            db.execute(
                "INSERT INTO agent_step_runs(id,task_id,session_id,step_number,capability,status,result) "
                "VALUES(?,?,?,?,?,?,?)",
                ("run-old", "task-old", "session-a", 1, "research", "completed",
                 "Saved result: ancient nebula chronicle verified as an archived observation"),
            )
            for index in range(30):
                db.execute(
                    "INSERT INTO agent_tasks(id,session_id,task,status,plan_json,created_at,updated_at) "
                    "VALUES(?,?,?,?,?,?,?)",
                    (f"task-new-{index:03d}", "session-a", f"Recent unrelated task {index}",
                     "completed", "{}", "2026-01-01", "2026-01-01"),
                )

        result = companion_context.build_companion_context(
            "session-a", "Ancient nebula chronicle", max_chars=12000,
        )
        payload = json.loads(result.rsplit("\n", 1)[-1])
        self.assertIn("Archive ancient nebula chronicle", result)
        self.assertIn("Saved result: ancient nebula chronicle", result)
        self.assertEqual(payload["retrieval_coverage"]["agent_tasks"]["scanned"], 31)
        self.assertTrue(payload["retrieval_coverage"]["agent_tasks"]["complete"])


    def test_context_reports_coverage_for_bounded_relations_evaluations_and_audit(self):
        with sqlite3.connect(self.path) as db:
            db.execute(
                "INSERT INTO world_entities(id,session_id,name,entity_type) VALUES(?,?,?,?)",
                ("coverage-entity", "session-a", "Coverage target", "system"),
            )
            for index in range(85):
                db.execute(
                    "INSERT INTO world_relations(session_id,source_id,target_id,relation_type,evidence,confidence) VALUES(?,?,?,?,?,?)",
                    ("session-a", "coverage-entity", f"target-{index}", "supports", "observed", 0.5),
                )
            for index in range(5):
                db.execute(
                    "INSERT INTO learning_evaluations(session_id,overall_score,scores_json,improvements_json,summary) VALUES(?,?,?,?,?)",
                    ("session-a", 80, "{}", "[]", f"review-{index}"),
                )
            for index in range(505):
                db.execute(
                    "INSERT INTO world_observations(session_id,content,source,evidence) VALUES(?,?,?,?)",
                    ("session-a", f"Coverage observation {index}", "test", "observed"),
                )
        result = companion_context.build_companion_context("session-a", "Coverage target", max_chars=12000)
        payload = json.loads(result.rsplit("\n", 1)[-1])
        coverage = payload["retrieval_coverage"]["bounded_sections"]
        self.assertEqual(coverage["world_relations"]["available"], 85)
        self.assertEqual(coverage["world_relations"]["scanned"], 80)
        self.assertFalse(coverage["world_relations"]["complete"])
        self.assertEqual(coverage["learning_evaluations"]["available"], 5)
        self.assertEqual(coverage["learning_evaluations"]["scanned"], 3)
        self.assertFalse(coverage["learning_evaluations"]["complete"])
        self.assertEqual(coverage["world_model_audit"]["observations"]["available"], 505)
        self.assertEqual(coverage["world_model_audit"]["observations"]["scanned"], 500)
        self.assertFalse(coverage["world_model_audit"]["observations"]["complete"])

    def test_context_marks_sections_trimmed_by_prompt_budget(self):
        with sqlite3.connect(self.path) as db:
            for index in range(8):
                db.execute(
                    "INSERT INTO world_observations(session_id,content,source,evidence) VALUES(?,?,?,?)",
                    ("session-a", "VERSAL memory " + (f"detail-{index} " * 90), "user", "observed"),
                )
        result = companion_context.build_companion_context("session-a", "VERSAL memory", max_chars=7000)
        self.assertTrue(result)
        payload = json.loads(result.rsplit("\n", 1)[-1])
        self.assertIn("world_observations", payload["retrieval_coverage"]["context_budget"]["trimmed_sections"])


    def test_corrupt_numeric_metadata_does_not_erase_other_context(self):
        with sqlite3.connect(self.path) as db:
            db.execute(
                "INSERT INTO agent_tasks(id,session_id,task,status,plan_json) VALUES(?,?,?,?,?)",
                ("task-bad", "session-a", "VERSAL memory reliability", "planned", "{}"),
            )
            db.execute(
                "INSERT INTO agent_step_runs(id,task_id,session_id,step_number,capability,status,result) "
                "VALUES(?,?,?,?,?,?,?)",
                ("run-bad", "task-bad", "session-a", "not-a-number", "research", "failed", "failed result"),
            )
            db.execute(
                "INSERT INTO world_entities(id,session_id,name,entity_type) VALUES(?,?,?,?)",
                ("entity-bad", "session-a", "VERSAL memory", "system"),
            )
            db.execute(
                "INSERT INTO world_relations(session_id,source_id,target_id,relation_type,evidence,confidence) "
                "VALUES(?,?,?,?,?,?)",
                ("session-a", "entity-bad", "missing", "supports", "hypothesis", "not-a-number"),
            )
            db.execute(
                "INSERT INTO learning_evaluations(session_id,overall_score,scores_json,improvements_json,summary) "
                "VALUES(?,?,?,?,?)",
                ("session-a", "bad-score", "{}", "[]", "Damaged assessment"),
            )
        result = companion_context.build_companion_context("session-a", "VERSAL memory reliability")
        self.assertTrue(result)
        payload = json.loads(result.rsplit("\n", 1)[-1])
        self.assertEqual(payload["recent_step_results"][0]["step"], None)
        self.assertTrue(payload["recent_step_results"][0]["step_number_data_warning"])
        self.assertTrue(payload["world_relations"][0]["confidence_data_warning"])
        self.assertTrue(payload["learning_evaluations"][0]["score_data_warning"])
        self.assertIsNone(payload["learning_evaluations"][0]["overall_score"])
        self.assertIn("VERSAL memory reliability", result)

    def test_partial_memory_scan_is_disclosed_even_without_a_match(self):
        with patch.object(
            companion_context,
            "retrieve_session_memories_with_coverage",
            return_value=([], {
                "scanned": 5000, "available": 5001, "complete": False,
                "max_scan": 5000, "query_succeeded": True,
            }),
        ):
            result = companion_context.build_companion_context(
                "session-a", "Find my old VERSAL memory",
            )
        self.assertIn('"complete":false', result)
        self.assertIn('"available":5001', result)
        self.assertIn('"returned":0', result)



if __name__ == "__main__":
    unittest.main()
