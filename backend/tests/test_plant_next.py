from datetime import date

import pytest

from app.rules import engine


@pytest.mark.parametrize("d,slot", [
    (date(2026, 7, 1), 0), (date(2026, 7, 15), 0), (date(2026, 7, 16), 1), (date(2026, 12, 15), 10),
    (date(2026, 12, 21), 11), (date(2026, 12, 31), 11), (date(2027, 1, 1), 12), (date(2027, 2, 28), 15),
    (date(2027, 6, 30), 23),
])
def test_slot_of(d, slot):
    assert engine.slot_of(d) == slot


def test_slot_dates_month_and_year_ends():
    today = date(2026, 12, 21)
    assert engine.slot_dates(11, today) == (date(2026, 12, 16), date(2026, 12, 31))
    assert engine.slot_dates(12, today) == (date(2027, 1, 1), date(2027, 1, 15))
    assert engine.slot_dates(15, today) == (date(2027, 2, 16), date(2027, 2, 28))
    assert engine.slot_dates(15, date(2027, 12, 1)) == (date(2028, 2, 16), date(2028, 2, 29))  # leap year
    assert engine.slot_dates(23, date(2027, 6, 30)) == (date(2027, 6, 16), date(2027, 6, 30))
    assert engine.slot_dates(25, today) == (date(2027, 7, 16), date(2027, 7, 31))  # next crop year


def by_crop(rows):
    return {r["crop"]: r for r in rows}


def test_canal_plot_on_21_december():
    rows = engine.next_crops("medium-low", True, None, date(2026, 12, 21))
    assert [r["slot"] for r in rows] == sorted(r["slot"] for r in rows)
    c = by_crop(rows)
    assert c["wheat"]["open_now"] and c["wheat"]["closes"] == "2026-12-31" and c["wheat"]["allowed"]
    assert c["boro"]["opens"] == "2027-01-16" and c["boro"]["allowed"] and not c["boro"]["open_now"]
    assert c["mung"]["opens"] == "2027-03-01" and c["mung"]["allowed"]


def test_east_plot_on_21_december():
    c = by_crop(engine.next_crops("low", False, None, date(2026, 12, 21)))
    assert c["wheat"]["open_now"] and c["wheat"]["allowed"]
    assert c["mung"]["allowed"]
    assert not c["boro"]["allowed"] and any(k["name"] == "water" and k["passed"] is False for k in c["boro"]["checks"])
    assert not c["aman"]["allowed"] and any(k["name"] == "land" and k["passed"] is False for k in c["aman"]["checks"])
    assert all(k["reason_bn"] for r in c.values() for k in r["checks"])
    assert c["wheat"]["status"] == "risky" and "71%" in next(k["reason_en"] for k in c["wheat"]["checks"] if k["name"] == "water")
    assert c["boro"]["status"] == "refused" and c["aman"]["status"] == "refused"


def test_irrigated_plot_is_never_risky():
    rows = engine.next_crops("medium-low", True, None, date(2026, 12, 21))
    assert {r["status"] for r in rows} == {"allowed"}


def test_window_rolls_over_year_end():
    c = by_crop(engine.next_crops("medium-high", False, None, date(2027, 1, 1)))
    assert c["wheat"]["opens"] == "2027-11-16" and not c["wheat"]["open_now"]  # this season's window has closed


def test_crops_next_api(client, monkeypatch):
    monkeypatch.setattr(engine, "today_dhaka", lambda: date(2026, 12, 21))
    r = client.get("/crops/next?plot_id=4").json()
    assert r["today"] == "2026-12-21" and r["slot"] == 11 and r["plot"]["name_en"] == "East plot"
    assert by_crop(r["crops"])["wheat"]["open_now"]
    assert client.get("/crops/next?plot_id=999").status_code == 404
