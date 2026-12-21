"""Agent, RL and ML endpoints."""
import json

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent import graph
from app.api.core import MAX_PHOTO, PHOTO_TYPES, get_plot, plot_soil
from app.db import models as m
from app.db.session import get_db
from app.rl import propose as rl
from app.ml import leaf_model, yield_model
from app.schemas import AskRequest, ProposeRequest, YieldRequest

router = APIRouter()


def _run_out(r: m.AgentRun, steps=None) -> dict:
    return {"id": r.id, "question": r.question, "language": r.language, "route": r.route, "answer": r.answer,
            "sources": r.sources, "checks": r.checks, "tools": steps if steps is not None else r.tools,
            "used_llm": r.used_llm, "created_at": r.created_at}


@router.post("/agent/ask", tags=["agent"], summary="Ask a question", description="The rules make every number; the AI only explains. Stores a run log for review.")
async def ask(body: AskRequest, db: Session = Depends(get_db)):
    p = get_plot(db, body.plot_id)
    plot = None
    if p is not None:
        soil = plot_soil(p)
        plot = {"name_en": p.name_en, "name_bn": p.name_bn, "land_type": p.land_type, "irrigation": p.irrigation,
                "soil": soil.__dict__ if soil else None}
    s = await run_in_threadpool(graph.ask, body.question, body.weights, body.language, plot)
    run = m.AgentRun(question=body.question, language=s["language"], route=s["route"], tools=s["tools"],
                     checks=s["checks"], answer=s["answer"], sources=s["sources"], used_llm=bool(s.get("used_llm")))
    db.add(run)
    db.commit()
    db.refresh(run)
    return _run_out(run)


@router.get("/agent/runs/{run_id}", tags=["agent"], summary="Get an agent run", description="The steps and checks of one answer. Read only.")
def agent_run(run_id: int, db: Session = Depends(get_db)):
    r = db.get(m.AgentRun, run_id)
    if r is None:
        raise HTTPException(404, "Run not found")
    return _run_out(r)


@router.post("/rl/propose", tags=["rl"], summary="Propose rotations", description="Exact search over rotations; the rules decide what is allowed. Writes nothing.")
def propose(body: ProposeRequest, db: Session = Depends(get_db)):
    p = get_plot(db, body.plot_id)
    land = body.land_type or (p.land_type if p else "medium-high")
    return rl.propose(land, p.irrigation if p else False, plot_soil(p), list(body.history), body.drop,
                      body.max_crops_per_year)


@router.get("/rl/policies", tags=["rl"], summary="RL policies", description="Offline RL experiment. Empty on the live server: plans come from the exact search at POST /rl/propose.")
def policies(db: Session = Depends(get_db)):
    rows = db.scalars(select(m.RLPolicy).order_by(m.RLPolicy.trained_at.desc())).all()
    return [{"name": r.name, "trained_at": r.trained_at, "episodes": r.episodes, "mean_reward": r.mean_reward,
             "baseline_reward": r.baseline_reward, "beats_baseline": r.mean_reward > r.baseline_reward,
             "note": r.note} for r in rows]


@router.get("/ml/baselines", tags=["ml"], summary="Simulated model comparison", description="Simulated scores (labels came from AgroOrbit's own rules). Not evidence of real accuracy. Read only.")
def ml_baselines():
    from app.config import ROOT
    path = ROOT / "ml_results.json"
    res = json.loads(path.read_text()) if path.exists() else None
    if res is None:
        return {"available": False, "note": "Comparison scores are not stored on the live server. See GET /ml/yield/metrics for the live yield model."}
    return {**res, "simulated": True,
            "label": "Simulated: labels came from AgroOrbit's own rules, so these scores are not evidence of real accuracy."}


def _yield_ready():
    if not yield_model.PATH.exists():
        raise HTTPException(404, "Yield model not trained. Run: python -m app.ml.train_yield")


@router.post("/ml/yield", tags=["ml"], summary="Yield estimate", description="Yield estimate for a crop and district from the yield model. Writes nothing.")
def ml_yield(body: YieldRequest):
    _yield_ready()
    try:
        return yield_model.estimate(body.district, body.crop)
    except KeyError:
        raise HTTPException(404, f"No {body.crop} yield data for district '{body.district}'")
    except yield_model.StaleModel as e:
        raise HTTPException(503, str(e))


@router.get("/ml/yield/metrics", tags=["ml"], summary="Yield model metrics", description="Test scores of the live yield model. Read only.")
def ml_yield_metrics():
    _yield_ready()
    return yield_model.metrics()


# Every sentence /health/leaf can return. No free text and no amounts, so it can never suggest a pesticide dose.
LEAF_TEXT = {
    "scope": "Rice leaves only. Other plants and objects are usually answered \"not a rice leaf\" or \"not sure\", but not always.",
    "advice_disease": "This is a photo estimate, not a diagnosis. Confirm with your local agriculture officer "
                      "before treating the crop.",
    "advice_healthy": "The leaf looks healthy in this photo. If other plants show spots or yellowing, ask your "
                      "local agriculture officer.",
    "advice_not_sure": "The model is not sure. Take a clear daylight photo of one rice leaf, or show the plant to "
                       "your local agriculture officer.",
    "advice_not_rice": "This does not look like a rice leaf. Take a clear daylight photo of one rice leaf.",
    "warning_experimental": "Experimental model: it has not met AgroOrbit's accuracy marks. Do not rely on it alone.",
    # Our caution, not a failed mark (docs/leaf-model.md section 11): v2 met the marks on a test that is not independent.
    "notice_experimental": "Experimental: not yet tested on independent farm photos.",
    "notice_experimental_bn": "পরীক্ষামূলক: স্বাধীনভাবে সংগ্রহ করা খামারের ছবিতে এখনও পরীক্ষা হয়নি।",
    # Added after the v1 test run (docs/leaf-model.md section 7): it confused these two on field photos.
    "confusion_blight": "Sheath blight or bacterial leaf blight: this model cannot tell them apart.",
    "confusion_blight_bn": "খোলপোড়া নাকি ব্যাকটেরিয়াজনিত পাতা পোড়া: এই মডেল দুটিকে আলাদা করতে পারে না।",
}
HEALTHY = "Healthy Rice Leaf"
NOT_RICE = "Not a Rice Leaf"
BLIGHTS = {"Sheath Blight", "Bacterial Leaf Blight"}


@router.post("/health/leaf", tags=["ml"], summary="Leaf photo check", description="Sample result from a leaf photo, not a diagnosis. Writes nothing.")
async def health_leaf(photo: UploadFile = File(...)):
    if photo.content_type not in PHOTO_TYPES:
        raise HTTPException(415, "Photo must be JPEG, PNG or WebP")
    blob = await photo.read(MAX_PHOTO + 1)  # kept in memory only, never stored
    if len(blob) > MAX_PHOTO:
        raise HTTPException(413, "Photo is larger than 10 MB")
    try:
        _, meta = leaf_model.load()
    except (FileNotFoundError, ImportError, ValueError):  # model missing, onnxruntime missing, or corrupt metadata
        raise HTTPException(503, "Leaf model is not available on this server")
    try:
        out = await run_in_threadpool(leaf_model.predict, blob)
    except ValueError:
        raise HTTPException(422, "Photo could not be read as an image")
    status = "ship" if meta.get("status") == "ship" else "experimental"
    advice = ("advice_not_sure" if out["not_sure"] else "advice_healthy" if out["label"] == HEALTHY
              else "advice_not_rice" if out["label"] == NOT_RICE else "advice_disease")
    body = {**out, "scope": LEAF_TEXT["scope"], "advice": LEAF_TEXT[advice],
            "model": {"version": meta["version"], "status": status}}
    if status == "experimental":
        body["warning"] = LEAF_TEXT["warning_experimental"]
    if meta.get("serve_as") == "experimental":
        body["model"]["served_as"] = "experimental"
        body["notice"] = {"en": LEAF_TEXT["notice_experimental"], "bn": LEAF_TEXT["notice_experimental_bn"]}
    if out["top3"] and out["top3"][0]["class"] in BLIGHTS:  # also when "not sure"
        body["confusion"] = {"en": LEAF_TEXT["confusion_blight"], "bn": LEAF_TEXT["confusion_blight_bn"]}
    return body
