# Exact rotation search (Phase 3)

`POST /rl/propose` now uses an exact search over the farm simulator instead of RL. The response says `"policy": "exact_search"` and `"method": "exact_search"`. RL training (`app/rl/agents.py`, `app/rl/train.py`) stays as an offline experiment, which the API does not use. **All results are simulated, not field results.**

## Rain scenarios: old and new

The simulator draws each year's rain drop from a record of past years. Each year's total is compared with the record's median, and the shortfall is rounded to the nearest tested drop (0, 10, 20, 30 or 40 %). The method is unchanged; only the record changed.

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

CHIRPS is a district mean, not the single point the website shows. The raw file stays in `backend/data/raw/` and is not committed. Only the 23 yearly totals are copied into `app/data.py`.

## What the search does

- **Objective:** the simulator's own total. For each crop, its season score (0-1) minus 0.15 if it repeats the previous crop, summed over the plan and averaged over every pair of rain years. The objective is not changed.
- **One plan before rain is known.** The search never sees the drawn rain.
  - A crop's placement does not depend on rain, and its score depends only on its own year's drop. So a plan's average is the sum of each crop's average over the record.
  - A dynamic programme over (free half-month, last crop) is therefore exact. It covers at most 48 × 7 states.
- **Fixed drop:** if the request gives `drop`, the plan is optimised for that drop only. `rain.mode` is then `"fixed_drop"`, with a label saying so.
- **Same setup as before:**
  - crop history: the next slot after the last crop, and the repeat penalty against it
  - land type, irrigation and confirmed soil from the plot
  - the same rule checks
- **Refused crops:** still listed in `refused_by_rules`, with the failed checks.
- **Ties:** the plan whose action list comes first wins, with crops in the order aman, boro, aus, mustard, mung, wheat, and fallow last. Step values are summed as whole numbers (millionths), so equal plans tie exactly.
- **Crops that would end after the plan:** the simulator never places them, because a crop must finish by slot 48. The search follows the same rule.

### Proof that it is exact

`tests/test_search.py` plays every legal action sequence through `FarmEnv` itself, under every pair of rain years. It then checks that the search returns the best average and the same tie-broken plan.

- 9 farm/start cases, up to the full two-year plan (2,087 sequences); 2 of them have natural ties.
- Fixed drops of 0, 20 and 40 %.
- A forced tie, with every crop scoring the same.
- No allowed crop, which gives fallow only.
- Crops that cannot finish before the plan ends.

All pass.

## Results on the 300 RL evaluation seeds

These are the same seeds as `app/rl/train.py` (900000-900299). Each seed is a random farm and a drawn pair of rain years. `python -m app.rl.compare` writes `backend/models/rotation_search_v1.json`.

The table uses:
- **Objective:** the average over all rain pairs, which is what the search maximises.
- **Drawn:** the score under the seed's own drawn rain.
- **Worst:** the lowest score over the rain pairs.

| Method | Objective | Drawn | Worst | Crops | Objective per crop (mean objective / mean crops) |
|---|---|---|---|---|---|
| **Exact search** | **4.51** | **4.51** | **4.43** | 5.22 | 0.86 |
| Greedy, scenario average only (fair) | 3.60 | 3.60 | 3.54 | 4.16 | 0.86 |
| Best fixed rotation (b: Aman-Mustard-Boro) | 3.69 | 3.69 | 3.59 | 4.30 | 0.86 |
| Boro-Aman-Boro | 1.24 | 1.24 | 1.21 | 1.46 | 0.85 |
| Greedy that sees each season's rain (unfair reference) | 3.73 | 3.70 | 3.25 | 4.17 | 0.90 |

The best fixed rotation was picked on these same seeds, which favours the baseline.

### Does it win only by fitting in more crops?

**Against the fair greedy: mostly yes.**
- The search is better on 241 of 300 farms, equal on 59 and never worse.
- On 211 of those 241 farms it has more crops and a lower score per crop.
- Its score per crop is the same as the greedy's (0.86 against 0.86). Its gain comes from fitting about one more crop into two years (5.22 against 4.16).

**Against the best fixed rotation: partly.**
- The search is better on 262 farms. On 181 of them it has the same number of crops or fewer, so it chose better crops or timing there.
- On the other 81 it also fits in more crops.
- Score per crop is almost equal: 0.86 against 0.86.

**Against Boro-Aman-Boro:** better on 292 farms, all of them with more crops. That rotation is often refused (rainfed farms, low land) and then lies fallow.

The objective rewards every extra crop, so a denser plan wins even when each crop scores a little less. Whether more crops in two years is realistic for a farmer is not checked by the simulator.

### By land type and irrigation

Each cell shows objective (crops; objective per crop; worst case).

| Land / water | Farms | Exact search | Greedy (fair) | Best fixed (b) | Boro-Aman-Boro | Greedy sees rain |
|---|---|---|---|---|---|---|
| high / irrigated | 44 | 4.81 (5.5; 0.87; 4.74) | 3.80 (4.4; 0.87; 3.75) | 4.38 (5.1; 0.86; 4.30) | 2.49 (2.9; 0.85; 2.44) | 3.89 (4.3; 0.90; 3.35) |
| high / rainfed | 37 | 4.70 (5.5; 0.86; 4.59) | 3.36 (3.9; 0.86; 3.29) | 4.55 (5.4; 0.85; 4.39) | 0.00 (0.0; 0.00; 0.00) | 3.72 (4.1; 0.90; 3.11) |
| low / irrigated | 40 | 3.05 (3.5; 0.86; 3.02) | 3.05 (3.5; 0.86; 3.01) | 0.00 (0.0; 0.00; 0.00) | 0.79 (0.9; 0.84; 0.78) | 3.05 (3.5; 0.86; 3.02) |
| low / rainfed | 21 | 2.68 (3.1; 0.85; 2.63) | 2.63 (3.1; 0.84; 2.58) | 0.00 (0.0; 0.00; 0.00) | 0.00 (0.0; 0.00; 0.00) | 2.63 (3.1; 0.84; 2.58) |
| medium-high / irrigated | 49 | 4.94 (5.7; 0.87; 4.87) | 3.91 (4.5; 0.87; 3.85) | 4.50 (5.2; 0.87; 4.42) | 2.56 (3.0; 0.85; 2.51) | 4.00 (4.4; 0.91; 3.44) |
| medium-high / rainfed | 36 | 5.19 (6.0; 0.86; 5.08) | 3.71 (4.3; 0.87; 3.64) | 5.11 (6.0; 0.85; 4.92) | 0.00 (0.0; 0.00; 0.00) | 4.09 (4.5; 0.91; 3.41) |
| medium-low / irrigated | 41 | 5.06 (5.9; 0.86; 4.98) | 4.13 (4.8; 0.86; 4.07) | 4.86 (5.6; 0.86; 4.76) | 2.54 (3.0; 0.85; 2.49) | 4.02 (4.5; 0.90; 3.41) |
| medium-low / rainfed | 32 | 4.81 (5.6; 0.86; 4.69) | 3.63 (4.2; 0.87; 3.55) | 4.43 (5.2; 0.85; 4.27) | 0.00 (0.0; 0.00; 0.00) | 3.88 (4.3; 0.90; 3.29) |

On low land the search barely beats the greedy, because few crops are allowed there.

### Run time

On this laptop, with no torch loaded:
- One full search: mean 10 ms, 95th percentile 12.8 ms, maximum 16.7 ms.
- A whole `/rl/propose` request, including the rule checks and the worst-case replay: mean 12.5 ms, maximum 17 ms (12 requests over every land type, with 0-2 past crops). The target is under 1 second.

## Limits

- Rotation scores and rain losses in the rule engine are sample values, so these are comparisons inside the simulator.
- The RL policy scores stored in the database were measured on the old POWER scenarios. They are not comparable with the table above.
- A request without `drop` now gets a plan for all rain years. Before, it got the ranking at a 0 % drop. `rule_score` keeps its old meaning: the season score at the request's drop, or at 0 % when none is given.
