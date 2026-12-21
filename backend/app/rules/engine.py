"""Rule engine. The only place scores are made. AI and RL may read these numbers, never change them.

score / after / ranked / margin / place are a direct port of frontend/src/lib.ts.
The crop checks (season, land, water, soil) are rule-of-thumb planning values, marked method="rule".
"""
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta, timezone

from app import data

FLOOD_SLOTS = {"low": range(0, 8), "medium-low": range(2, 6)}  # half-months under water each monsoon (Jul-Oct, Aug-Sep)
NEED_MM = {"high": 250, "medium": 100, "low": 40}              # water per month a crop wants
SOIL_MM = 60                                                   # water a fully wet soil adds per month
DRY_FAIL = 0.65                                                # below this share of need, no irrigation = refuse
LOSS_PER_PCT = {"high": (0.9, 0.45), "medium": (0.5, 0.25), "low": (0.15, 0.1)}  # (no irrigation, irrigation)
RICE = {"aman", "boro", "aus"}


# --- port of lib.ts ---------------------------------------------------------------------------

def score(scores: list[float], weights: list[float]) -> float:
    total = sum(weights)
    return sum(v * w for v, w in zip(scores, weights)) / total if total else 0.0


def after(scores: list[float], loss: dict[int, float], weights: list[float], drop: int) -> float:
    return max(0.0, score(scores, weights) - loss[drop])


def margin(scores: list[float], loss: dict[int, float], weights: list[float], line: float = data.SAFE_LINE) -> int | None:
    """Largest tested rain drop that stays at or above the safe line, or None if it is under already."""
    kept = None
    for d in data.DROPS:
        if after(scores, loss, weights, d) < line:
            break
        kept = d
    return kept


@dataclass
class Placed:
    crop: str
    start: int
    end: int


def place(crops: list[str], free: int = 0, horizon: int | None = None) -> list[Placed] | None:
    """Puts each crop in its next open season over two years. None when one does not fit."""
    out = []
    for crop in crops:
        start = next_start(crop, free, horizon)
        if start is None:
            return None
        free = start + data.CROPS[crop]["length"]
        out.append(Placed(crop, start, free))
    return out


def next_start(crop: str, free: int, horizon: int | None = None) -> int | None:
    c = data.CROPS[crop]
    for y in range(2):
        for s in range(c["early"] + 24 * y, c["late"] + 24 * y + 1):
            if s >= free and (horizon is None or s + c["length"] <= horizon):
                return s
    return None


def first_misfit(crops: list[str]) -> str | None:
    free = 0
    for crop in crops:
        s = next_start(crop, free)
        if s is None:
            return crop
        free = s + data.CROPS[crop]["length"]
    return None


# --- crop checks ------------------------------------------------------------------------------

@dataclass
class Check:
    name: str
    passed: bool | None  # None: could not check
    reason_en: str
    reason_bn: str


@dataclass
class Soil:
    ph: float | None = None
    texture: str | None = None
    confirmed: bool = False


@dataclass
class CropResult:
    crop: str
    start: int
    end: int
    factors: list[float]
    loss: dict[int, float]
    checks: list[Check] = field(default_factory=list)

    @property
    def allowed(self) -> bool:
        return all(c.passed is not False for c in self.checks)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["allowed"] = self.allowed
        return d


def month_of(slot: int) -> int:
    """Calendar month 1-12 for a half-month slot counted from 1 July."""
    return (6 + (slot // 2) % 12) % 12 + 1


def season_rain(start: int, end: int, drop: int = 0) -> float:
    months = [data.CLIMATE["month_rain"][month_of(s) - 1] for s in range(start, end)]
    return sum(months) / len(months) * (1 - drop / 100)


def season_water(crop: str, start: int, end: int, drop: int = 0) -> float:
    """Share of the crop's monthly need met by rain plus soil moisture, month by month (0-1)."""
    need = NEED_MM[data.CROPS[crop]["water_need"]]
    got = []
    for s in range(start, end):
        i = month_of(s) - 1
        w = data.CLIMATE["month_rain"][i] * (1 - drop / 100) + SOIL_MM * data.CLIMATE["month_wetness"][i]
        got.append(min(need, w) / need)
    return sum(got) / len(got)


def land_check(crop: str, start: int, end: int, land_type: str) -> Check:
    c = data.CROPS[crop]
    wet = FLOOD_SLOTS.get(land_type, range(0))
    flooded = any((s % 24) in wet for s in range(start, end))
    shallow_ok = land_type == "medium-low" and crop in RICE  # transplanted rice stands shallow monsoon water
    if flooded and not c["flood_tolerant"] and not shallow_ok:
        return Check("land", False, f"{c['name_en']} would be under monsoon flood on {land_type} land.",
                     f"{c['name_bn']} বর্ষার বন্যায় ডুবে যাবে।")
    if flooded:
        return Check("land", True, f"{land_type.capitalize()} land takes shallow monsoon water, which rice stands.",
                     "জমিতে বর্ষায় অল্প পানি ওঠে, ধান তা সহ্য করে।")
    return Check("land", True, f"{land_type.capitalize()} land is clear of flood in this season.", "এই মৌসুমে জমি বন্যামুক্ত।")


def water_check(crop: str, start: int, end: int, irrigation: bool, drop: int = 0) -> tuple[Check, float]:
    c = data.CROPS[crop]
    ratio = season_water(crop, start, end, drop)
    pct = round(ratio * 100)
    if ratio >= 0.95:
        return Check("water", True, f"Rain and soil moisture cover about {pct}% of the need.",
                     f"বৃষ্টি ও মাটির আর্দ্রতা প্রয়োজনের প্রায় {pct}% মেটায়।"), 100.0
    if irrigation:
        return Check("water", True, f"Rain and soil moisture cover about {pct}% of the need; irrigation covers the rest.",
                     f"বৃষ্টি ও মাটির আর্দ্রতা প্রয়োজনের প্রায় {pct}% মেটায়; বাকিটা সেচে।"), 60 + 40 * ratio
    if ratio < DRY_FAIL:
        return Check("water", False, f"Rain and soil moisture cover only about {pct}% of what {c['name_en']} needs, and there is no irrigation.",
                     f"বৃষ্টি ও মাটির আর্দ্রতা {c['name_bn']}-এর প্রয়োজনের মাত্র {pct}% মেটায়, সেচ নেই।"), 100 * ratio
    return Check("water", True, f"Rain and soil moisture cover about {pct}% of the need; yield may fall without irrigation.",
                 f"বৃষ্টি ও মাটির আর্দ্রতা প্রয়োজনের প্রায় {pct}% মেটায়; সেচ ছাড়া ফলন কমতে পারে।"), 100 * ratio


def soil_check(crop: str, soil: Soil | None) -> tuple[Check, float]:
    c = data.CROPS[crop]
    if soil is None or not soil.confirmed or soil.ph is None:
        return Check("soil", None, "No confirmed soil report, so soil was not checked.",
                     "নিশ্চিত মাটি পরীক্ষার রিপোর্ট নেই, তাই মাটি যাচাই হয়নি।"), 70.0
    if not c["ph_min"] <= soil.ph <= c["ph_max"]:
        return Check("soil", False, f"pH {soil.ph} is outside {c['ph_min']}-{c['ph_max']} for {c['name_en']}.",
                     f"pH {soil.ph}, {c['name_bn']}-এর জন্য {c['ph_min']}-{c['ph_max']} সীমার বাইরে।"), 30.0
    if crop in RICE and soil.texture == "sand":
        return Check("soil", False, "Sandy soil does not hold water for rice.", "বেলে মাটি ধানের জন্য পানি ধরে রাখে না।"), 35.0
    mid = (c["ph_min"] + c["ph_max"]) / 2
    return Check("soil", True, f"pH {soil.ph} suits {c['name_en']}.", f"pH {soil.ph} {c['name_bn']}-এর উপযোগী।"), 95 - 10 * abs(soil.ph - mid)


def crop_result(crop: str, start: int, land_type: str = "medium-high", irrigation: bool = False, soil: Soil | None = None) -> CropResult:
    c = data.CROPS[crop]
    end = start + c["length"]
    land = land_check(crop, start, end, land_type)
    water, water_score = water_check(crop, start, end, irrigation)
    soil_c, soil_score = soil_check(crop, soil)
    fit = 100.0 if land.passed else 0.0
    slope = LOSS_PER_PCT[c["water_need"]][1 if irrigation else 0]
    rain_share = season_water(crop, start, end)  # crops that live on irrigation depend less on rain
    loss = {d: round(d * slope * rain_share, 1) for d in data.DROPS}
    factors = [float(c["base"]), round(water_score, 1), round(soil_score, 1), fit, float(c["income"])]
    return CropResult(crop, start, end, factors, loss, [land, water, soil_c])


def season_score(cr: CropResult, weights: list[float], drop: int = 0) -> float:
    return after(cr.factors, cr.loss, weights, drop)


def rotation_rule(crops: list[str], land_type: str = "medium-high", irrigation: bool = False, soil: Soil | None = None) -> dict:
    """Factor scores and losses for any crop list, from the crop checks. method='rule'."""
    placed = place(crops)
    if placed is None:
        bad = first_misfit(crops)
        return dict(fits=False, misfit=bad, crops=[], scores=None, loss=None, method="rule")
    res = [crop_result(p.crop, p.start, land_type, irrigation, soil) for p in placed]
    n = len(res)
    scores = [round(sum(r.factors[i] for r in res) / n, 1) for i in range(5)]
    loss = {d: round(sum(r.loss[d] for r in res) / n, 1) for d in data.DROPS}
    return dict(fits=True, misfit=None, crops=[r.to_dict() for r in res], scores=scores, loss=loss, method="rule",
                allowed=all(r.allowed for r in res))


# --- planting calendar ------------------------------------------------------------------------

DHAKA = timezone(timedelta(hours=6))  # Bangladesh has no daylight saving


def today_dhaka() -> date:
    return datetime.now(DHAKA).date()


def slot_of(d: date) -> int:
    """Half-month slot 0-23 counted from 1 July: 1-15 is the first half, 16-end the second."""
    return ((d.month - 7) % 12) * 2 + (1 if d.day >= 16 else 0)


def slot_dates(slot: int, today: date) -> tuple[date, date]:
    """First and last calendar day of a slot, counted from the crop year (from 1 July) that holds today."""
    year0 = today.year if today.month >= 7 else today.year - 1
    months = 6 + slot // 2  # months from 1 January of year0
    y, mo = year0 + months // 12, months % 12 + 1
    if slot % 2 == 0:
        return date(y, mo, 1), date(y, mo, 15)
    nxt = date(y + mo // 12, mo % 12 + 1, 1)
    return date(y, mo, 16), nxt - timedelta(days=1)


def next_crops(land_type: str, irrigation: bool, soil: Soil | None, today: date) -> list[dict]:
    """Each crop's next planting window from today, with the existing crop checks. No new scores."""
    now = slot_of(today)
    out = []
    for crop, c in data.CROPS.items():
        start = next_start(crop, now)
        if start is None:
            continue
        last = c["late"] + 24 * ((start - c["early"]) // 24)  # late slot of the same window
        r = crop_result(crop, start, land_type, irrigation, soil)
        dry = not irrigation and season_water(crop, start, start + c["length"]) < 0.95
        status = "refused" if not r.allowed else "risky" if dry else "allowed"
        out.append(dict(crop=crop, name_en=c["name_en"], name_bn=c["name_bn"], slot=start,
                        opens=slot_dates(start, today)[0].isoformat(), closes=slot_dates(last, today)[1].isoformat(),
                        open_now=start == now, allowed=r.allowed, status=status, checks=[asdict(k) for k in r.checks]))
    return sorted(out, key=lambda x: x["slot"])
