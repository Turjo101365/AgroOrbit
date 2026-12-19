"""Fixed reference data, ported from frontend/src/data.ts so the API and the live site agree.

Rotation scores, rain losses and plots are SAMPLE values. Climate numbers are NASA POWER.
Crop water need, flood tolerance and pH limits are simplified planning values, to be checked
against BRRI and BARI guides.
"""
import statistics


DROPS = (0, 10, 20, 30, 40)
FACTORS = (("climate", "Climate", "জলবায়ু"), ("water", "Water", "পানি"), ("soil", "Soil", "মাটি"),
           ("fit", "Crop fit", "উপযোগিতা"), ("income", "Income", "আয়"))
DEFAULT_WEIGHTS = (25, 20, 25, 20, 10)
SAFE_LINE = 70
SLOTS = 48  # half-months over two years, counted from 1 July
LAND_TYPES = ("high", "medium-high", "medium-low", "low")

# early/late start and length are in half-months from 1 July (same as the frontend).
CROPS = {
    "aman": dict(name_en="Aman rice", name_bn="আমন ধান", early=1, late=3, length=8, water_need="medium",
                 flood_tolerant=False, ph_min=5.0, ph_max=7.5, base=82, income=70),
    "boro": dict(name_en="Boro rice", name_bn="বোরো ধান", early=13, late=15, length=8, water_need="high",
                 flood_tolerant=False, ph_min=5.0, ph_max=7.5, base=78, income=80),
    "aus": dict(name_en="Aus rice", name_bn="আউশ ধান", early=18, late=18, length=6, water_need="medium",
                flood_tolerant=False, ph_min=5.0, ph_max=7.5, base=70, income=60),
    "mustard": dict(name_en="Mustard", name_bn="সরিষা", early=9, late=10, length=6, water_need="low",
                    flood_tolerant=False, ph_min=5.5, ph_max=7.5, base=76, income=78),
    "mung": dict(name_en="Mungbean", name_bn="মুগডাল", early=16, late=18, length=5, water_need="low",
                 flood_tolerant=False, ph_min=6.0, ph_max=7.5, base=74, income=72),
    "wheat": dict(name_en="Wheat", name_bn="গম", early=9, late=11, length=8, water_need="medium",
                  flood_tolerant=False, ph_min=6.0, ph_max=7.5, base=68, income=74),
}
CROP_SOURCE = "Simplified calendar, AgroOrbit sample. To be checked against BRRI and BARI guides."

ROTATIONS = [
    dict(id="now", name_en="Current", name_bn="বর্তমান", crops=["boro", "aman", "boro"],
         scores=[62, 50, 35, 85, 70], loss={0: 0, 10: 3, 20: 9, 30: 20, 40: 34}),
    dict(id="a", name_en="Rotation A", name_bn="রোটেশন ক", crops=["aman", "mung", "boro"],
         scores=[80, 85, 88, 82, 72], loss={0: 0, 10: 2, 20: 6, 30: 18, 40: 34}),
    dict(id="b", name_en="Rotation B", name_bn="রোটেশন খ", crops=["aman", "mustard", "boro"],
         scores=[75, 65, 75, 90, 88], loss={0: 0, 10: 2, 20: 6, 30: 16, 40: 31}),
    dict(id="c", name_en="Rotation C", name_bn="রোটেশন গ", crops=["aman", "wheat", "mung"],
         scores=[58, 62, 78, 70, 78], loss={0: 0, 10: 7, 20: 17, 30: 28, 40: 40}),
]

PLOTS = [
    dict(name_en="North plot", name_bn="উত্তর জমি", area_ha=0.42, land_type="medium-high", irrigation=False, outline=[[0, 0], [205, 0], [180, 150], [0, 165]]),
    dict(name_en="Canal plot", name_bn="খালের জমি", area_ha=0.36, land_type="medium-low", irrigation=True, outline=[[217, 0], [440, 0], [408, 136], [192, 149]]),
    dict(name_en="Home plot", name_bn="বাড়ির জমি", area_ha=0.28, land_type="high", irrigation=True, outline=[[452, 0], [620, 0], [620, 122], [420, 135]]),
    dict(name_en="East plot", name_bn="পূর্ব জমি", area_ha=0.51, land_type="low", irrigation=False, outline=[[0, 177], [179, 162], [155, 340], [0, 340]]),
    dict(name_en="Road plot", name_bn="রাস্তার জমি", area_ha=0.33, land_type="medium-high", irrigation=False, outline=[[191, 161], [407, 148], [382, 340], [167, 340]]),
    dict(name_en="Pond plot", name_bn="পুকুর জমি", area_ha=0.24, land_type="medium-low", irrigation=True, outline=[[419, 147], [620, 134], [620, 340], [394, 340]]),
]

CLIMATE = dict(
    location="25.07 N, 91.40 E",
    source="NASA POWER, https://power.larc.nasa.gov/",
    first_year=1995,
    rain=[1844, 1535, 2255, 2751, 2284, 2989, 2788, 2909, 2839, 3330, 3064, 2580, 3328, 2307, 2681,
          3332, 2441, 2928, 2718, 2722, 3420, 5005, 7157, 4479, 5614, 6043, 4095, 5219, 4781, 5378],
    month_rain=[10, 29, 94, 313, 503, 696, 632, 558, 389, 233, 21, 16],
    month_wetness=[0.6, 0.53, 0.48, 0.55, 0.68, 0.83, 0.91, 0.93, 0.93, 0.89, 0.78, 0.69],
)


# Rain scenarios for the simulator and proposer (Phase 3). Calendar-year totals of CHIRPS v3.0 monthly rain,
# mean over the 133 cells of Sunamganj district, 2003-2025. Built from backend/data/raw (not committed).
# The website's CLIMATE figures above are not changed by this.
SCENARIO_RAIN = dict(
    source="CHIRPS v3.0 monthly, Sunamganj district mean, https://www.chc.ucsb.edu/data/chirps3",
    first_year=2003,
    rain=[5602, 6934, 6115, 5148, 6753, 5510, 5872, 6353, 5201, 6245, 5298, 5804, 5893, 5282, 7807, 5954,
          6758, 7007, 5066, 6037, 5718, 5770, 5412],
)


def rain_drops(rain: list[float]) -> list[int]:
    """Each year as a tested rain drop (0-40 %): its shortfall against the series median, to the nearest DROPS."""
    median = statistics.median(rain)
    return [min(DROPS, key=lambda d: abs(d - max(0.0, (median - r) / median * 100))) for r in rain]


def rain_drops_from_record() -> list[int]:
    """The old NASA POWER scenarios (1995-2024), kept for comparison."""
    return rain_drops(CLIMATE["rain"])
