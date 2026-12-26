import unittest

from fastapi import HTTPException
from pydantic import ValidationError

from backend.app.main import ChatIn, validate_benchmark_chat_request
from backend.app.omega_response_benchmark import get_benchmark_case


class ChatBenchmarkModeTests(unittest.TestCase):
    def test_exact_published_prompt_is_accepted_for_live_scoring(self):
        prompt = get_benchmark_case("logic_001")["prompt"]
        body = ChatIn(message=prompt, benchmark_case_id="logic_001", model="gpt-6-luna")
        self.assertIsNone(validate_benchmark_chat_request(body))

    def test_prompt_mismatch_is_rejected(self):
        body = ChatIn(message="What is 2 + 2?", benchmark_case_id="arith_001")
        with self.assertRaises(HTTPException) as raised:
            validate_benchmark_chat_request(body)
        self.assertEqual(raised.exception.status_code, 400)

    def test_tool_or_memory_contamination_is_rejected(self):
        prompt = get_benchmark_case("arith_001")["prompt"]
        body = ChatIn(message=prompt, benchmark_case_id="arith_001", web_search=True)
        with self.assertRaises(HTTPException):
            validate_benchmark_chat_request(body)

    def test_invalid_case_id_is_rejected_by_schema(self):
        with self.assertRaises(ValidationError):
            ChatIn(message="anything", benchmark_case_id="unknown_001")

    def test_regular_chat_remains_unchanged(self):
        body = ChatIn(message="Hello")
        self.assertIsNone(validate_benchmark_chat_request(body))


if __name__ == "__main__":
    unittest.main()
