import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from backend.app import open_ended_intelligence as open_ended
from backend.app.omega_benchmark_runner import (
    SUITE_ID,
    OmegaBenchmarkRunIn,
    run_builtin_contract_suite,
    run_cycle_benchmarks,
)


class OmegaBenchmarkRunnerTests(unittest.TestCase):
    def test_fixed_internal_contract_suite_passes_without_provider_calls(self):
        results = run_builtin_contract_suite()
        self.assertEqual(len(results), 7)
        self.assertTrue(all(item["passed"] for item in results), results)
        self.assertEqual({item["dimension"] for item in results}, {
            "reasoning", "transfer", "calibration", "planning",
            "memory", "tool_reliability", "learning_efficiency",
        })
        self.assertTrue(all(item["score"] == 1.0 for item in results))
        self.assertTrue(all(item["evidence"].startswith(f"{SUITE_ID}:sha256:") for item in results))

    def test_evidence_fingerprints_are_reproducible(self):
        first = run_builtin_contract_suite()
        second = run_builtin_contract_suite()
        self.assertEqual(
            [item["evidence"] for item in first],
            [item["evidence"] for item in second],
        )

    def test_runner_is_a_fixed_allowlist(self):
        import backend.app.omega_benchmark_runner as runner
        self.assertEqual(set(runner._CHECKS), {
            "reasoning", "transfer", "calibration", "planning",
            "memory", "tool_reliability", "learning_efficiency",
        })

    def test_run_persists_results_only_to_the_matching_session_cycle(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = os.path.join(directory, "omega-benchmark.sqlite3")

            def connect_test_db():
                db = sqlite3.connect(database_path, timeout=30)
                db.row_factory = sqlite3.Row
                return db

            with (
                patch("backend.app.open_ended_intelligence.connect", side_effect=connect_test_db),
                patch("backend.app.omega_benchmark_runner.connect", side_effect=connect_test_db),
            ):
                cycle = open_ended.create_open_ended_cycle(
                    open_ended.OpenEndedCycleIn(
                        session_id="owner-a",
                        objective="Проверить локальный OMEGA benchmark",
                    )
                )
                result = run_cycle_benchmarks(OmegaBenchmarkRunIn(
                    session_id="owner-a",
                    cycle_id=cycle["cycle_id"],
                ))

                self.assertEqual(result["execution"], "completed")
                self.assertEqual(result["suite_id"], SUITE_ID)
                self.assertEqual(len(result["results"]), 7)
                self.assertTrue(all(item["passed"] for item in result["results"]))
                self.assertEqual(result["persistence"]["total_recorded_for_cycle"], 7)
                self.assertFalse(result["user_code_executed"])
                self.assertEqual(result["provider_calls"], 0)

                with connect_test_db() as db:
                    row = db.execute(
                        "SELECT session_id, results_json FROM open_ended_intelligence_cycles WHERE id = ?",
                        (cycle["cycle_id"],),
                    ).fetchone()
                self.assertEqual(row["session_id"], "owner-a")
                self.assertEqual(len(__import__("json").loads(row["results_json"])), 7)

                with self.assertRaises(HTTPException) as error:
                    run_cycle_benchmarks(OmegaBenchmarkRunIn(
                        session_id="owner-b",
                        cycle_id=cycle["cycle_id"],
                    ))
                self.assertEqual(error.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()
