import sqlite3
import unittest
from unittest.mock import patch

from backend.app import main


class RecursiveEvolutionReportScopeTests(unittest.TestCase):
    def test_recursive_report_reads_only_authenticated_owner_experiments(self):
        connection = sqlite3.connect(":memory:")
        connection.row_factory = sqlite3.Row
        user_a = {"type": "user", "user_id": "account-a"}
        user_b = {"type": "user", "user_id": "account-b"}
        evidence = {
            "account-a": [{"name": "A private experiment"}],
            "account-b": [{"name": "B private experiment"}],
        }

        def owner_evidence(principal, limit):
            self.assertEqual(limit, 50)
            return evidence[principal["user_id"]]

        with (
            patch.object(main, "fetch_ci_status", return_value={}),
            patch.object(main, "build_capability_registry", return_value={}),
            patch.object(main, "_evolution_inventory", return_value={}),
            patch.object(main, "list_experiment_evidence", side_effect=owner_evidence) as read_evidence,
            patch.object(
                main,
                "build_recursive_evolution_report",
                side_effect=lambda registry, inventory, experiments, benchmarks: {
                    "experiments": experiments,
                    "benchmarks": benchmarks,
                },
            ),
            patch.object(main, "connect", return_value=connection),
        ):
            result_a = main.recursive_evolution_report("session-a", user_a)
            result_b = main.recursive_evolution_report("session-b", user_b)

        self.assertEqual(result_a["experiments"], evidence["account-a"])
        self.assertEqual(result_b["experiments"], evidence["account-b"])
        self.assertEqual(read_evidence.call_count, 2)
        self.assertEqual(read_evidence.call_args_list[0].args[0], user_a)
        self.assertEqual(read_evidence.call_args_list[1].args[0], user_b)
        connection.close()


if __name__ == "__main__":
    unittest.main()
