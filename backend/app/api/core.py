"""Health, crops, climate, rotations, plots, soil reports and plans."""
import uuid

from pydantic import ValidationError
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select, text
from sqlalchemy.orm import Session, selectinload

from app import data
from app.config import get_settings
from app.db import migrate, models as m
from app.db.session import get_db
from app.rules import engine
from app.storage import StorageError, get_storage
from app.schemas import (CropOut, MarginRequest, PlaceRequest, PlanIn, PlanOut, PlotIn, PlotOut, ScoreRequest, SoilOut,
                         SoilPatch)

router = APIRouter()
MAX_PHOTO = 10 * 1024 * 1024
PHOTO_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}


@router.get("/health", tags=["core"], summary="Server health", description="Reports whether the API and database are up. Read only.")
def health(db: Session = Depends(get_db)):
    db.execute(text("select 1"))
    s = get_settings()
    bind = db.get_bind()
    return {"status": "ok", "database": "ok", "database_kind": bind.dialect.name,  # sqlite or postgresql, never the URL
            "schema": migrate.state(bind)["schema"], "storage": s.storage_backend, "llm": s.has_llm,
            "tracing": bool(s.langsmith_api_key)}


@router.get("/crops", response_model=list[CropOut], tags=["core"], summary="List crops", description="The crops the rules know, with their seasons. Read only.")
def crops(db: Session = Depends(get_db)):
    return db.scalars(select(m.Crop)).all()


@router.get("/climate", tags=["core"], summary="Climate record", description="Yearly rain, and monthly rain and soil wetness, from NASA POWER, 1995-2024. Read only.")
def climate(db: Session = Depends(get_db)):
    years = db.scalars(select(m.ClimateYear).order_by(m.ClimateYear.year)).all()
    months = db.scalars(select(m.ClimateMonth).order_by(m.ClimateMonth.month)).all()
    return {"location": data.CLIMATE["location"], "source": data.CLIMATE["source"],
            "years": [{"year": y.year, "rain_mm": y.rain_mm} for y in years],
            "months": [{"month": x.month, "rain_mm": x.rain_mm, "soil_wetness": x.soil_wetness} for x in months]}


# --- rotations ------------------------------------------------------------------------------

def load_rotations(db: Session) -> list[dict]:
    rows = db.scalars(select(m.Rotation).options(selectinload(m.Rotation.scores), selectinload(m.Rotation.losses))).all()
    order = {f[0]: i for i, f in enumerate(data.FACTORS)}
    out = []
    for r in rows:
        sc = sorted(r.scores, key=lambda s: order[s.factor])
        out.append(dict(id=r.id, name_en=r.name_en, name_bn=r.name_bn, crops=r.crops, is_sample=r.is_sample,
                        scores=[s.value for s in sc], loss={x.drop: x.points for x in r.losses},
                        method="sample" if r.is_sample else (sc[0].method if sc else "rule")))
    return sorted(out, key=lambda r: ["now", "a", "b", "c"].index(r["id"]) if r["id"] in "now a b c".split() else 9)


def ranked(db: Session, weights: list[float], drop: int = 0) -> list[dict]:
    rows = load_rotations(db)
    for r in rows:
        r["score"] = round(engine.score(r["scores"], weights), 1)
        r["after"] = round(engine.after(r["scores"], r["loss"], weights, drop), 1)
        r["drop"] = drop
    return sorted(rows, key=lambda r: -r["after"])


def get_plot(db: Session, plot_id: int | None) -> m.Plot | None:
    if plot_id is None:
        return None
    p = db.get(m.Plot, plot_id)
    if p is None:
        raise HTTPException(404, "Plot not found")
    return p


def plot_soil(p: m.Plot | None) -> engine.Soil | None:
    if p is None:
        return None
    ok = [s for s in p.soil_reports if s.confirmed]
    if not ok:
        return None
    s = ok[-1]
    return engine.Soil(ph=s.ph, texture=s.texture, confirmed=True)


@router.get("/rotations", tags=["rotations"], summary="List rotations", description="The sample rotations with their scores. Read only.")
def rotations(db: Session = Depends(get_db)):
    return load_rotations(db)


@router.post("/rotations/score", tags=["rotations"], summary="Rank rotations", description="Scores the rotations with your priority weights and an optional rain drop. Writes nothing.")
def score_rotations(body: ScoreRequest, db: Session = Depends(get_db)):
    if not any(body.weights):
        raise HTTPException(422, "Every priority is at zero. Raise at least one.")
    out = ranked(db, body.weights, body.drop)
    p = get_plot(db, body.plot_id)
    if p is not None:  # add each rotation's rule checks for this plot; scores stay as stored
        soil = plot_soil(p)
        for r in out:
            rule = engine.rotation_rule(r["crops"], p.land_type, p.irrigation, soil)
            r["checks"] = [c for cr in rule["crops"] for c in cr["checks"]] if rule["fits"] else []
            r["allowed_on_plot"] = rule.get("allowed", False)
    return {"weights": body.weights, "drop": body.drop, "rotations": out}


@router.post("/rotations/place", tags=["rotations"], summary="Place crops in time", description="Places a crop sequence on the calendar. Writes nothing.")
def place(body: PlaceRequest):
    placed = engine.place(list(body.crops))
    if placed is None:
        bad = engine.first_misfit(list(body.crops))
        return {"fits": False, "misfit": bad, "message": f"{data.CROPS[bad]['name_en']} has no open season in two years."}
    return {"fits": True, "slots": data.SLOTS, "placed": [p.__dict__ for p in placed]}


@router.post("/rotations/margin", tags=["rotations"], summary="Safety margin", description="How far a rotation's score stays above a safe line with 10-40% less rain. Writes nothing.")
def margin(body: MarginRequest, db: Session = Depends(get_db)):
    if body.rotation_id:
        r = next((x for x in load_rotations(db) if x["id"] == body.rotation_id), None)
        if r is None:
            raise HTTPException(404, "Rotation not found")
        scores, loss, method = r["scores"], r["loss"], r["method"]
    elif body.crops:
        rule = engine.rotation_rule(list(body.crops))
        if not rule["fits"]:
            raise HTTPException(422, f"{rule['misfit']} does not fit in two years")
        scores, loss, method = rule["scores"], rule["loss"], "rule"
    else:
        raise HTTPException(422, "Give rotation_id or crops")
    return {"margin": engine.margin(scores, loss, body.weights, body.safe_line), "safe_line": body.safe_line,
            "after": {d: round(engine.after(scores, loss, body.weights, d), 1) for d in data.DROPS}, "method": method}


@router.post("/rotations/check", tags=["rotations"], summary="Rule check", description="Checks a crop sequence against land, water and soil rules, optionally for a plot. Writes nothing.")
def check_rotation(body: PlaceRequest, plot_id: int | None = None, db: Session = Depends(get_db)):
    """Rule scores and checks for any crop list, optionally on one plot."""
    p = get_plot(db, plot_id)
    return engine.rotation_rule(list(body.crops), p.land_type if p else "medium-high", p.irrigation if p else False, plot_soil(p))


# --- plots and soil -------------------------------------------------------------------------

@router.get("/plots", response_model=list[PlotOut], tags=["plots"], summary="List plots", description="All saved plots. Read only.")
def plots(db: Session = Depends(get_db)):
    return db.scalars(select(m.Plot).options(selectinload(m.Plot.soil_reports)).order_by(m.Plot.id)).all()


@router.post("/plots", response_model=PlotOut, status_code=201, tags=["plots"], summary="Add a plot", description="WRITES data: saves a new plot.")
def add_plot(body: PlotIn, db: Session = Depends(get_db)):
    p = m.Plot(**body.model_dump(exclude={"name_bn"}), name_bn=body.name_bn or body.name_en)
    db.add(p)
    db.commit()
    db.refresh(p)
    return p


@router.get("/plots/{plot_id}", response_model=PlotOut, tags=["plots"], summary="Get a plot", description="One plot with its land type, irrigation and soil. Read only.")
def plot(plot_id: int, db: Session = Depends(get_db)):
    return get_plot(db, plot_id)


@router.post("/plots/{plot_id}/soil", response_model=SoilOut, status_code=201, tags=["plots"], summary="Add a soil report", description="WRITES data: saves a soil report (pH and an optional photo) for a plot.")
async def add_soil(plot_id: int, photo: UploadFile | None = File(None), ph: float | None = Form(None),
                   organic_carbon: float | None = Form(None), texture: str | None = Form(None),
                   db: Session = Depends(get_db)):
    get_plot(db, plot_id)
    try:  # same limits as PATCH
        vals = SoilPatch(ph=ph, organic_carbon=organic_carbon, texture=texture)
    except ValidationError as e:
        raise HTTPException(422, e.errors(include_url=False, include_context=False))
    path = None
    if photo is not None and photo.filename:
        ext = PHOTO_TYPES.get(photo.content_type or "")
        if ext is None:
            raise HTTPException(415, "Photo must be JPEG, PNG or WebP")
        blob = await photo.read(MAX_PHOTO + 1)
        if len(blob) > MAX_PHOTO:
            raise HTTPException(413, "Photo is larger than 10 MB")
        try:  # fail the request rather than save a report whose photo was lost
            path = await get_storage().save(f"{uuid.uuid4().hex}{ext}", blob, photo.content_type)
        except StorageError:
            raise HTTPException(502, "Photo could not be stored. Try again.")
    r = m.SoilReport(plot_id=plot_id, photo_path=path, ph=vals.ph, organic_carbon=vals.organic_carbon,
                     texture=vals.texture, read_by="farmer", confirmed=False)
    db.add(r)
    db.commit()
    db.refresh(r)
    return r


@router.patch("/soil/{soil_id}", response_model=SoilOut, tags=["plots"], summary="Edit or confirm a soil report", description="WRITES data: changes or confirms a soil report.")
def patch_soil(soil_id: int, body: SoilPatch, db: Session = Depends(get_db)):
    r = db.get(m.SoilReport, soil_id)
    if r is None:
        raise HTTPException(404, "Soil report not found")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(r, k, v)
    if r.confirmed and r.ph is None:
        raise HTTPException(422, "Add a pH value before confirming")
    db.commit()
    db.refresh(r)
    return r


# --- plans ------------------------------------------------------------------------------------

@router.post("/plans", response_model=PlanOut, status_code=201, tags=["plans"], summary="Save a plan", description="WRITES data: saves a crop plan for a plot.")
def add_plan(body: PlanIn, db: Session = Depends(get_db)):
    get_plot(db, body.plot_id)
    if engine.place(list(body.crops)) is None:
        raise HTTPException(422, f"{engine.first_misfit(list(body.crops))} does not fit in two years")
    p = m.Plan(**body.model_dump())
    db.add(p)
    db.commit()
    db.refresh(p)
    return p


@router.get("/plans/{plan_id}", response_model=PlanOut, tags=["plans"], summary="Get a plan", description="One saved plan. Read only.")
def plan(plan_id: int, db: Session = Depends(get_db)):
    p = db.get(m.Plan, plan_id)
    if p is None:
        raise HTTPException(404, "Plan not found")
    return p


@router.get("/crops/next", tags=["core"], summary="What can I plant next", description="Crops by opening date for a plot, each allowed, risky or refused. Simplified calendar. Read only.")
def crops_next(plot_id: int | None = None, db: Session = Depends(get_db)):
    """What can be planted next on a plot, from today's date in Dhaka. Existing crop checks only."""
    p = get_plot(db, plot_id)
    today = engine.today_dhaka()
    return {"today": today.isoformat(), "slot": engine.slot_of(today),
            "plot": {"id": p.id, "name_en": p.name_en, "name_bn": p.name_bn} if p else None,
            "crops": engine.next_crops(p.land_type if p else "medium-high", p.irrigation if p else False, plot_soil(p), today)}
