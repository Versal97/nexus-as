import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from backend.app import intelligence_genome as genome


class IntelligenceGenomeTests(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        self.patch_connect = patch.object(genome, "connect", self.connect)
        self.patch_connect.start()
        genome.init_intelligence_genome_db()

    def tearDown(self):
        self.patch_connect.stop()
        os.unlink(self.path)

    def connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        return db

    def event(self, **overrides):
        values = {
            "session_id": "test-session",
            "event_type": "discovery",
            "title": "Verified retrieval improvement",
            "summary": "The fixed benchmark showed better retrieval precision.",
            "evidence": "Benchmark run 42 with unchanged test cases.",
            "source_ref": "ci://run/42",
            "confidence": 0.9,
            "tags": ["retrieval", "quality"],
        }
        values.update(overrides)
        return genome.GenomeEventIn(**values)

    def test_event_is_persisted_and_deduplicated_per_session(self):
        first = genome.record_genome_event(self.event())
        second = genome.record_genome_event(self.event())
        self.assertTrue(first["created"])
        self.assertFalse(second["created"])
        self.assertEqual(first["event"]["id"], second["event"]["id"])
        status = genome.intelligence_genome_status("test-session")
        self.assertEqual(status["events"], 1)
        self.assertTrue(status["append_only"])

    def test_identical_event_in_another_session_is_independent(self):
        first = genome.record_genome_event(self.event(session_id="a"))
        second = genome.record_genome_event(self.event(session_id="b"))
        self.assertTrue(first["created"])
        self.assertTrue(second["created"])
        self.assertNotEqual(first["event"]["id"], second["event"]["id"])

    def test_event_listing_filters_type_and_decodes_tags(self):
        genome.record_genome_event(self.event())
        genome.record_genome_event(self.event(
            event_type="failure",
            title="Failed candidate",
            summary="The candidate regressed on edge cases.",
        ))
        result = genome.list_genome_events("test-session", "discovery", 20)
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["items"][0]["tags"], ["retrieval", "quality"])

    def benchmark(self, **overrides):
        values = {
            "session_id": "test-session",
            "suite": "reasoning-v1",
            "baseline_version": "v1",
            "candidate_version": "v2",
            "metrics": {"accuracy": 0.91, "latency_ms": 240},
            "outcome": "improved",
            "evidence": "Same fixed benchmark set, 500 cases.",
            "source_ref": "ci://run/50",
        }
        values.update(overrides)
        return genome.BenchmarkRecordIn(**values)

    def test_benchmark_is_persisted_and_deduplicated(self):
        first = genome.record_benchmark(self.benchmark())
        second = genome.record_benchmark(self.benchmark())
        self.assertTrue(first["created"])
        self.assertFalse(second["created"])
        self.assertEqual(first["benchmark"]["metrics"]["accuracy"], 0.91)
        self.assertFalse(first["production_promotion"])
        self.assertEqual(genome.intelligence_genome_status("test-session")["benchmarks"], 1)

    def test_benchmark_requires_distinct_versions(self):
        with self.assertRaises(HTTPException):
            genome.record_benchmark(self.benchmark(candidate_version="v1"))

    def test_non_finite_benchmark_metric_is_rejected(self):
        with self.assertRaises(HTTPException):
            genome.record_benchmark(self.benchmark(metrics={"accuracy": float("nan")}))


if __name__ == "__main__":
    unittest.main()
