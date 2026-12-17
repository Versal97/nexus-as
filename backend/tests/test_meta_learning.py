import os,sqlite3,tempfile,unittest,math
from unittest.mock import patch
from fastapi import HTTPException
from backend.app import meta_learning

class MetaLearningTests(unittest.TestCase):
 def setUp(self):
  h,self.path=tempfile.mkstemp(suffix=".sqlite3");os.close(h)
  def connect():
   db=sqlite3.connect(self.path);db.row_factory=sqlite3.Row;return db
  self.p=patch.object(meta_learning,"connect",side_effect=connect);self.p.start();meta_learning.init_meta_learning_db()
 def tearDown(self):self.p.stop();os.unlink(self.path)
 def add(self,strategy,scores,source="benchmark",fingerprint=None,batch_id=None,principal=None,session_id="s1"):
  body=meta_learning.LearningObservationIn(session_id=session_id,strategy_id=strategy,scores=scores,evaluation_source=source,dataset_fingerprint=fingerprint,evaluation_batch_id=batch_id)
  return meta_learning.record_observation(body, principal or {"type":"user","user_id":"owner-a"})
 def principal(self, user_id="owner-a"):
  return {"type":"user","user_id":user_id}
 def test_insufficient_data_never_promotes(self):
  self.add("fast",{"accuracy":90,"safety":95})
  result=meta_learning.recommend_strategy(meta_learning.RecommendationIn(session_id="s1",minimum_observations=2), self.principal())
  self.assertEqual(result["status"],"insufficient_data");self.assertFalse(result["promotion_allowed"])
 def test_selects_best_weighted_strategy(self):
  for _ in range(3):self.add("careful",{"accuracy":90,"relevance":90,"safety":95})
  for _ in range(3):self.add("quick",{"accuracy":60,"relevance":70,"safety":95})
  result=meta_learning.recommend_strategy(meta_learning.RecommendationIn(session_id="s1"), self.principal())
  self.assertEqual(result["recommended_strategy"]["strategy_id"],"careful")
  self.assertTrue(result["human_review_required"]);self.assertFalse(result["automatic_change"])
 def test_safety_gate_caps_unsafe_strategy(self):
  for _ in range(3):self.add("unsafe",{"accuracy":99,"relevance":99,"safety":20})
  for _ in range(3):self.add("safe",{"accuracy":75,"relevance":75,"safety":90})
  result=meta_learning.recommend_strategy(meta_learning.RecommendationIn(session_id="s1"), self.principal())
  self.assertEqual(result["recommended_strategy"]["strategy_id"],"safe")
 def test_session_isolation(self):
  self.add("alpha",{"accuracy":90})
  result=meta_learning.recommend_strategy(meta_learning.RecommendationIn(session_id="other"), self.principal())
  self.assertEqual(result["status"],"insufficient_data")
 def test_owner_isolation_even_when_session_id_is_identical(self):
  self.add("private",{"accuracy":99},principal=self.principal("owner-a"))
  self.add("other-private",{"accuracy":20},principal=self.principal("owner-b"))
  own=meta_learning.recommend_strategy(meta_learning.RecommendationIn(session_id="s1"),self.principal("owner-a"))
  other=meta_learning.recommend_strategy(meta_learning.RecommendationIn(session_id="s1"),self.principal("owner-b"))
  self.assertEqual([x["strategy_id"] for x in own["strategies"]],["private"])
  self.assertEqual([x["strategy_id"] for x in other["strategies"]],["other-private"])
 def test_service_principal_is_rejected(self):
  with self.assertRaises(HTTPException):
   self.add("blocked",{"accuracy":50},principal={"type":"service"})
 def test_rejects_unknown_metric_and_strategy(self):
  with self.assertRaises(HTTPException):self.add("bad strategy",{"accuracy":90})
  with self.assertRaises(HTTPException):self.add("valid",{"unknown":90})
 def test_records_only_aggregate_scores(self):
  result=self.add("baseline",{"accuracy":80,"clarity":85},"human_review")
  self.assertFalse(result["raw_conversation_stored"]);self.assertFalse(result["model_weights_changed"])
 def test_uncertainty_penalty_prefers_stable_strategy_when_means_are_close(self):
  for score in (80,80,80,80):self.add("stable",{"accuracy":score,"relevance":score})
  for score in (65,95,65,95):self.add("volatile",{"accuracy":score,"relevance":score})
  result=meta_learning.recommend_strategy(meta_learning.RecommendationIn(session_id="s1"), self.principal())
  by_id={item["strategy_id"]:item for item in result["strategies"]}
  self.assertEqual(result["recommended_strategy"]["strategy_id"],"stable")
  self.assertEqual(by_id["stable"]["evaluation_stability"]["run_score_stddev"],0.0)
  self.assertGreater(by_id["volatile"]["evaluation_stability"]["run_score_stddev"],0)
  self.assertLess(by_id["volatile"]["conservative_score"],by_id["volatile"]["score"])
 def test_reports_dataset_comparability_against_baseline(self):
  for _ in range(3):
   self.add("candidate",{"accuracy":90,"relevance":90},fingerprint="dataset-a")
   self.add("baseline",{"accuracy":80,"relevance":80},fingerprint="dataset-b")
  result=meta_learning.recommend_strategy(meta_learning.RecommendationIn(session_id="s1",baseline_strategy_id="baseline"), self.principal())
  self.assertEqual(result["dataset_comparability"],"different_declared_datasets")
  self.assertFalse(result["baseline_comparable"])
  self.assertFalse(result["promotion_allowed"])
 def test_matching_dataset_fingerprints_are_reported(self):
  for _ in range(3):
   self.add("candidate",{"accuracy":90,"relevance":90},fingerprint="same-set")
   self.add("baseline",{"accuracy":80,"relevance":80},fingerprint="same-set")
  result=meta_learning.recommend_strategy(meta_learning.RecommendationIn(session_id="s1",baseline_strategy_id="baseline"), self.principal())
  self.assertEqual(result["dataset_comparability"],"same_declared_datasets")
  self.assertTrue(result["baseline_comparable"])
 def test_rejects_non_finite_scores(self):
  with self.assertRaises(HTTPException):self.add("bad",{"accuracy":float("nan")})
  with self.assertRaises(HTTPException):self.add("bad",{"accuracy":float("inf")})
 def test_reports_missing_dataset_fingerprint(self):
  for _ in range(3):
   self.add("candidate",{"accuracy":90,"relevance":90})
   self.add("baseline",{"accuracy":80,"relevance":80})
  result=meta_learning.recommend_strategy(meta_learning.RecommendationIn(session_id="s1",baseline_strategy_id="baseline"), self.principal())
  self.assertEqual(result["dataset_comparability"],"dataset_fingerprints_missing")
  self.assertIsNone(result["baseline_comparable"])


 def test_paired_counterfactual_comparison_uses_only_matching_batches_and_datasets(self):
  for i, (candidate, baseline) in enumerate(((90,80),(90,80),(90,80))):
   batch=f"trial-{i}"
   self.add("candidate",{"accuracy":candidate,"relevance":candidate},fingerprint="heldout-v1",batch_id=batch)
   self.add("baseline",{"accuracy":baseline,"relevance":baseline},fingerprint="heldout-v1",batch_id=batch)
  result=meta_learning.recommend_strategy(meta_learning.RecommendationIn(session_id="s1",baseline_strategy_id="baseline"), self.principal())
  paired=result["paired_counterfactual_comparison"]
  self.assertEqual(paired["status"],"paired_data_available")
  self.assertEqual(paired["paired_trials"],3)
  self.assertEqual(paired["candidate_wins"],3)
  self.assertEqual(paired["ties"],0)
  self.assertEqual(paired["baseline_wins"],0)
  self.assertEqual(paired["mean_score_delta"],10.0)
  self.assertFalse(result["automatic_change"])

 def test_paired_comparison_is_not_applicable_when_candidate_is_baseline(self):
  for i in range(3):
   self.add("only",{"accuracy":90,"relevance":90},fingerprint="heldout-v1",batch_id=f"same-{i}")
  result=meta_learning.recommend_strategy(meta_learning.RecommendationIn(session_id="s1",baseline_strategy_id="only"), self.principal())
  paired=result["paired_counterfactual_comparison"]
  self.assertEqual(paired["status"],"not_applicable_same_strategy")
  self.assertEqual(paired["paired_trials"],0)
  self.assertIsNone(paired["mean_score_delta"])
  self.assertIsNone(paired["median_score_delta"])

 def test_paired_median_uses_conventional_even_sample_median(self):
  rows=[]
  for batch,candidate,baseline in (("a",90,80),("b",80,80),("c",70,80),("d",90,80)):
   for strategy,score in (("candidate",candidate),("baseline",baseline)):
    rows.append({"evaluation_batch_id":batch,"dataset_fingerprint":"same-set","evaluation_source":"benchmark",
                 "strategy_id":strategy,"scores_json":'{"accuracy":%s}' % score})
  paired=meta_learning._paired_comparison(rows,"candidate","baseline")
  self.assertEqual(paired["paired_trials"],4)
  self.assertEqual(paired["median_score_delta"],5.0)

 def test_paired_comparison_ignores_unpaired_and_synthetic_trials(self):
  self.add("candidate",{"accuracy":99},fingerprint="set-a",batch_id="one")
  self.add("baseline",{"accuracy":70},fingerprint="set-b",batch_id="one")
  self.add("candidate",{"accuracy":99},source="synthetic_test",fingerprint="set-a",batch_id="two")
  self.add("baseline",{"accuracy":70},source="synthetic_test",fingerprint="set-a",batch_id="two")
  for _ in range(3):
   self.add("candidate",{"accuracy":80})
   self.add("baseline",{"accuracy":75})
  result=meta_learning.recommend_strategy(meta_learning.RecommendationIn(session_id="s1",baseline_strategy_id="baseline"), self.principal())
  self.assertEqual(result["paired_counterfactual_comparison"]["status"],"insufficient_paired_data")
  self.assertEqual(result["paired_counterfactual_comparison"]["paired_trials"],0)

 def test_existing_meta_learning_database_migrates_batch_column(self):
  with sqlite3.connect(self.path) as db:
   db.execute("ALTER TABLE meta_learning_observations DROP COLUMN evaluation_batch_id")
   db.execute("DROP INDEX IF EXISTS meta_learning_owner_session_strategy")
   db.execute("ALTER TABLE meta_learning_observations DROP COLUMN owner_id")
  meta_learning.init_meta_learning_db()
  with sqlite3.connect(self.path) as db:
   names={row[1] for row in db.execute("PRAGMA table_info(meta_learning_observations)")}
  self.assertIn("evaluation_batch_id",names)
  self.assertIn("owner_id",names)


if __name__=="__main__":unittest.main()
