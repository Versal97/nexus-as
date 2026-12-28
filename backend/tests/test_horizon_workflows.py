import json
import sqlite3
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from backend.app.horizon_workflows import (
    WorkflowCreateIn,
    WorkflowCheckpointIn,
    create_workflow,
    checkpoint_workflow,
    get_workflow,
)


class HorizonWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            CREATE TABLE horizon_workflows (
                id TEXT PRIMARY KEY, session_id TEXT NOT NULL, objective TEXT NOT NULL,
                plan_json TEXT NOT NULL, checkpoints_json TEXT NOT NULL DEFAULT '[]',
                current_stage INTEGER NOT NULL DEFAULT 1, status TEXT NOT NULL DEFAULT 'in_progress',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP, updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE knowledge_research (id INTEGER PRIMARY KEY, session_id TEXT, status TEXT);
            CREATE TABLE mind_forge_items (id INTEGER PRIMARY KEY, session_id TEXT, status TEXT, critique_json TEXT);
            CREATE TABLE evolution_experiments (id TEXT PRIMARY KEY, owner_id TEXT NOT NULL DEFAULT 'legacy', status TEXT, evidence TEXT, metric_value TEXT);
            INSERT INTO knowledge_research(id,session_id,status) VALUES (10,'session-a','pending');
            INSERT INTO mind_forge_items(id,session_id,status,critique_json) VALUES (20,'session-a','pending',NULL);
            INSERT INTO evolution_experiments(id,owner_id,status,evidence,metric_value) VALUES ('exp-a','user:user-a','validated','CI evidence','0.92');
        """)
        self.patch_connect = patch("backend.app.horizon_workflows.connect", return_value=self.db)
        self.patch_connect.start()
        self.addCleanup(self.patch_connect.stop)
        self.addCleanup(self.db.close)
        self.workflow = create_workflow(WorkflowCreateIn(
            session_id="session-a",
            objective="Проверить и улучшить архитектуру VERSAL",
            evidence=["CI"],
            constraints=["не менять production"],
        ))
        self.workflow_id = self.workflow["workflow_id"]

    def checkpoint(self, stage, artifact_id="", decision=None, note="Проверено по сохранённым данным", principal=None):
        if principal is None:
            principal = {"type": "user", "user_id": "user-a"}
        return checkpoint_workflow(self.workflow_id, WorkflowCheckpointIn(
            session_id="session-a", stage=stage, artifact_id=artifact_id,
            decision=decision, note=note,
        ), principal=principal)

    def test_create_persists_plan_and_does_not_execute_providers(self):
        self.assertEqual(self.workflow["current_stage"], 1)
        self.assertEqual(self.workflow["provider_calls"], 0)
        self.assertFalse(self.workflow["production_changes"])
        state = get_workflow(self.workflow_id, "session-a")
        self.assertEqual(state["current_stage"], 1)
        self.assertEqual(state["checkpoints"][0]["artifact_type"], "horizon_plan")

    def test_full_workflow_requires_each_real_artifact_and_human_decision(self):
        self.checkpoint(2, "10")
        self.db.execute("UPDATE knowledge_research SET status='approved' WHERE id=10")
        self.db.commit()
        self.checkpoint(3, "10")
        self.checkpoint(4, "20")
        self.db.execute("UPDATE mind_forge_items SET critique_json=? WHERE id=20", (json.dumps({"verdict":"weak"}),))
        self.db.commit()
        self.checkpoint(5, "20")
        self.checkpoint(6, "exp-a")
        result = self.checkpoint(7, decision="approve", note="Результаты и метрики проверены человеком")
        self.assertEqual(result["status"], "human_approved_candidate")
        self.assertFalse(result["deployment_started"])
        self.assertFalse(result["production_changed"])
        self.assertEqual(len(result["checkpoints"]), 7)

    def test_out_of_order_stage_is_rejected(self):
        with self.assertRaises(HTTPException) as error:
            self.checkpoint(4, "20")
        self.assertEqual(error.exception.status_code, 409)

    def test_unapproved_research_cannot_pass_synthesis_gate(self):
        self.checkpoint(2, "10")
        with self.assertRaises(HTTPException) as error:
            self.checkpoint(3, "10")
        self.assertEqual(error.exception.status_code, 422)

    def test_mind_forge_cannot_pass_critique_without_saved_critique(self):
        self.checkpoint(2, "10")
        self.db.execute("UPDATE knowledge_research SET status='approved' WHERE id=10")
        self.db.commit()
        self.checkpoint(3, "10")
        self.checkpoint(4, "20")
        with self.assertRaises(HTTPException) as error:
            self.checkpoint(5, "20")
        self.assertEqual(error.exception.status_code, 422)

    def test_experiment_requires_validated_status_and_evidence(self):
        self.checkpoint(2, "10")
        self.db.execute("UPDATE knowledge_research SET status='approved' WHERE id=10")
        self.db.commit()
        self.checkpoint(3, "10")
        self.checkpoint(4, "20")
        self.db.execute("UPDATE mind_forge_items SET critique_json='{}' WHERE id=20")
        self.db.commit()
        self.checkpoint(5, "20")
        self.db.execute("UPDATE evolution_experiments SET status='proposed' WHERE id='exp-a'")
        self.db.commit()
        with self.assertRaises(HTTPException) as error:
            self.checkpoint(6, "exp-a")
        self.assertEqual(error.exception.status_code, 422)

    def test_experiment_checkpoint_cannot_use_another_accounts_artifact(self):
        self.db.execute(
            "INSERT INTO evolution_experiments(id,owner_id,status,evidence,metric_value) "
            "VALUES ('exp-b','user:user-b','validated','Private CI evidence','0.99')"
        )
        self.db.commit()
        self.checkpoint(2, "10")
        self.db.execute("UPDATE knowledge_research SET status='approved' WHERE id=10")
        self.db.commit()
        self.checkpoint(3, "10")
        self.checkpoint(4, "20")
        self.db.execute("UPDATE mind_forge_items SET critique_json='{}' WHERE id=20")
        self.db.commit()
        self.checkpoint(5, "20")
        with self.assertRaises(HTTPException) as error:
            self.checkpoint(6, "exp-b", principal={"type": "user", "user_id": "user-a"})
        self.assertEqual(error.exception.status_code, 422)
        accepted = self.checkpoint(6, "exp-a", principal={"type": "user", "user_id": "user-a"})
        self.assertEqual(accepted["completed_stage"], 6)

    def test_workflow_is_session_scoped(self):
        with self.assertRaises(HTTPException) as error:
            get_workflow(self.workflow_id, "another-session")
        self.assertEqual(error.exception.status_code, 404)

    def test_final_decision_requires_human_choice_and_explanation(self):
        self.checkpoint(2, "10")
        self.db.execute("UPDATE knowledge_research SET status='approved' WHERE id=10")
        self.db.commit()
        self.checkpoint(3, "10")
        self.checkpoint(4, "20")
        self.db.execute("UPDATE mind_forge_items SET critique_json='{}' WHERE id=20")
        self.db.commit()
        self.checkpoint(5, "20")
        self.checkpoint(6, "exp-a")
        with self.assertRaises(HTTPException) as error:
            self.checkpoint(7, note="")
        self.assertEqual(error.exception.status_code, 422)



class HorizonWorkflowRouteGuardTests(unittest.TestCase):
    def test_all_session_workflow_routes_use_signed_account_guard(self):
        from backend.app.horizon_workflows import router
        from backend.app.session_authorization import account_session_auth

        for endpoint_name in (
            "create_workflow",
            "list_workflows",
            "get_workflow",
            "checkpoint_workflow",
        ):
            with self.subTest(endpoint=endpoint_name):
                route = next(
                    route
                    for route in router.routes
                    if getattr(route.endpoint, "__name__", None) == endpoint_name
                )
                dependencies = {
                    dependency.call for dependency in route.dependant.dependencies
                }
                self.assertIn(account_session_auth, dependencies)



if __name__ == "__main__":
    unittest.main()
