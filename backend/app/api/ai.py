"""Agent, RL and ML endpoints."""
import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent import graph
from app.api.core import get_plot, plot_soil
from app.db import models as m
from app.db.session import get_db
from app.rl import propose as rl
from app.ml import yield_model
from app.schemas import AskRequest, ProposeRequest, YieldRequest

router = APIRouter()


def _run_out(r: m.AgentRun, steps=None) -> dict:
    return {"id": r.id, "question": r.question, "language": r.language, "route": r.route, "answer": r.answer,
            "sources": r.sources, "checks": r.checks, "tools": steps if steps is not None else r.tools,
            "used_llm": r.used_llm, "created_at": r.created_at}


@router.post("/agent/ask", tags=["agent"])
async def ask(body: AskRequest, db: Session = Depends(get_db)):
    p = get_plot(db, body.plot_id)
    plot = None
    if p is not None:
        soil = plot_soil(p)
        plot = {"name_en": p.name_en, "land_type": p.land_type, "irrigation": p.irrigation,
                "soil": soil.__dict__ if soil else None}
    s = await run_in_threadpool(graph.ask, body.question, body.weights, body.language, plot)
    run = m.AgentRun(question=body.question, language=s["language"], route=s["route"], tools=s["tools"],
                     checks=s["checks"], answer=s["answer"], sources=s["sources"], used_llm=bool(s.get("used_llm")))
    db.add(run)
    db.commit()
    db.refresh(run)
    return _run_out(run)


@router.get("/agent/runs/{run_id}", tags=["agent"])
def agent_run(run_id: int, db: Session = Depends(get_db)):
    r = db.get(m.AgentRun, run_id)
    if r is None:
        raise HTTPException(404, "Run not found")
    return _run_out(r)


@router.post("/rl/propose", tags=["rl"])
def propose(body: ProposeRequest, db: Session = Depends(get_db)):
    p = get_plot(db, body.plot_id)
    land = body.land_type or (p.land_type if p else "medium-high")
    return rl.propose(land, p.irrigation if p else False, plot_soil(p), list(body.history), body.drop,
                      body.max_crops_per_year)


@router.get("/rl/policies", tags=["rl"])
def policies(db: Session = Depends(get_db)):
    rows = db.scalars(select(m.RLPolicy).order_by(m.RLPolicy.trained_at.desc())).all()
    return [{"name": r.name, "trained_at": r.trained_at, "episodes": r.episodes, "mean_reward": r.mean_reward,
             "baseline_reward": r.baseline_reward, "beats_baseline": r.mean_reward > r.baseline_reward,
             "note": r.note} for r in rows]


@router.get("/ml/baselines", tags=["ml"])
def ml_baselines():
    from app.config import ROOT
    path = ROOT / "ml_results.json"
    res = json.loads(path.read_text()) if path.exists() else None
    if res is None:
        raise HTTPException(404, "Not trained yet. Run: python -m app.ml.baselines")
    return {**res, "simulated": True,
            "label": "Simulated: labels came from AgroOrbit's own rules, so these scores are not evidence of real accuracy."}


def _yield_ready():
    if not yield_model.PATH.exists():
        raise HTTPException(404, "Yield model not trained. Run: python -m app.ml.train_yield")


@router.post("/ml/yield", tags=["ml"])
def ml_yield(body: YieldRequest):
    _yield_ready()
    try:
        return yield_model.estimate(body.district, body.crop)
    except KeyError:
        raise HTTPException(404, f"No {body.crop} yield data for district '{body.district}'")
    except yield_model.StaleModel as e:
        raise HTTPException(503, str(e))


@router.get("/ml/yield/metrics", tags=["ml"])
def ml_yield_metrics():
    _yield_ready()
    return yield_model.metrics()
