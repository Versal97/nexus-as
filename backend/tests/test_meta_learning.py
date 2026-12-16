import os,sqlite3,tempfile,unittest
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
 def add(self,strategy,scores,source="benchmark"):
  return meta_learning.record_observation(meta_learning.LearningObservationIn(session_id="s1",strategy_id=strategy,scores=scores,evaluation_source=source))
 def test_insufficient_data_never_promotes(self):
  self.add("fast",{"accuracy":90,"safety":95})
  result=meta_learning.recommend_strategy(meta_learning.RecommendationIn(session_id="s1",minimum_observations=2))
  self.assertEqual(result["status"],"insufficient_data");self.assertFalse(result["promotion_allowed"])
 def test_selects_best_weighted_strategy(self):
  for _ in range(3):self.add("careful",{"accuracy":90,"relevance":90,"safety":95})
  for _ in range(3):self.add("quick",{"accuracy":60,"relevance":70,"safety":95})
  result=meta_learning.recommend_strategy(meta_learning.RecommendationIn(session_id="s1"))
  self.assertEqual(result["recommended_strategy"]["strategy_id"],"careful")
  self.assertTrue(result["human_review_required"]);self.assertFalse(result["automatic_change"])
 def test_safety_gate_caps_unsafe_strategy(self):
  for _ in range(3):self.add("unsafe",{"accuracy":99,"relevance":99,"safety":20})
  for _ in range(3):self.add("safe",{"accuracy":75,"relevance":75,"safety":90})
  result=meta_learning.recommend_strategy(meta_learning.RecommendationIn(session_id="s1"))
  self.assertEqual(result["recommended_strategy"]["strategy_id"],"safe")
 def test_session_isolation(self):
  self.add("alpha",{"accuracy":90})
  result=meta_learning.recommend_strategy(meta_learning.RecommendationIn(session_id="other"))
  self.assertEqual(result["status"],"insufficient_data")
 def test_rejects_unknown_metric_and_strategy(self):
  with self.assertRaises(HTTPException):self.add("bad strategy",{"accuracy":90})
  with self.assertRaises(HTTPException):self.add("valid",{"unknown":90})
 def test_records_only_aggregate_scores(self):
  result=self.add("baseline",{"accuracy":80,"clarity":85},"human_review")
  self.assertFalse(result["raw_conversation_stored"]);self.assertFalse(result["model_weights_changed"])

if __name__=="__main__":unittest.main()
