# Exact rotation search (Phases 3 and 3b)

`POST /rl/propose` uses an exact search over the farm simulator instead of RL. The response says `"policy": "exact_search"` and `"method": "exact_search"`. RL training (`app/rl/agents.py`, `app/rl/train.py`) stays as an offline experiment, which the API does not use. **All results are simulated, not field results.** The rule engine's rotation scores and rain losses are sample values, so every number here compares methods inside the simulator.

## Summary

Every method below is compared under the same crops-per-year limit, on the same 300 farms. The fixed rotations skip a refused crop, and the best fixed rotation is chosen on 300 other seeds.

- **Against the best fixed rotation (Aman-Mustard-Boro), the advantage is small.**
  - 2 crops a year: +0.065 on average (2.0%). Better on 92 farms, equal on 208, worse on none.
  - 3 crops a year: +0.096 (2.2%). Better on 252, equal on 48, worse on none.
  - Where it wins it mostly uses the same number of crops or fewer (80 of 92 farms at 2 a year), so the gain comes from crop choice and timing.
- **Against the fair greedy (it knows only the scenario average), the gain is larger, and mostly from more crops.**
  - 2 crops a year: +0.25; better on 115 farms, 85 of them with more crops and a lower score per crop.
  - 3 crops a year: +0.91; better on 241 farms, 211 of them with more crops and a lower score per crop.
- The search is never worse than any rain-blind baseline on its own objective. It is worse than the rain-seeing greedy on 20 farms, which is expected: that method sees each season's rain before choosing.
- The Phase 3 claims (exact 4.51 against fixed rotations at 3.69 or 1.24) relied on fixed rotations that got stuck, and on no limit on crops per year. They are withdrawn.

## 1. The fixed-rotation baseline was stuck

`env.run_fixed` only moves to the next crop once the wanted crop is planted. When a crop is refused on a farm, the rotation waits for it and leaves the land fallow for the whole plan. With the old POWER scenarios, Boro-Aman-Boro planted nothing on 129 of 300 farms, and each Aman-first rotation on 66. (Planting does not depend on rain, so the counts are the same with CHIRPS.)

The **skip version** (`search.fixed_actions(..., skip=True)`) skips a refused crop and plants the next allowed crop in the rotation's order. Aman-Boro was added as a repeating yearly rotation, because Boro-Aman-Boro repeats as Boro, Boro.

All claims use the skip versions. Original and skip side by side (300 farms):

| Rotation | Limit | Original: score, crops, farms with no crop | Skip version: score, crops, farms with no crop |
|---|---|---|---|
| Boro-Aman-Boro | 2 | 1.24, 1.46, 129 | 2.13, 2.59, 28 |
| Aman-Mung-Boro | 2 | 1.71, 2.00, 66 | 2.58, 3.03, 18 |
| Aman-Mustard-Boro | 2 | 1.87, 2.19, 66 | 3.24, 3.75, 15 |
| Aman-Wheat-Mung | 2 | 1.25, 1.46, 66 | 2.69, 3.19, 30 |
| Aman-Boro | 2 | 2.65, 3.12, 66 | 2.52, 3.04, 28 |
| Boro-Aman-Boro | 3 | 1.24, 1.46, 129 | 2.13, 2.59, 28 |
| Aman-Mung-Boro | 3 | 1.71, 2.00, 66 | 2.58, 3.03, 18 |
| Aman-Mustard-Boro | 3 | 3.69, 4.30, 66 | 4.42, 5.16, 15 |
| Aman-Wheat-Mung | 3 | 2.11, 2.48, 66 | 3.27, 3.87, 30 |
| Aman-Boro | 3 | 2.65, 3.12, 66 | 2.52, 3.04, 28 |

Skipping is not always better: for Aman-Boro the original scores higher. Planting the next crop in the list can take a slot that the wanted crop would have used later.

## 2. Crops per year

`max_crops_per_year` (integer 1-3, default 2; the farmer may raise it to 3) caps the crops planted in each crop year.

- **Crop year:** 1 July to 30 June. A crop belongs to the crop year in which it is planted (`start_slot // 24`), the same year whose rain drop it gets.
  - Aus is harvested at slot 24, the first slot of the next year, but counts for the year it was planted.
  - A crop planted at slot 20 and harvested at slot 28 counts only for year 0. In this crop calendar no crop crosses the boundary, so the test uses a changed calendar to check it.
- **History:** crops from the farmer's history that fall in the plan's first crop year count toward its limit.
- **Where the limit is applied:** in the simulator's action mask (`FarmEnv(max_crops_per_year=...)`) and inside the search's state (free slot, last crop, crop year, crops planted that year). It is not a filter afterwards.
- **API:** the limit is optional. Without it, `/rl/propose` uses 2, and the response gives `max_crops_per_year`.

## 3. Proof that the search is exact

`tests/test_search.py` plays every legal action sequence through `FarmEnv` itself, under every pair of rain years, with the limit in the simulator's own mask. It checks that the search returns the best average and the same tie-broken plan.

- No limit: 9 cases, up to the full two-year plan (2,087 sequences).
- Limits 1, 2 and 3, including full two-year plans, a crop already planted this year, and a crop that crosses the year boundary.
- Fixed drops of 0, 20 and 40 %.
- A forced tie, no allowed crop, and crops that cannot finish before the plan ends.

All pass. Ties always go to the plan whose action list comes first (aman, boro, aus, mustard, mung, wheat, fallow last).

## 4. Results on the 300 RL evaluation seeds

- **Scoring seeds:** the same as `app/rl/train.py` (900000-900299).
- **Choosing the best fixed rotation:** a different set of seeds (800000-800299). Aman-Mustard-Boro, skip version, won at both limits.
- **Columns:**
  - Score: averaged over all pairs of past rain years, which is what the search maximises.
  - Drawn rain: the score under the seed's own drawn years.
  - Worst of the 23 past years: each of the two plan years may get any past year's rain.
- **Rebuild:** `python -m app.rl.compare` writes `backend/models/rotation_search_v1.json`.

### 2 crops a year (default)

| Method | Score (objective) | Drawn rain | Worst of the 23 past years | Crops | Score per crop |
|---|---|---|---|---|---|
| **Exact search** | 3.31 | 3.31 | 3.25 | 3.81 | 0.87 |
| Greedy, scenario average only (fair) | 3.06 | 3.06 | 3.01 | 3.53 | 0.87 |
| Best fixed rotation: Aman-Mustard-Boro, skip version | 3.24 | 3.24 | 3.18 | 3.75 | 0.86 |
| Boro-Aman-Boro, skip version | 2.13 | 2.13 | 2.07 | 2.59 | 0.82 |
| Aman-Boro, skip version | 2.52 | 2.52 | 2.44 | 3.04 | 0.83 |
| Greedy that sees each season's rain (unfair reference) | 3.15 | 3.14 | 2.67 | 3.64 | 0.87 |

| Exact search against | Better | Equal | Worse | Mean gain | Better, with more crops (of these, lower score per crop) | Better with same or fewer crops |
|---|---|---|---|---|---|---|
| Greedy, scenario average only (fair) | 115 | 185 | 0 | +0.251 | 85 (85 lower) | 30 |
| Best fixed rotation: Aman-Mustard-Boro, skip version | 92 | 208 | 0 | +0.065 | 12 (0 lower) | 80 |
| Boro-Aman-Boro, skip version | 292 | 8 | 0 | +1.176 | 287 (0 lower) | 5 |
| Aman-Boro, skip version | 292 | 8 | 0 | +0.789 | 154 (0 lower) | 138 |
| Greedy that sees each season's rain (unfair reference) | 241 | 39 | 20 | +0.156 | 211 (211 lower) | 30 |

| Land / water | Farms | Exact: score (crops; per crop; worst) | Greedy fair | Best fixed (b, skip) | Exact vs best fixed: better / equal / worse, mean gain | Exact vs greedy fair: better / equal / worse, mean gain |
|---|---|---|---|---|---|---|
| high / irrigated | 44 | 3.40 (3.9; 0.87; 3.35) | 3.10 (3.6; 0.87; 3.05) | 3.40 (3.9; 0.87; 3.35) | 7 / 37 / 0, +0.00 | 22 / 22 / 0, +0.31 |
| high / rainfed | 37 | 3.18 (3.7; 0.86; 3.11) | 2.79 (3.2; 0.87; 2.73) | 3.15 (3.6; 0.86; 3.07) | 9 / 28 / 0, +0.03 | 17 / 20 / 0, +0.39 |
| low / irrigated | 40 | 3.05 (3.5; 0.86; 3.02) | 3.05 (3.5; 0.86; 3.01) | 3.02 (3.5; 0.85; 2.96) | 28 / 12 / 0, +0.03 | 5 / 35 / 0, +0.00 |
| low / rainfed | 21 | 2.68 (3.1; 0.85; 2.63) | 2.63 (3.1; 0.84; 2.58) | 2.08 (2.5; 0.84; 2.01) | 20 / 1 / 0, +0.60 | 7 / 14 / 0, +0.05 |
| medium-high / irrigated | 49 | 3.50 (4.0; 0.87; 3.44) | 3.18 (3.7; 0.87; 3.14) | 3.49 (4.0; 0.87; 3.44) | 8 / 41 / 0, +0.00 | 25 / 24 / 0, +0.31 |
| medium-high / rainfed | 36 | 3.48 (4.0; 0.87; 3.40) | 3.05 (3.5; 0.87; 2.99) | 3.48 (4.0; 0.87; 3.39) | 8 / 28 / 0, +0.00 | 18 / 18 / 0, +0.43 |
| medium-low / irrigated | 41 | 3.47 (4.0; 0.87; 3.42) | 3.34 (3.9; 0.87; 3.29) | 3.47 (4.0; 0.87; 3.42) | 3 / 38 / 0, +0.00 | 9 / 32 / 0, +0.13 |
| medium-low / rainfed | 32 | 3.37 (3.9; 0.87; 3.29) | 3.05 (3.5; 0.87; 2.98) | 3.24 (3.8; 0.86; 3.16) | 9 / 23 / 0, +0.12 | 12 / 20 / 0, +0.32 |

### 3 crops a year

| Method | Score (objective) | Drawn rain | Worst of the 23 past years | Crops | Score per crop |
|---|---|---|---|---|---|
| **Exact search** | 4.51 | 4.51 | 4.43 | 5.22 | 0.86 |
| Greedy, scenario average only (fair) | 3.60 | 3.60 | 3.54 | 4.16 | 0.86 |
| Best fixed rotation: Aman-Mustard-Boro, skip version | 4.42 | 4.42 | 4.30 | 5.16 | 0.86 |
| Boro-Aman-Boro, skip version | 2.13 | 2.13 | 2.07 | 2.59 | 0.82 |
| Aman-Boro, skip version | 2.52 | 2.52 | 2.44 | 3.04 | 0.83 |
| Greedy that sees each season's rain (unfair reference) | 3.73 | 3.70 | 3.25 | 4.30 | 0.87 |

| Exact search against | Better | Equal | Worse | Mean gain | Better, with more crops (of these, lower score per crop) | Better with same or fewer crops |
|---|---|---|---|---|---|---|
| Greedy, scenario average only (fair) | 241 | 59 | 0 | +0.915 | 211 (211 lower) | 30 |
| Best fixed rotation: Aman-Mustard-Boro, skip version | 252 | 48 | 0 | +0.096 | 12 (0 lower) | 240 |
| Boro-Aman-Boro, skip version | 292 | 8 | 0 | +2.382 | 287 (0 lower) | 5 |
| Aman-Boro, skip version | 292 | 8 | 0 | +1.995 | 269 (0 lower) | 23 |
| Greedy that sees each season's rain (unfair reference) | 241 | 39 | 20 | +0.786 | 211 (211 lower) | 30 |

| Land / water | Farms | Exact: score (crops; per crop; worst) | Greedy fair | Best fixed (b, skip) | Exact vs best fixed: better / equal / worse, mean gain | Exact vs greedy fair: better / equal / worse, mean gain |
|---|---|---|---|---|---|---|
| high / irrigated | 44 | 4.81 (5.5; 0.87; 4.74) | 3.80 (4.4; 0.87; 3.75) | 4.79 (5.5; 0.86; 4.70) | 37 / 7 / 0, +0.02 | 43 / 1 / 0, +1.01 |
| high / rainfed | 37 | 4.70 (5.5; 0.86; 4.59) | 3.36 (3.9; 0.86; 3.29) | 4.60 (5.4; 0.85; 4.43) | 34 / 3 / 0, +0.10 | 33 / 4 / 0, +1.34 |
| low / irrigated | 40 | 3.05 (3.5; 0.86; 3.02) | 3.05 (3.5; 0.86; 3.01) | 3.02 (3.5; 0.85; 2.96) | 28 / 12 / 0, +0.03 | 5 / 35 / 0, +0.00 |
| low / rainfed | 21 | 2.68 (3.1; 0.85; 2.63) | 2.63 (3.1; 0.84; 2.58) | 2.08 (2.5; 0.84; 2.01) | 20 / 1 / 0, +0.60 | 7 / 14 / 0, +0.05 |
| medium-high / irrigated | 49 | 4.94 (5.7; 0.87; 4.87) | 3.91 (4.5; 0.87; 3.85) | 4.92 (5.7; 0.87; 4.83) | 39 / 10 / 0, +0.02 | 49 / 0 / 0, +1.04 |
| medium-high / rainfed | 36 | 5.19 (6.0; 0.86; 5.08) | 3.71 (4.3; 0.87; 3.64) | 5.11 (6.0; 0.85; 4.92) | 36 / 0 / 0, +0.08 | 36 / 0 / 0, +1.48 |
| medium-low / irrigated | 41 | 5.06 (5.9; 0.86; 4.98) | 4.13 (4.8; 0.86; 4.07) | 5.04 (5.9; 0.86; 4.95) | 27 / 14 / 0, +0.01 | 41 / 0 / 0, +0.92 |
| medium-low / rainfed | 32 | 4.81 (5.6; 0.86; 4.69) | 3.63 (4.2; 0.87; 3.55) | 4.63 (5.4; 0.85; 4.46) | 31 / 1 / 0, +0.18 | 27 / 5 / 0, +1.18 |

On low land the search, the greedy and the rain-seeing greedy are nearly equal, because few crops are allowed there.

## 5. Time between harvest and the next planting

The simulator lets a crop start in the same half-month as the previous harvest. The search uses this often:

| Limit | Crop changes | With no gap | Mean gap (half-months) | Plans with 2+ crops | Plans with at least one no-gap change |
|---|---|---|---|---|---|
| 2 | 852 | 400 (47%) | 3.95 | 292 | 200 |
| 3 | 1274 | 502 (39%) | 1.83 | 292 | 221 |

We have not invented a minimum gap. It is a question in `docs/expert-review.md`. If experts give one, it should go into the simulator and the search together.

## 6. Rain scenarios

### Yearly drops, as the simulator uses them

| | Old | New |
|---|---|---|
| Source | NASA POWER, point 25.07 N 91.40 E | CHIRPS v3.0 monthly, Sunamganj district mean (133 cells) |
| Years | 1995-2024 (30) | 2003-2025 (23) |
| Median yearly rain | 2,959 mm | 5,872 mm |
| 0 % drop | 18 years | 16 years |
| 10 % drop | 6 | 7 |
| 20 % drop | 4 | 0 |
| 40 % drop | 2 | 0 |

Yearly totals, mm:

| Year | 2003 | 2004 | 2005 | 2006 | 2007 | 2008 | 2009 | 2010 | 2011 | 2012 | 2013 | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| POWER | 2839 | 3330 | 3064 | 2580 | 3328 | 2307 | 2681 | 3332 | 2441 | 2928 | 2718 | 2722 | 3420 | 5005 | 7157 | 4479 | 5614 | 6043 | 4095 | 5219 | 4781 | 5378 | - |
| CHIRPS | 5602 | 6934 | 6115 | 5148 | 6753 | 5510 | 5872 | 6353 | 5201 | 6245 | 5298 | 5804 | 5893 | 5282 | 7807 | 5954 | 6758 | 7007 | 5066 | 6037 | 5718 | 5770 | 5412 |

The POWER series has a step in 2016. Before 2016 it reads about half of CHIRPS; from 2016 the two roughly agree. All of its 20 % and 40 % drops come from years before 2016, so they reflect that step rather than real dry years. This matches the POWER drift in `docs/data-sources.md`. CHIRPS is the source that passed the Phase 1 checks, so the simulator and the proposer now use it (`data.SCENARIO_RAIN`).

**The website's climate numbers and charts (`data.CLIMATE`, still POWER) are not changed.** Changing them needs your approval.

### Growing-season drops (report only, simulator unchanged)

Each crop's season runs from its earliest planting to its latest harvest in the crop calendar, in each crop year (July to June). The drop is that season's rain against its own median, by the same method. Rajshahi is included as a drought-prone district. Rebuild with `python -m app.rl.rain_report` (`backend/models/rain_scenarios_report.json`).

| District | Period | Months | Median rain, mm | Years | Drop 0 / 10 / 20 / 30 / 40 % | Largest shortfall |
|---|---|---|---|---|---|---|
| Sunamganj | Calendar year (as the simulator) | Jan-Dec | 5,872 | 23 | 16 / 7 / 0 / 0 / 0 | 13.7 % |
| Sunamganj | Aman rice season | Jul-Dec | 3,510 | 23 | 14 / 4 / 4 / 1 / 0 | 31.0 % |
| Sunamganj | Boro rice season | Jan-Jun | 2,450 | 22 | 15 / 5 / 2 / 0 / 0 | 23.3 % |
| Sunamganj | Aus rice season | Apr-Jun | 2,317 | 22 | 15 / 5 / 1 / 1 / 0 | 27.4 % |
| Sunamganj | Mustard season | Nov-Feb | 54 | 22 | 12 / 3 / 1 / 2 / 4 | 47.2 % |
| Sunamganj | Mungbean season | Mar-Jun | 2,412 | 22 | 15 / 5 / 2 / 0 / 0 | 25.0 % |
| Sunamganj | Wheat season | Nov-Apr | 488 | 22 | 11 / 3 / 2 / 3 / 3 | 45.8 % |
| Rajshahi | Calendar year (as the simulator) | Jan-Dec | 1,492 | 23 | 13 / 7 / 3 / 0 / 0 | 22.3 % |
| Rajshahi | Aman rice season | Jul-Dec | 995 | 23 | 14 / 4 / 3 / 2 / 0 | 33.7 % |
| Rajshahi | Boro rice season | Jan-Jun | 530 | 22 | 12 / 3 / 3 / 3 / 1 | 38.2 % |
| Rajshahi | Aus rice season | Apr-Jun | 467 | 22 | 13 / 3 / 2 / 1 / 3 | 48.4 % |
| Rajshahi | Mustard season | Nov-Feb | 25 | 22 | 13 / 3 / 3 / 0 / 3 | 43.9 % |
| Rajshahi | Mungbean season | Mar-Jun | 473 | 22 | 14 / 4 / 2 / 2 / 0 | 34.1 % |
| Rajshahi | Wheat season | Nov-Apr | 115 | 22 | 11 / 5 / 0 / 0 / 6 | 60.3 % |

**What this means for the 20-40 % drops:**
- **Yearly rain:** in Sunamganj no past year fell more than 13.7 % below the median. As yearly drops, 20-40 % are **stress tests, not past events in this data**. The worst case above is the worst of the 23 past years, not a stress test.
- **Growing seasons:** 20-40 % shortfalls did happen in this data, even in Sunamganj, mostly in the dry season (Mustard, Wheat).
  - Those seasons get little rain (Sunamganj Mustard median 54 mm), so a large percentage can be a few millimetres.
  - Rajshahi has larger shortfalls in every season.
  - Whether the simulator should use seasonal drops is a decision for later. Nothing here changes it.

CHIRPS is a district mean, not the single point the website shows. The raw file stays in `backend/data/raw/` and is not committed.

## 7. Run time

With only the Render requirements (no torch loaded):

| Limit | Mean per search | 95th percentile | Max |
|---|---|---|---|
| 2 | 10.53 ms | 13.1 ms | 28.14 ms |
| 3 | 11.37 ms | 14.36 ms | 20.26 ms |

A whole `/rl/propose` request takes about 12-18 ms. The target is under 1 second.

## 8. Limits of this comparison

- The objective adds one score per crop, so it rewards denser plans. The limit on crops per year and the gap question exist for that reason.
- The RL policy scores stored in the database were measured on the old POWER scenarios with no limit, so they cannot be compared with these numbers.
- A request without `drop` gets one plan for all rain years. `rule_score` keeps its old meaning: the season score at the request's drop, or at 0 % when none is given.
