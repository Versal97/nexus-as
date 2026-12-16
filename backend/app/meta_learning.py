"""VERSAL Meta-Learning v1: evidence-based selection of reasoning strategies.

Learns from aggregate evaluation metrics, not raw user conversations or model weights.
"""
from __future__ import annotations
import json, re, uuid
from collections import defaultdict
from datetime import datetime, timezone
from typing import Literal
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from .db import connect
from .security import auth

router=APIRouter(prefix="/v1/meta-learning",tags=["meta-learning"])
_STRATEGY=re.compile(r"^[a-z0-9][a-z0-9_-]{0,47}$")
_DIMENSIONS={"accuracy","relevance","clarity","reasoning","safety","latency"}

class LearningObservationIn(BaseModel):
    session_id:str=Field(min_length=1,max_length=128)
    strategy_id:str=Field(min_length=1,max_length=48)
    scores:dict[str,float]=Field(min_length=1,max_length=6)
    sample_count:int=Field(default=1,ge=1,le=1000)
    evaluation_source:Literal["benchmark","human_review","synthetic_test"]="benchmark"
    dataset_fingerprint:str|None=Field(default=None,max_length=128)

class RecommendationIn(BaseModel):
    session_id:str=Field(min_length=1,max_length=128)
    minimum_observations:int=Field(default=3,ge=1,le=100)
    baseline_strategy_id:str|None=Field(default=None,max_length=48)

def init_meta_learning_db():
    with connect() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS meta_learning_observations(
            id TEXT PRIMARY KEY,session_id TEXT NOT NULL,strategy_id TEXT NOT NULL,
            scores_json TEXT NOT NULL,sample_count INTEGER NOT NULL,evaluation_source TEXT NOT NULL,
            dataset_fingerprint TEXT,created_at TEXT NOT NULL)""")
        db.execute("CREATE INDEX IF NOT EXISTS meta_learning_session_strategy ON meta_learning_observations(session_id,strategy_id,created_at)")

def record_observation(body:LearningObservationIn):
    strategy=body.strategy_id.strip().casefold()
    if not _STRATEGY.fullmatch(strategy):
        from fastapi import HTTPException
        raise HTTPException(422,"Недопустимый идентификатор стратегии.")
    scores={}
    for key,value in body.scores.items():
        name=key.strip().casefold()
        if name not in _DIMENSIONS or not 0<=value<=100:
            from fastapi import HTTPException
            raise HTTPException(422,"Допустимы только известные показатели со значением от 0 до 100.")
        scores[name]=round(float(value),3)
    record_id=str(uuid.uuid4())
    created=datetime.now(timezone.utc).isoformat()
    with connect() as db:
        db.execute("INSERT INTO meta_learning_observations(id,session_id,strategy_id,scores_json,sample_count,evaluation_source,dataset_fingerprint,created_at) VALUES(?,?,?,?,?,?,?,?)",
                   (record_id,body.session_id,strategy,json.dumps(scores,sort_keys=True),body.sample_count,body.evaluation_source,body.dataset_fingerprint,created))
    return {"id":record_id,"recorded":True,"strategy_id":strategy,"metrics":sorted(scores),"raw_conversation_stored":False,"model_weights_changed":False}

def recommend_strategy(body:RecommendationIn):
    with connect() as db:
        rows=db.execute("SELECT strategy_id,scores_json,sample_count,evaluation_source,created_at FROM meta_learning_observations WHERE session_id=? ORDER BY created_at DESC LIMIT 1000",(body.session_id,)).fetchall()
    aggregates=defaultdict(lambda:{"weighted":defaultdict(float),"weights":defaultdict(int),"observations":0,"samples":0,"sources":set()})
    for row in rows:
        try:scores=json.loads(row["scores_json"])
        except (TypeError,ValueError):continue
        item=aggregates[row["strategy_id"]]
        item["observations"]+=1;item["samples"]+=row["sample_count"];item["sources"].add(row["evaluation_source"])
        for dimension,score in scores.items():
            if dimension in _DIMENSIONS and isinstance(score,(int,float)) and 0<=score<=100:
                item["weighted"][dimension]+=score*row["sample_count"]
                item["weights"][dimension]+=row["sample_count"]
    strategies=[]
    for strategy_id,item in aggregates.items():
        metrics={k:round(item["weighted"][k]/item["weights"][k],2) for k in item["weights"]}
        if not metrics:continue
        # Safety is a gate, not a compensable trade-off. Latency is inverted.
        safety=metrics.get("safety",100.0)
        quality=[metrics[k] for k in ("accuracy","relevance","clarity","reasoning") if k in metrics]
        if not quality:continue
        score=sum(quality)/len(quality)
        if safety<70:score=min(score,49.0)
        if "latency" in metrics:score=score*0.9+((100-metrics["latency"])*0.1)
        strategies.append({"strategy_id":strategy_id,"score":round(score,2),"metrics":metrics,
                           "observations":item["observations"],"samples":item["samples"],
                           "evaluation_sources":sorted(item["sources"])})
    strategies.sort(key=lambda x:(-x["score"],x["strategy_id"]))
    enough=[s for s in strategies if s["observations"]>=body.minimum_observations]
    baseline=next((s for s in strategies if s["strategy_id"]==body.baseline_strategy_id),None) if body.baseline_strategy_id else None
    if not enough:
        return {"status":"insufficient_data","recommended_strategy":None,"strategies":strategies,
                "baseline":baseline,"promotion_allowed":False,"automatic_change":False,
                "reason":f"Нужно минимум {body.minimum_observations} наблюдения на стратегию."}
    best=enough[0]
    delta=round(best["score"]-baseline["score"],2) if baseline else None
    return {"status":"recommendation_ready","recommended_strategy":best,"strategies":strategies,
            "baseline":baseline,"score_delta_vs_baseline":delta,
            "promotion_allowed":False,"automatic_change":False,
            "human_review_required":True,
            "method":"sample_weighted_metric_aggregation_with_safety_gate",
            "limitations":["Only supplied aggregate metrics are evaluated; no raw dialogue is read.",
                           "This selects among named strategies; it does not discover new strategies or update model weights.",
                           "Comparable datasets and independent evaluation are required before promotion."]}

@router.post("/observations",dependencies=[Depends(auth)])
def add_observation(body:LearningObservationIn):return record_observation(body)

@router.post("/recommendation",dependencies=[Depends(auth)])
def get_recommendation(body:RecommendationIn):return recommend_strategy(body)

@router.get("/status",dependencies=[Depends(auth)])
def meta_learning_status(session_id:str=Query(default="default",min_length=1,max_length=128)):
    with connect() as db:
        row=db.execute("SELECT COUNT(*) AS observations,COUNT(DISTINCT strategy_id) AS strategies FROM meta_learning_observations WHERE session_id=?",(session_id,)).fetchone()
    return {"engine":"VERSAL META-LEARNING","version":"1.0.0","state":"ready",
            "observations":row["observations"] or 0,"strategies":row["strategies"] or 0,
            "uses_aggregate_metrics_only":True,"updates_model_weights":False,"automatic_promotion":False}
