"""Fills an empty database with the reference data. Safe to run more than once."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import data
from app.db import models as m
from app.db.session import SessionLocal, engine


def seed(db: Session) -> None:
    if db.scalar(select(m.Crop).limit(1)) is None:
        for cid, c in data.CROPS.items():
            db.add(m.Crop(id=cid, name_en=c["name_en"], name_bn=c["name_bn"], early_slot=c["early"], late_slot=c["late"],
                          length_slots=c["length"], water_need=c["water_need"], flood_tolerant=c["flood_tolerant"],
                          ph_min=c["ph_min"], ph_max=c["ph_max"], source=data.CROP_SOURCE))
    if db.scalar(select(m.ClimateYear).limit(1)) is None:
        cl = data.CLIMATE
        for i, r in enumerate(cl["rain"]):
            db.add(m.ClimateYear(location=cl["location"], year=cl["first_year"] + i, rain_mm=r, source=cl["source"]))
        for i, (r, w) in enumerate(zip(cl["month_rain"], cl["month_wetness"])):
            db.add(m.ClimateMonth(location=cl["location"], month=i + 1, rain_mm=r, soil_wetness=w, source=cl["source"]))
    if db.scalar(select(m.Rotation).limit(1)) is None:
        for r in data.ROTATIONS:
            row = m.Rotation(id=r["id"], name_en=r["name_en"], name_bn=r["name_bn"], crops=r["crops"], is_sample=True)
            row.scores = [m.RotationScore(factor=f[0], value=v, method="sample") for f, v in zip(data.FACTORS, r["scores"])]
            row.losses = [m.RotationLoss(drop=d, points=p, method="sample") for d, p in r["loss"].items()]
            db.add(row)
    if db.scalar(select(m.Plot).limit(1)) is None:
        for p in data.PLOTS:
            db.add(m.Plot(**p, is_sample=True))
    db.commit()


def init_db() -> dict:
    """Migrate (Alembic, never create_all) and seed. Returns the schema state."""
    from app.db.migrate import ensure
    state = ensure(engine)
    with SessionLocal() as db:
        seed(db)
    return state


if __name__ == "__main__":
    init_db()
    print("Database ready.")
