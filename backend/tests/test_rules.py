"""The backend must agree with the live frontend (frontend/src/lib.ts)."""
import pytest

from app import data
from app.rules import engine

W = list(data.DEFAULT_WEIGHTS)
R = {r["id"]: r for r in data.ROTATIONS}


def test_sample_scores_match_frontend():
    got = {k: round(engine.score(r["scores"], W), 1) for k, r in R.items()}
    assert got == {"now": 58.2, "a": 82.6, "b": 77.3, "c": 68.2}


def test_twenty_percent_less_rain():
    a = engine.after(R["a"]["scores"], R["a"]["loss"], W, 20)
    c_loss = R["c"]["loss"][20]
    assert round(a, 1) == 76.6 and a > data.SAFE_LINE and c_loss == 17


def test_margin():
    assert engine.margin(R["a"]["scores"], R["a"]["loss"], W) == 20
    assert engine.margin(R["now"]["scores"], R["now"]["loss"], W) is None


def test_zero_weights():
    assert engine.score([80] * 5, [0] * 5) == 0


def test_place_matches_frontend():
    p = engine.place(["aman", "mung", "boro"])
    assert [(x.crop, x.start, x.end) for x in p] == [("aman", 1, 9), ("mung", 16, 21), ("boro", 37, 45)]
    assert engine.place(["aus", "aus", "aus"]) is None
    assert engine.first_misfit(["aus", "aus", "aus"]) == "aus"


def test_low_land_refuses_monsoon_rice():
    cr = engine.crop_result("aman", 1, "low")
    assert not cr.allowed and cr.checks[0].name == "land" and cr.checks[0].passed is False
    assert engine.crop_result("aman", 1, "high").allowed


def test_soil_needs_confirmed_report():
    unchecked = engine.crop_result("mung", 16, soil=engine.Soil(ph=4.5, confirmed=False))
    assert unchecked.checks[2].passed is None and unchecked.allowed
    acid = engine.crop_result("mung", 16, soil=engine.Soil(ph=4.5, confirmed=True))
    assert acid.checks[2].passed is False and not acid.allowed
    assert not engine.crop_result("boro", 13, irrigation=True, soil=engine.Soil(ph=6.5, texture="sand", confirmed=True)).allowed


def test_boro_without_irrigation_fails_water():
    cr = engine.crop_result("boro", 13, irrigation=False)
    assert cr.checks[1].passed is False
    assert engine.crop_result("boro", 13, irrigation=True).checks[1].passed


@pytest.mark.parametrize("crop", list(data.CROPS))
def test_more_drop_never_scores_higher(crop):
    cr = engine.crop_result(crop, data.CROPS[crop]["early"], irrigation=True)
    s = [engine.season_score(cr, W, d) for d in data.DROPS]
    assert s == sorted(s, reverse=True)
