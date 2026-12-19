# Data sources, licences and cleaning rules

This page records where AgroOrbit's training data comes from, what each source lets us do with it, and every rule used to clean it. The plan this follows is [AGROORBIT_ML_PLAN.md](AGROORBIT_ML_PLAN.md).

No raw data is committed. Raw files live in `backend/data/raw/` and Git ignores that folder. The only data in Git is in `backend/models/`: per-district averages, trend slopes, model coefficients and error quantiles derived from the sources below. Those files contain no raw rows.

## Sources

| # | Source | Licence or terms | Used for |
|---|---|---|---|
| 1 | FEWS NET Data Warehouse, `cropproductionfacts.csv`. Values come from Bangladesh Bureau of Statistics (BBS) publications. | FEWS NET requires attribution. Third-party data keeps its original source's terms, here BBS. **BBS reuse terms are unconfirmed.** No FEWS row carries a usage or licence field: every row has `source_document` = "Official agricultural statistics, Bangladesh" and `document_type` = "crop_final". | Wheat, mustard and mung yields; older Aus, Aman and Boro years |
| 2 | Islam (2026), *Growing-Season Climate and Rice Yield in Bangladesh*, replication data. Mendeley Data, doi:10.17632/h94z4ftts2.1 | CC BY 4.0 | Aus and Aman yields (BRRI, audited), crop years 2015-16 to 2023-24; CHIRPS rain and ERA5-Land temperature from 2015 |
| 3 | Bangladesh-rice-yield-prediction (notebook and CSV) | No separate terms; its rows are identical to #2 | Cross-check only: reproduce the published reference scores |
| 4 | Mumu & Karim (2026), *bd-boro-data-framework*, doi:10.5281/zenodo.23795046 | MIT (the code). Its values come from BBS Yearbooks, so the BBS caveat above applies. | Boro area and yield, harvest 2011 to 2025 |
| 5 | AgriClimateBD | CC BY 4.0 | Year-rule and value checks only. Not used for training. |
| 6 | Original Images, doi:10.17632/hx6f852hw4.2 | CC BY 4.0 | Leaf model training (Phase 8) |
| 7 | RiceLeafBD, doi:10.17632/kx9rx8p2mz.1 | CC BY 4.0 | Leaf model external test only (Phase 8) |
| W1 | CHIRPS v3.0 monthly, Climate Hazards Center, UC Santa Barbara (`data.chc.ucsb.edu/products/CHIRPS/v3.0/monthly/global/cogs/`) | Public; cite Funk et al. No account needed. | Weather step 1b: district rain 2003 to 2025 |
| W2 | NASA POWER monthly point API, `T2M` and `T2M_MAX` (community AG) | Public; cite NASA LaRC POWER. No account or key needed. | Weather step 1b: **temperature only**. POWER rain is never used. |
| W3 | geoBoundaries BGD ADM2, simplified (wmgeolab) | CC BY 4.0 | District polygons to average CHIRPS cells and find district centres for POWER |

How weather was fetched: `python -m app.ml.fetch_weather`. Each CHIRPS v3 monthly file is a cloud-optimised GeoTIFF on a 0.05° grid. Bangladesh fits in one 512 × 512 tile, so each month is one HTTP range request (about 300 MB for 2003-2025 in total, well under the 2 GB approved). The CHIRPS v2.0 monthly path returned 404. Dataset 2's CHIRPS values match CHIRPS v3 within about 1 % in July 2015 (Bhola about 5 %), so dataset 2 used v3 even though its README says v2.0.

The NASA POWER rain in `backend/app/data.py` shows a step in 2016 that is very likely an artefact. It is never used for training.

## Year rules

FEWS NET labels each row with a period year Y. Its meaning differs by crop, so no single shift is applied. Each rule was checked against an independent source, separately for each publication.

| Crop | Rule for FEWS period year Y | Evidence | Status |
|---|---|---|---|
| Boro | Crop year (Y-2)-(Y-1), harvested in Y-1 | Against dataset 4: "45 years Agriculture Statistics" 320/320 exact; Yearbooks 2017 128/128, 2018 64/64, 2019 64/64, 2020 62/62, 2021 64/64, 2022 64/64. Same against dataset 2. | Verified |
| Aman | Crop year (Y-1)-Y, harvested in Y-1 | Against dataset 2, Yearbooks 2016-2022: 63/64, then 64/64, 64/64, 64/64, 55/55, 64/64, 64/64 | Verified |
| Aus | Crop year (Y-1)-Y, harvested in Y-1 | Against dataset 2, Yearbooks 2016-2022: 64/64, 64/64, 64/64, 64/64, 60/62, 59/64, 60/64 | Verified |
| Wheat | Crop year (Y-1)-Y, harvested early in Y (no shift) | Against AgriClimateBD crop year 2020-21: FEWS period 2021 matches 52/55; every other period year matches at most 18/55 | Verified |
| Mustard | Assumed as wheat | AgriClimateBD vs FEWS 2022: 59/60. Cannot be cross-checked at 2021 because that year is corrupt, and the BBS yearbook site failed TLS verification. | **Unverified**: no weather model |
| Mung | Assumed as wheat | AgriClimateBD vs FEWS 2022: 48/56. Same gap as mustard. | **Unverified**: no weather model |

No crop year repeats under a shifted label between the "45 years" publication and the Yearbooks (at most 6/128 matches). There is no district reference for Aman, Aus or wheat before 2014, so their rule is assumed to hold for older years.

Every cleaned row stores `crop_year`, `harvest_year`, `source` and `publication`. Weather is joined by harvest year and actual growing months:

| Crop | Weather window |
|---|---|
| Aus | March to August of the harvest year |
| Aman | July to December of the harvest year |
| Boro | December of the previous year to May |
| Wheat | November of the previous year to March |

A season is used only when every month in its window has data.

## Cleaning rules

The rules were fixed before any model was fitted. `python -m app.ml.prepare_yield` applies them and prints the counts.

1. Use only 64-district rows. FEWS codes BD1983 and BD1984 are old greater districts, so they are dropped.
2. Some years under the new codes (BD1995, BD2010, BD2015) still hold only the 23 greater districts. A crop-year whose district names all belong to the greater-district list is dropped.
3. Drop rows marked not collected or with an empty value.
4. Drop mustard and mung for FEWS period 2021 entirely. The whole year is 5 to 7 times normal. 2019 is missing and is not filled.
5. Drop zero yields.
6. Drop yields above a fixed ceiling, in t/ha: Aman 6, Aus 6, Boro 8, wheat 6, mustard 2.5, mung 2.5. These ceilings sit above any real district average in Bangladesh. They catch unit and typing errors, not bad seasons, so a real flood or drought year stays in.
7. Exclude Chandpur Boro 2016-17 from every source. The yearbook area (110,467 ha against about 62,000 normally) is an error, and production is inflated with it. No corrected figure was found.
8. Where sources overlap, keep one row per district, crop and crop year. Aman and Aus: dataset 2, then FEWS. Boro: dataset 4, then dataset 2, then FEWS. Wheat, mustard and mung: FEWS only.

Recomputing yield as production divided by area also reproduces the corrupt values. Agreement between those numbers therefore does not prove a row is right, and no row was kept for that reason alone.

| Step | Rows |
|---|---|
| FEWS yield rows, six crops | 7,540 |
| Old greater districts (BD1983/BD1984) | −1,948 |
| Greater districts under new codes | −468 |
| Not collected or empty | −76 |
| Mustard and mung 2021 | −121 |
| Zero yield | −10 |
| Above ceiling (mung 9, mustard 6, wheat 1) | −16 |
| Known source error (Chandpur, one row in each of 3 sources) | −3 |
| Duplicate rows merged across sources | −2,225 |
| **Rows in the clean table** | **5,361** |

The greater-district crop-years dropped under new codes are Aman 2004-2006, Aus 2004-2006, Boro 2005-2007, mung 2008-2013 and mustard 2008-2013 (FEWS period years).

Rows entering the merge, by source: dataset 2 1,728; dataset 4 960; FEWS 5,395. Before merging, overlapping sources agreed (within rounding) on Aman ds2~FEWS 438/439, Aus 435/446, Boro ds2~ds4 576/576, ds2~FEWS 446/446 and ds4~FEWS 766/766.

Clean rows by crop: Aman 1,151; Aus 1,118; Boro 1,215; wheat 1,108; mustard 405; mung 364.

## Weather checks

**Rain.** CHIRPS v3 as fetched here matches dataset 2's CHIRPS almost exactly: correlation 0.9999 over 8,448 district-months, and 98.5 % of months within 5 %.

**NASA POWER temperature drifts. No served model uses it.** POWER and ERA5-Land monthly temperatures correlate at 0.976, but their difference is not stable. POWER minus ERA5-Land, averaged over districts, by year:

| Year | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| °C | +0.79 | +0.62 | +0.27 | +0.04 | +0.31 | −0.02 | +0.21 | +0.10 | +0.07 | −0.14 | −0.06 |

POWER's national yearly mean also shows a 3-year step of −0.58 °C around 2017. One of the two series drifts, and we cannot tell which. Wheat's Ridge model on the long history used POWER temperature, so it is not served. Wheat is served as a trend model without weather.

## Model selection

Full numbers are in `backend/models/yield_v1_metrics.json`. Produce them with `python -m app.ml.train_yield`.

**Reference.** Dataset 3's notebook reproduces exactly: leave-one-year-out RMSE 0.273 t/ha for the district average and 0.225 for Ridge. Two differences from our setup explain why our scores are lower. Their anomaly columns use each district's 2015-2024 mean, which includes the held-out year. Their baseline also has no trend.

**Validation.** Every model is scored two ways: leave one harvest year out (LOYO), and forward (train on earlier years, test each of the last 3 years). District means, trends, weather normals and scaling are fitted on training years only.

**Serving conditions.** Future weather is unknown, so Ridge is scored as served: rain and temperature anomalies are set to 0, which means the district's normal season computed from training years. Scored with the test year's *observed* weather instead, Ridge looks better than it can be in use. That score is kept only as an experiment:

| Aman | LOYO RMSE | Forward RMSE |
|---|---|---|
| District average | 0.225 | 0.283 |
| Average + trend | 0.177 | 0.186 |
| Ridge, observed weather (experiment) | 0.172 | 0.173 |
| Ridge, normal weather (as served) | 0.177 | 0.187 |

With normal weather Ridge is no better than the trend, so Aman is served as a trend model. Per-year errors are in the metrics file under `per_year_rmse`.

**Tie rule.** A more complex model is served only if it cuts RMSE by at least 2 % against every simpler model, in both validations. **This 2 % threshold was set after seeing the first results.** Under it mung becomes the district average: the trend improved RMSE by only 0.9 % (LOYO) and 1.3 % (forward).

**Target year and horizon.** Date rule: the endpoint predicts the crop's next harvest still ahead of the request date. A harvest counts as passed from the first day of its last harvest month: Aus August, Aman December, Boro May, Wheat March, Mustard February, Mung May (`yield_model.target_year`). Training and serving use the same function. The served file holds each district's estimate for 1 to 10 years after its last data year, and the request date picks one. Past 10 years the API answers 503 and asks for retraining. The model form was chosen at the horizon served on the training date (December 2026: the 2027 harvest for every crop). Because the latest data is several years old, models are also tested h = 1 to 5 years ahead. A test trains on years up to Y − h, whose last year must be exactly Y − h, and needs at least 3 training years. A horizon counts as tested with at least 2 test years.

Three trend forms are compared at the horizon actually served:
- the full trend
- a damped trend (φ = 0.8, fixed before testing)
- the trend up to the last data year, held flat

The form with the lowest error is used, but only if it beats the district average by 2 % at that horizon. When the requested horizon is longer than any tested horizon, the API uses the widest tested range and warns that it may be too narrow.

**Ranges.** The 80 % range is the 10th-90th percentile of errors at the tested horizon, under serving conditions. It is never narrower than the 1-year-ahead forward errors. Coverage is measured on each test year with the range rebuilt from the other years only. A range is stored for every tested horizon. A request uses the range at its horizon, or the next wider tested horizon when its own was not testable.

**Confidence.** `/ml/yield` returns `"confidence": "low"` with the reasons when any of these holds at the request's horizon:
- the harvest year of the source rows is unverified;
- the 80 % range was checked on fewer than 3 test years;
- the horizon is beyond the tested horizons;
- the RMSE as served is at least 20 % of the crop's mean yield.

Otherwise it returns `"normal"`. **The 20 % threshold was set after seeing the Phase 1 results.** No model was retuned for it. On the training date it marks wheat (RMSE 30 % of mean yield), mustard (unverified year, 2 test years, beyond tested) and mung (all four reasons) low. Aus, Aman and Boro are normal.

### Served models (Phase 1)

| Crop | Served model | Training years | Years ahead (tested) | RMSE as served, t/ha | Better than district average | 80 % range coverage (test years) |
|---|---|---|---|---|---|---|
| Aman | average + full trend | 2015-2023 | 4 (4) | 0.229 | 33.7 % | 0.83 (3) |
| Aus | average + damped trend | 2015-2023 | 4 (4) | 0.318 | 30.9 % | 0.72 (3) |
| Boro | average + full trend | 2016-2025 | 2 (2) | 0.273 | 20.2 % | 0.80 (6) |
| Wheat | trend held flat | 2004-2022 | 5 (5) | 0.681 | 17.0 % | 0.85 (12) |
| Mustard | trend held flat | 2014-2022 | 5 (4) | 0.193 | 8.6 % | 0.77 (2) |
| Mung | district average | 2014-2022 | 5 (4) | 0.247 | 0 % | 0.78 (2) |

No weather model is served. LightGBM and XGBoost never beat the simpler models (see `experiments_observed_weather`).

Known weaknesses:
- Aus coverage is 0.72 on 3 test years, so its range is probably too narrow.
- Mustard and mung coverage rests on 2 test years, too few to trust.
- Mustard and mung are served 5 years ahead but could be tested only up to 4.
- The mustard and mung harvest year could be off by one.
- Wheat errors 5 years ahead are large (0.68 t/ha), and its range is wide and skewed upward (−0.37 to +1.09 t/ha).
