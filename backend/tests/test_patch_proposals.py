import unittest
from unittest.mock import patch, MagicMock

from fastapi import HTTPException

from backend.app import patch_proposals as proposals


class PatchProposalTests(unittest.TestCase):
    def make_body(self, **overrides):
        values = {
            "session_id": "test-session",
            "file_path": "backend/app/example.py",
            "language": "python",
            "original_source": "value = 1\n",
            "proposed_source": "value = 2\n",
            "rationale": "Исправить значение.",
        }
        values.update(overrides)
        return proposals.PatchProposalIn(**values)

    def test_builds_unified_diff_without_writing_files(self):
        diff = proposals.validate_patch_input(self.make_body())
        self.assertIn("--- a/backend/app/example.py", diff)
        self.assertIn("+++ b/backend/app/example.py", diff)
        self.assertIn("-value = 1", diff)
        self.assertIn("+value = 2", diff)

    def test_rejects_path_traversal(self):
        with self.assertRaises(ValueError):
            proposals.validate_patch_input(self.make_body(file_path="../secret.py"))

    def test_rejects_files_outside_source_roots(self):
        for path, language in (
            (".github/workflows/ci.py", "python"),
            ("README.py", "python"),
            ("backend/config.py", "python"),
        ):
            with self.subTest(path=path):
                with self.assertRaises(ValueError):
                    proposals.validate_patch_input(self.make_body(file_path=path, language=language))

    def test_rejects_protected_runtime_and_security_files(self):
        for path in (
            "backend/app/main.py",
            "backend/app/config.py",
            "backend/app/security.py",
            "backend/app/db.py",
            "backend/app/github_patch_publish.py",
            "backend/app/patch_proposals.py",
        ):
            with self.subTest(path=path):
                with self.assertRaises(ValueError):
                    proposals.validate_patch_input(self.make_body(file_path=path))

    def test_allows_source_and_test_files(self):
        for path, language in (
            ("backend/app/example.py", "python"),
            ("backend/tests/test_example.py", "python"),
            ("web/example.js", "javascript"),
            ("scripts/example.py", "python"),
        ):
            with self.subTest(path=path):
                diff = proposals.validate_patch_input(self.make_body(file_path=path, language=language))
                self.assertIn("+++ b/" + path, diff)

    def test_rejects_language_extension_mismatch(self):
        with self.assertRaises(ValueError):
            proposals.validate_patch_input(self.make_body(file_path="app.js"))

    def test_rejects_possible_secrets(self):
        with self.assertRaises(ValueError):
            proposals.validate_patch_input(self.make_body(
                proposed_source="api_key = 'secret-value'\n"
            ))


    def test_python_validation_parses_without_execution(self):
        result = proposals.validate_proposed_source("python", "value = 2\n")
        self.assertEqual(result["status"], "passed")
        self.assertFalse(result["execution"])

    def test_python_validation_rejects_invalid_syntax(self):
        result = proposals.validate_proposed_source("python", "def broken(:\n")
        self.assertEqual(result["status"], "failed")
        self.assertFalse(result["execution"])

    def test_json_validation_parses_valid_json(self):
        result = proposals.validate_proposed_source("json", '{"enabled": true}')
        self.assertEqual(result["status"], "passed")

    def test_json_validation_rejects_invalid_json(self):
        result = proposals.validate_proposed_source("json", '{"enabled":}')
        self.assertEqual(result["status"], "failed")

    def test_javascript_requires_ci_instead_of_server_execution(self):
        result = proposals.validate_proposed_source("javascript", "const value = 2;")
        self.assertEqual(result["status"], "manual_ci_required")
        self.assertFalse(result["execution"])


    def test_candidate_experiment_compares_source_without_execution(self):
        baseline = "def value():\n    return 1\n"
        candidate = "def value():\n    return 2\n\ndef added():\n    return True\n"
        result = proposals.assess_patch_candidate("python", baseline, candidate)
        self.assertEqual(result["status"], "eligible_for_review")
        self.assertEqual(result["metrics_delta"]["functions"], 1)
        self.assertFalse(result["execution"])
        self.assertEqual(result["provider_calls"], 0)

    def test_candidate_experiment_holds_dynamic_execution(self):
        baseline = "value = 1\n"
        candidate = "result = eval('1 + 1')\n"
        result = proposals.assess_patch_candidate("python", baseline, candidate)
        self.assertEqual(result["status"], "held")
        self.assertFalse(result["checks"]["no_dynamic_code_execution_primitives"])
        self.assertEqual(result["detected_forbidden_calls"], ["eval"])

    def test_candidate_experiment_holds_high_risk_import(self):
        result = proposals.assess_patch_candidate(
            "python", "value = 1\n", "import subprocess\n"
        )
        self.assertEqual(result["status"], "held")
        self.assertEqual(result["detected_high_risk_imports"], ["subprocess"])

    def test_candidate_experiment_detects_attribute_based_dynamic_execution(self):
        result = proposals.assess_patch_candidate(
            "python", "value = 1\n", "import builtins\nresult = builtins.eval('1 + 1')\n"
        )
        self.assertEqual(result["status"], "held")
        self.assertIn("builtins.eval", result["detected_forbidden_calls"])

    def test_candidate_experiment_detects_aliased_imported_system_call(self):
        result = proposals.assess_patch_candidate(
            "python", "value = 1\n", "from os import system as launch\nlaunch('echo unsafe')\n"
        )
        self.assertEqual(result["status"], "held")
        self.assertIn("os.system", result["detected_forbidden_calls"])

    def test_candidate_experiment_blocks_pty_import(self):
        result = proposals.assess_patch_candidate(
            "python", "value = 1\n", "import pty\n"
        )
        self.assertEqual(result["status"], "held")
        self.assertEqual(result["detected_high_risk_imports"], ["pty"])

    def test_candidate_experiment_detects_getattr_lookup_of_eval(self):
        result = proposals.assess_patch_candidate(
            "python",
            "value = 1\n",
            "import builtins\nrunner = getattr(builtins, 'eval')\n",
        )
        self.assertEqual(result["status"], "held")
        self.assertIn("dynamic_lookup.eval", result["detected_forbidden_calls"])

    def test_candidate_experiment_detects_builtins_dictionary_lookup(self):
        result = proposals.assess_patch_candidate(
            "python",
            "value = 1\n",
            "runner = __builtins__['eval']\n",
        )
        self.assertEqual(result["status"], "held")
        self.assertIn("dynamic_lookup.eval", result["detected_forbidden_calls"])

    def test_candidate_experiment_holds_python_ast_depth_bomb(self):
        nested_source = "value = " + "[" * 110 + "0" + "]" * 110 + "\n"
        result = proposals.assess_patch_candidate(
            "python", "value = 1\n", nested_source
        )
        self.assertEqual(result["status"], "held")
        self.assertFalse(result["checks"]["candidate_syntax_valid"])
        self.assertIn("AST depth exceeds", result["checks"]["candidate_error"])
        self.assertFalse(result["execution"])

    def test_candidate_experiment_rejects_invalid_json_and_keeps_nonexecution(self):
        result = proposals.assess_patch_candidate("json", '{"a": 1}', '{"a": }')
        self.assertEqual(result["status"], "held")
        self.assertFalse(result["checks"]["candidate_syntax_valid"])
        self.assertFalse(result["execution"])

    def test_candidate_experiment_holds_excessive_line_growth(self):
        candidate = "value = 1\\n" + ("extra = 2\\n" * 201)
        result = proposals.assess_patch_candidate("python", "value = 1\\n", candidate)
        self.assertEqual(result["status"], "held")
        self.assertFalse(result["checks"]["change_budget_within_limits"])
        self.assertIn({"metric": "lines", "increase": 201, "limit": 200}, result["budget_violations"])
        self.assertFalse(result["execution"])

    def test_candidate_experiment_holds_large_rewrite_even_without_net_growth(self):
        baseline = "".join(f"value_{i} = 0\\n" for i in range(300))
        candidate = "".join(f"value_{i} = 1\\n" for i in range(300))
        result = proposals.assess_patch_candidate("python", baseline, candidate)
        self.assertEqual(result["metrics_delta"]["lines"], 0)
        self.assertEqual(result["status"], "held")
        self.assertIn("changed_lines", [item["metric"] for item in result["budget_violations"]])
        self.assertFalse(result["execution"])

    def test_candidate_experiment_holds_excessive_ast_growth_on_one_line(self):
        candidate = "value = 1\\n" + ";".join(f"v{i} = {i}" for i in range(600)) + "\\n"
        result = proposals.assess_patch_candidate("python", "value = 1\\n", candidate)
        self.assertEqual(result["status"], "held")
        self.assertIn("ast_nodes", [item["metric"] for item in result["budget_violations"]])
        self.assertFalse(result["execution"])

    def test_candidate_experiment_holds_excessive_new_functions(self):
        candidate = "value = 1\\n" + "".join(f"def added_{i}():\\n    return {i}\\n" for i in range(26))
        result = proposals.assess_patch_candidate("python", "value = 1\\n", candidate)
        self.assertEqual(result["status"], "held")
        self.assertIn("functions", [item["metric"] for item in result["budget_violations"]])
        self.assertFalse(result["execution"])

    def test_candidate_experiment_requires_manual_ci_for_javascript(self):
        result = proposals.assess_patch_candidate("javascript", "const a = 1;", "const a = 2;")
        self.assertEqual(result["status"], "manual_ci_required")
        self.assertFalse(result["execution"])

    def test_rejects_noop(self):
        with self.assertRaises(ValueError):
            proposals.validate_patch_input(self.make_body(proposed_source="value = 1\n"))


if __name__ == "__main__":
    unittest.main()
