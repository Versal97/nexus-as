import unittest

from backend.app.epistemic_audit import build_epistemic_summary


class EpistemicAuditTests(unittest.TestCase):
    def test_summarizes_evidence_and_relation_confidence_without_claiming_truth(self):
        result = build_epistemic_summary(
            observations=[{"evidence": "observed"}, {"evidence": "hypothesis"}],
            relations=[
                {"source_id": "a", "target_id": "b", "relation_type": "supports", "evidence": "source_supported", "confidence": 0.8},
                {"source_id": "a", "target_id": "c", "relation_type": "supports", "evidence": "assumption", "confidence": 0.2},
            ],
            facts=[{"evidence": "observed"}],
            entity_ids={"a", "b", "c"},
        )
        self.assertEqual(result["evidence_distribution"]["observations"], {"hypothesis": 1, "observed": 1})
        self.assertEqual(result["relation_confidence_distribution"]["high_declared_confidence"], 1)
        self.assertEqual(result["relation_confidence_distribution"]["low_declared_confidence"], 1)
        self.assertFalse(result["epistemic_policy"]["claims_independently_verified"])
        self.assertFalse(result["epistemic_policy"]["confidence_is_calibrated_probability"])

    def test_detects_declared_cycles_and_orphan_edges(self):
        result = build_epistemic_summary(
            relations=[
                {"source_id": "a", "target_id": "b", "relation_type": "causes", "evidence": "hypothesis", "confidence": 0.5},
                {"source_id": "b", "target_id": "a", "relation_type": "triggers", "evidence": "hypothesis", "confidence": 0.5},
                {"source_id": "a", "target_id": "missing", "relation_type": "precedes", "evidence": "assumption", "confidence": 0.3},
                {"source_id": "a", "target_id": "a", "relation_type": "supports", "evidence": "observed", "confidence": 0.9},
            ],
            entity_ids={"a", "b"},
        )
        structural = result["structural_diagnostics"]
        self.assertGreaterEqual(structural["declared_cycle_count"], 1)
        self.assertEqual(structural["orphan_relations"], 1)
        self.assertEqual(structural["self_relations"], 1)
        self.assertTrue(result["epistemic_policy"]["cycles_are_structural_warnings_not_proof_of_falsehood"])

    def test_inverse_causal_labels_do_not_create_false_cycles(self):
        result = build_epistemic_summary(relations=[
            {"source_id": "effect", "target_id": "cause", "relation_type": "caused_by"},
            {"source_id": "effect", "target_id": "cause", "relation_type": "triggered_by"},
        ])
        structural = result["structural_diagnostics"]
        self.assertEqual(structural["declared_cycle_count"], 0)
        self.assertEqual(structural["causal_nodes_examined"], 2)

    def test_inverse_and_forward_labels_for_same_edge_are_not_a_cycle(self):
        result = build_epistemic_summary(relations=[
            {"source_id": "cause", "target_id": "effect", "relation_type": "causes"},
            {"source_id": "effect", "target_id": "cause", "relation_type": "caused_by"},
        ])
        self.assertEqual(result["structural_diagnostics"]["declared_cycle_count"], 0)

    def test_invalid_confidence_is_reported_without_becoming_high_confidence(self):
        result = build_epistemic_summary(relations=[
            {"source_id": "a", "target_id": "b", "relation_type": "supports", "evidence": "hypothesis", "confidence": float("nan")},
        ])
        distribution = result["relation_confidence_distribution"]
        self.assertEqual(distribution, {"invalid_declared_confidence": 1})

    def test_finds_overlapping_conflicting_temporal_facts(self):
        result = build_epistemic_summary(facts=[
            {"fact_key": "city", "fact_value": "Stockholm", "valid_from": "2026-01-01T00:00:00+00:00", "valid_to": None, "status": "active", "evidence": "observed"},
            {"fact_key": "city", "fact_value": "Gothenburg", "valid_from": "2026-02-01T00:00:00+00:00", "valid_to": None, "status": "active", "evidence": "hypothesis"},
        ])
        self.assertEqual(result["temporal_conflicts"], [{
            "fact_key": "city", "competing_values": ["Stockholm", "Gothenburg"]
        }])

    def test_does_not_flag_non_overlapping_historical_values(self):
        result = build_epistemic_summary(facts=[
            {"fact_key": "city", "fact_value": "Stockholm", "valid_from": "2025-01-01T00:00:00+00:00", "valid_to": "2025-12-01T00:00:00+00:00", "status": "active", "evidence": "observed"},
            {"fact_key": "city", "fact_value": "Gothenburg", "valid_from": "2026-01-01T00:00:00+00:00", "valid_to": None, "status": "active", "evidence": "observed"},
        ])
        self.assertEqual(result["temporal_conflicts"], [])

    def test_exact_node_limit_is_not_reported_as_truncated(self):
        relations = [
            {"source_id": f"node-{index}", "target_id": f"node-{index + 1}", "relation_type": "causes"}
            for index in range(499)
        ]
        structural = build_epistemic_summary(relations=relations)["structural_diagnostics"]
        self.assertEqual(structural["causal_nodes_examined"], 500)
        self.assertFalse(structural["cycle_scan_truncated"])

    def test_node_limit_reports_only_actual_omissions(self):
        relations = [
            {"source_id": f"node-{index}", "target_id": f"node-{index + 1}", "relation_type": "causes"}
            for index in range(500)
        ]
        structural = build_epistemic_summary(relations=relations)["structural_diagnostics"]
        self.assertEqual(structural["causal_nodes_examined"], 500)
        self.assertTrue(structural["cycle_scan_truncated"])

    def test_all_record_caps_report_omitted_input(self):
        result = build_epistemic_summary(
            observations=[{}] * 501,
            relations=[{"relation_type": "supports"}] * 1001,
            facts=[{}] * 501,
        )
        self.assertEqual(result["record_counts"], {
            "observations": 500, "relations": 1000, "temporal_facts": 500
        })
        self.assertEqual(result["input_truncation"], {
            "observations": True,
            "relations": True,
            "temporal_facts": True,
            "omitted_records": {
                "observations": 1, "relations": 1, "temporal_facts": 1
            },
        })


if __name__ == "__main__":
    unittest.main()
