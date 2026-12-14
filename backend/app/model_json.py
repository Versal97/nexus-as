"""Strict parsing helpers for model-produced JSON objects."""
import json


def parse_json_object(raw):
    """Parse a JSON object, tolerating Markdown fences or brief surrounding text."""
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("Модель вернула пустой ответ.")
    text = raw.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("В ответе модели не найден JSON-объект.")
    value = json.loads(text[start:end + 1])
    if not isinstance(value, dict):
        raise ValueError("Ответ модели должен быть JSON-объектом.")
    return value
