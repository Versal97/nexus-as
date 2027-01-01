import threading
import unittest
from unittest.mock import patch

from backend.app import versal_ai6


class ParallelAI6AdapterTests(unittest.TestCase):
    def test_independent_adapters_run_concurrently_and_keep_stable_order(self):
        barrier = threading.Barrier(2)
        worker_names = []
        lock = threading.Lock()

        def fake_single(body, *, include_plan=True):
            field = (
                "collective_review"
                if body.collective_review is not None
                else "creativity"
            )
            with lock:
                worker_names.append(threading.current_thread().name)
            barrier.wait(timeout=3)
            return {
                "checks": [{
                    "adapter_id": field,
                    "status": "completed",
                    "module": "test",
                }]
            }

        body = versal_ai6.AI6AssessmentIn(
            task="Проверить параллельный запуск локальных адаптеров",
            collective_review=versal_ai6.AI6CollectiveReviewIn(),
            creativity=versal_ai6.AI6CreativityIn(count=1, seed=7),
        )
        with patch.object(
            versal_ai6,
            "_build_ai6_assessment_single",
            side_effect=fake_single,
        ):
            result = versal_ai6.build_ai6_assessment(body)

        self.assertEqual(
            [item["adapter_id"] for item in result["checks"]],
            ["collective_review", "creativity"],
        )
        self.assertEqual(len(set(worker_names)), 2)
        self.assertTrue(all(name.startswith("versal-ai6-adapter") for name in worker_names))
        self.assertTrue(result["execution"]["parallel_adapter_execution"])
        self.assertEqual(result["execution"]["parallel_adapter_groups"], 2)
        self.assertEqual(result["execution"]["parallel_adapter_workers"], 2)
        self.assertTrue(result["parallel_execution"]["independent_adapter_groups"])
        self.assertFalse(result["parallel_execution"]["independent_ai_agents_launched"])
        self.assertEqual(result["parallel_execution"]["provider_calls"], 0)

    def test_one_adapter_failure_preserves_successful_peer_result(self):
        def fake_single(body, *, include_plan=True):
            if body.collective_review is not None:
                raise RuntimeError("simulated_adapter_failure")
            return {
                "checks": [{
                    "adapter_id": "creative_exploration_batch",
                    "status": "completed",
                    "module": "test",
                }]
            }

        body = versal_ai6.AI6AssessmentIn(
            task="Проверить частичный отказ адаптеров",
            collective_review=versal_ai6.AI6CollectiveReviewIn(),
            creativity=versal_ai6.AI6CreativityIn(count=1, seed=7),
        )
        with patch.object(
            versal_ai6,
            "_build_ai6_assessment_single",
            side_effect=fake_single,
        ):
            result = versal_ai6.build_ai6_assessment(body)

        self.assertEqual(len(result["checks"]), 2)
        failed, successful = result["checks"]
        self.assertEqual(failed["adapter_id"], "adapter_execution_failure")
        self.assertEqual(failed["adapter_field"], "collective_review")
        self.assertEqual(failed["status"], "failed")
        self.assertEqual(failed["error"], "RuntimeError")
        self.assertEqual(successful["adapter_id"], "creative_exploration_batch")
        self.assertEqual(successful["status"], "completed")
        self.assertEqual(result["execution"]["provider_calls"], 0)
        self.assertFalse(result["execution"]["external_actions"])
        self.assertFalse(result["execution"]["memory_write"])

    def test_single_adapter_uses_one_worker_without_claiming_parallelism(self):
        body = versal_ai6.AI6AssessmentIn(
            task="Проверить одиночный адаптер",
            collective_review=versal_ai6.AI6CollectiveReviewIn(),
        )
        result = versal_ai6.build_ai6_assessment(body)
        self.assertFalse(result["execution"]["parallel_adapter_execution"])
        self.assertEqual(result["execution"]["parallel_adapter_groups"], 1)
        self.assertEqual(result["execution"]["parallel_adapter_workers"], 1)
        self.assertFalse(result["parallel_execution"]["independent_ai_agents_launched"])


if __name__ == "__main__":
    unittest.main()
