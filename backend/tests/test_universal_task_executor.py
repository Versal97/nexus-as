import unittest
from unittest.mock import patch

from fastapi import HTTPException

from backend.app.universal_task_executor import (
    MAX_PLAN_STEPS,
    _EXECUTOR_ADAPTERS,
    capability_block_reason,
    executor_manifest,
    execute_registered_step,
)


class UniversalTaskExecutorTests(unittest.TestCase):
    def test_manifest_distinguishes_planner_capabilities_from_executors(self):
        manifest = executor_manifest()
        self.assertEqual(manifest["engine"], "VERSAL UNIVERSAL TASK EXECUTOR")
        self.assertEqual(manifest["max_plan_steps"], MAX_PLAN_STEPS)
        connected = set(manifest["connected_adapters"])
        self.assertEqual(connected, {"conversation", "research", "runtime_inspection", "coding", "mathematical_reasoning"})
        image = next(item for item in manifest["capabilities"] if item["id"] == "images")
        self.assertEqual(image["executor_status"], "planning_only")
        self.assertFalse(image["executable_now"])

    def test_math_executor_is_connected_without_paid_provider(self):
        manifest = executor_manifest()
        self.assertIn("mathematical_reasoning", manifest["connected_adapters"])
        math = next(item for item in manifest["capabilities"] if item["id"] == "mathematical_reasoning")
        self.assertTrue(math["executable_now"])

    def test_confirmation_gate_blocks_even_connected_capability(self):
        reason = capability_block_reason({
            "capability": "research",
            "requires_confirmation": True,
        })
        self.assertIn("подтверждение", reason)

    def test_unknown_or_unimplemented_capability_fails_closed(self):
        reason = capability_block_reason({"capability": "browser_automation"})
        self.assertIsNotNone(reason)
        self.assertIsNotNone(capability_block_reason(None))

    def test_registered_adapter_dispatches_only_after_policy_check(self):
        expected = {
            "task_id": "task-1",
            "run_id": "run-1",
            "step_number": 1,
            "capability": "research",
            "status": "completed",
            "result": "source-backed summary",
        }
        adapter = unittest.mock.Mock(return_value=expected)
        with patch.dict(_EXECUTOR_ADAPTERS, {"research": adapter}):
            result = execute_registered_step(
                step={"capability": "research"},
                task_id="task-1",
                step_number=1,
                session_id="session-1",
            )
        self.assertEqual(result, expected)
        adapter.assert_called_once()

    def test_adapter_result_must_match_requested_capability(self):
        with patch.dict(_EXECUTOR_ADAPTERS, {"research": lambda **kwargs: {
            "capability": "coding", "status": "completed"
        }}):
            with self.assertRaises(HTTPException) as raised:
                execute_registered_step(
                    step={"capability": "research"},
                    task_id="task-1",
                    step_number=1,
                    session_id="session-1",
                )
        self.assertEqual(raised.exception.status_code, 502)

    def test_adapter_result_must_have_terminal_status(self):
        with patch.dict(_EXECUTOR_ADAPTERS, {"research": lambda **kwargs: {
            "capability": "research", "status": "running"
        }}):
            with self.assertRaises(HTTPException) as raised:
                execute_registered_step(
                    step={"capability": "research"},
                    task_id="task-1",
                    step_number=1,
                    session_id="session-1",
                )
        self.assertEqual(raised.exception.status_code, 502)

    def test_safety_policy_is_explicit_and_bounded(self):
        policy = executor_manifest()["execution_policy"]
        self.assertTrue(policy["unsupported_capabilities_fail_closed"])
        self.assertFalse(policy["automatic_retries"])
        self.assertFalse(policy["arbitrary_shell_execution"])
        self.assertFalse(policy["arbitrary_python_execution"])
        self.assertFalse(policy["generated_code_runs_on_api_host"])
        self.assertFalse(policy["unreviewed_production_changes"])
        self.assertFalse(policy["paid_providers_enabled_by_this_module"])


if __name__ == "__main__":
    unittest.main()
