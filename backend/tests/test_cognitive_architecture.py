import unittest

from backend.app.cognitive_architecture import CORES, architecture_status, coordinate_task


class CognitiveArchitectureTests(unittest.TestCase):
    def test_registry_contains_exactly_25_unique_domains(self):
        self.assertEqual(len(CORES), 25)
        self.assertEqual([core["id"] for core in CORES], list(range(1, 26)))
        self.assertEqual(len({core["key"] for core in CORES}), 25)

    def test_status_counts_cover_all_domains(self):
        result = architecture_status()
        self.assertEqual(result["domain_count"], 25)
        self.assertEqual(sum(result["status_counts"].values()), 25)
        self.assertFalse(result["coordination"]["tool_execution"])
        self.assertEqual(result["coordination"]["provider_calls"], 0)

    def test_router_selects_relevant_domains_and_mandatory_safety(self):
        result = coordinate_task("Изучи память, знания и разработку кода, найди ошибки и проверь безопасность.")
        keys = {item["key"] for item in result["selected_cores"]}
        self.assertIn("memory_knowledge", keys)
        self.assertIn("software_engineering", keys)
        self.assertIn("safety", keys)
        self.assertIn("governance", keys)
        self.assertLessEqual(len(result["selected_cores"]), 8)
        self.assertFalse(result["execution_performed"])
        self.assertEqual(result["provider_calls"], 0)

    def test_router_supports_english_tasks_and_reports_matched_terms(self):
        result = coordinate_task(
            "Research memory and debug software; analyze causes and verify safety."
        )
        by_key = {item["key"]: item for item in result["selected_cores"]}
        for key in ("research", "memory_knowledge", "software_engineering", "causal_reasoning", "safety", "governance"):
            self.assertIn(key, by_key)
        self.assertIn("debug", by_key["software_engineering"]["matched_terms"])
        self.assertIn("memory", by_key["memory_knowledge"]["matched_terms"])
        self.assertFalse(result["routing_diagnostics"]["unmatched_task"])
        self.assertFalse(result["execution_performed"])
        self.assertEqual(result["provider_calls"], 0)

    def test_router_english_matching_is_case_and_whitespace_normalized(self):
        first = coordinate_task("DEBUG software")
        second = coordinate_task("  debug   SOFTWARE  ")
        self.assertEqual(first["selected_cores"], second["selected_cores"])

    def test_safety_and_governance_are_reserved_when_many_domains_match(self):
        task = " ".join(term for core in CORES for term in core["keywords"])
        result = coordinate_task(task)
        keys = {item["key"] for item in result["selected_cores"]}
        self.assertIn("safety", keys)
        self.assertIn("governance", keys)
        self.assertLessEqual(len(result["selected_cores"]), 8)
        self.assertEqual(len(result["selected_cores"]), 8)

    def test_unknown_task_falls_back_to_foundation_and_safety(self):
        result = coordinate_task("qzxv blorp")
        self.assertEqual(result["selected_cores"][0]["key"], "foundational_intelligence")
        self.assertIn("safety", {item["key"] for item in result["selected_cores"]})

    def test_router_rejects_empty_non_string_and_oversized_input(self):
        for value in ("", "  ", None, 4, "x" * 8001):
            with self.subTest(value_type=type(value).__name__):
                with self.assertRaises(ValueError):
                    coordinate_task(value)

    def test_unimplemented_domains_are_not_mislabeled_as_ready(self):
        result = architecture_status()
        by_key = {core["key"]: core for core in result["cores"]}
        self.assertEqual(by_key["mathematics"]["status"], "planned")
        self.assertEqual(by_key["creativity"]["status"], "planned")
        self.assertFalse(any(core["independent_model"] for core in result["cores"]))


    def test_router_exposes_explainable_diagnostics(self):
        result = coordinate_task("Разработай и проверь архитектуру памяти.")
        diagnostics = result["routing_diagnostics"]
        self.assertGreaterEqual(diagnostics["candidate_core_count"], 1)
        self.assertEqual(diagnostics["selected_core_count"], len(result["selected_cores"]))
        self.assertFalse(diagnostics["unmatched_task"])
        self.assertFalse(diagnostics["score_is_probability"])
        self.assertEqual(result["mode"], "weighted_deterministic_keyword_routing")
        self.assertFalse(result["routing_is_execution"])

    def test_router_normalizes_yo_and_deduplicates_repeated_terms(self):
        once = coordinate_task("Найди решение для памяти.")
        repeated = coordinate_task("Найди решение для памяти памяти памяти.")
        self.assertEqual(
            once["selected_cores"][0]["matched_terms"],
            repeated["selected_cores"][0]["matched_terms"],
        )

    def test_router_reports_unmatched_task_without_claiming_execution(self):
        result = coordinate_task("qzxv blorp")
        self.assertTrue(result["routing_diagnostics"]["unmatched_task"])
        self.assertFalse(result["execution_performed"])
        self.assertEqual(result["provider_calls"], 0)


if __name__ == "__main__":
    unittest.main()
