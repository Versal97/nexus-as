import ast
import unittest
from pathlib import Path


class RootEndpointContractTests(unittest.TestCase):
    def test_public_root_route_is_documented_in_source(self):
        source_path = Path(__file__).resolve().parents[1] / "app" / "main.py"
        module = ast.parse(source_path.read_text(encoding="utf-8"))

        root_function = next(
            node for node in module.body
            if isinstance(node, ast.FunctionDef) and node.name == "root"
        )
        route = next(
            decorator for decorator in root_function.decorator_list
            if isinstance(decorator, ast.Call)
            and isinstance(decorator.func, ast.Attribute)
            and decorator.func.attr == "get"
        )
        self.assertEqual(ast.literal_eval(route.args[0]), "/")
        self.assertTrue(any(
            keyword.arg == "include_in_schema"
            and isinstance(keyword.value, ast.Constant)
            and keyword.value.value is False
            for keyword in route.keywords
        ))

        returned = next(
            node.value for node in root_function.body
            if isinstance(node, ast.Return) and isinstance(node.value, ast.Dict)
        )
        response_keys = {
            ast.literal_eval(key) for key in returned.keys
            if isinstance(key, ast.Constant)
        }
        self.assertTrue({
            "service", "status", "health", "documentation", "openapi", "version"
        }.issubset(response_keys))


if __name__ == "__main__":
    unittest.main()
