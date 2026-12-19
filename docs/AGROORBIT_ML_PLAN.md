# AgroOrbit ML and backend plan

This file replaces all earlier phase prompts. Where they disagree, follow this file.
Save it in the repo as `docs/AGROORBIT_ML_PLAN.md` and re-read it at the start of every phase.

## Goal

Help a Bangladeshi farmer choose a two-year crop rotation that still works with less rain, and prove with real data how good the advice is.

Estimated yield = **normal yield** (model trained on real data) x **share kept under less rain** (AquaCrop simulation).
The rotation is chosen by **exact search** under the existing rules, then tested in a **backtest** against real district yields.

## Rules for every phase

1. "Rules score, AI explains" stays true. ML and simulation outputs are separate, labelled estimates. They never change a rule score without my written approval.
2. Never invent data, parameters, prices, citations or results. If something cannot be verified, say so and leave it out.
3. Report real numbers even when a model loses. A model ships only if it beats its simple baseline on held-out data.
4. Never tune on test data. Fit averages, trends, scaling and anomalies on training data only.
5. Work on branch `real-ml`. Commit, but do not push, deploy, or change Render or Vercel.
6. Never commit raw data, `.env` or keys. `backend/data/raw/` stays ignored by Git. Leave the originals in Downloads untouched.
7. The API must fit Render's free plan (512 MB RAM). Keep torch, pandas, LightGBM, XGBoost and AquaCrop out of `requirements-render.txt`. Put them in `backend/requirements-train.txt`. Deploy small JSON or ONNX files in `backend/models/`.
8. Use Python 3.13 to match Render. All existing tests must keep passing, and everything new needs tests.
9. Give every saved model a version, training years, data sources, metrics and creation date.
10. If this plan conflicts with what you find in the code or data, stop and tell me. Do not work around it silently.

**End every phase with:** a short summary, results table, what failed or is uncertain, tests run, files changed, and one commit. Then STOP and wait for my approval.

## Starting point

Phase 0 (audit) is done. First check `git status` and `git log`. If Phase 1 work already exists, review it against this file and fix only what differs. Do not redo good work.

## Data

| # | Source | Use |
|---|---|---|
| 1 | FEWS NET `cropproductionfacts.csv` | Wheat, mustard, mung; older rice years |
| 2 | Growing-Season Climate replication (CC BY 4.0, DOI 10.17632/h94z4ftts2.1) | Aus and Aman yields; CHIRPS and ERA5-Land from 2015 |
| 3 | Bangladesh-rice-yield-prediction | Cross-check only; identical rows to #2 |
| 4 | bd-boro-data-framework | Boro area and yield, harvest 2011-2025 |
| 5 | AgriClimateBD (CC BY 4.0) | Year-rule and value checks only |
| 6 | Original Images (CC BY 4.0, DOI 10.17632/hx6f852hw4.2) | Leaf model training |
| 7 | RiceLeafBD (CC BY 4.0, DOI 10.17632/kx9rx8p2mz.1) | Leaf model external test only |

FEWS NET requires attribution, and third-party data follows its original source's terms (here BBS). Record every source in `docs/data-sources.md` and state that BBS reuse terms are unconfirmed.

### Year rules for FEWS. Do NOT apply one shift to all crops

| Crop | Rule for FEWS period year Y | Status |
|---|---|---|
| Boro | Harvested in Y-1 | Matches source #4 (706 of 706) |
| Aman, Aus | Crop year (Y-1)-Y, harvested in calendar year Y-1 | Matches source #2 (417 of 418; 411 of 425) |
| Wheat | Crop year (Y-1)-Y, harvested early in Y. No shift | Strong evidence; reproduce it |
| Mustard, mung | Unresolved | Verify against a BBS yearbook table |

- Check each rule separately for "45 years Agriculture Statistics of Major Crops" and for the Yearbooks, especially before 2011.
- Store `crop_year`, `harvest_year`, `source` and `publication` on every row. Join weather by actual growing months, not by a year label.
- If mustard or mung cannot be verified, exclude it from weather models and use only an average or trend.

### Known data problems

- Before about 2004, FEWS district names mean larger old districts. Use only true 64-district rows.
- Mustard and mung 2021 are corrupt for the whole year: drop them. 2019 is missing: do not fill it.
- Yield = Quantity Produced / Area Planted reproduces the corrupt values too, so agreement does not prove a row is right.
- Source #4, Chandpur 2016-17 area (110,467 ha) is an error. Correct it from a source or exclude it.
- NASA POWER rain in `backend/app/data.py` jumps in 2016, very likely an artefact. Never train on it. It also drives the simulator's rain scenarios, so Phase 3 must replace those.
- Fix outlier rules before modelling, write them down, and report rows removed. Never remove a real flood year as an outlier.

---

## Phase 1: normal yield model

1. Set `testpaths = tests`. Rebuild the environment on Python 3.13.
2. `backend/app/ml/prepare_yield.py` builds one clean table using the source order in the Data table.
3. Reproduce the reference on source #3: leave-one-year-out RMSE about 0.273 t/ha for the district average and 0.226 for Ridge. Explain any gap.
4. Compare per crop: district average, average plus trend, Ridge, LightGBM, XGBoost.
5. Validate two ways: leave one year out, and train on earlier years then test on later years.
6. Weather:
   - 1a: source #2 weather, 2015 onward.
   - 1b: longer history using one CHIRPS version for all years plus NASA POWER **temperature only**. CHIRPS download approved up to 2 GB. Confirm no account is needed and check temperature for jumps.
   - Keep 1b only if it wins on the same held-out years.
7. Choose the simplest winner per crop. If weather does not help, ship the average or trend and label it.
8. Build an 80 % range from held-out errors and report its real coverage per crop.
9. Export to `backend/models/yield_v1.json`. Predict with NumPy only.
10. Add `POST /ml/yield` (district, crop) and `GET /ml/yield/metrics`. Return estimate, low, high, unit, model type, version, training years, sources and warnings. **Do not add a rain-drop input yet**; that comes from AquaCrop in Phase 5.
11. Label the old `baselines.py` results as simulated. Their labels came from our own rules, so their AUC is not evidence.

**Passes when:** each shipped crop beats or equals its baselines in both validations, with no data leakage.

## Phase 2: backend fixes

Do this early. The free Render database expires on 10 January 2027.

1. `/health` also returns `sqlite` or `postgresql`, never the URL.
2. Make sure deployable files in `backend/models/` are not ignored by Git.
3. Use Alembic on PostgreSQL instead of `create_all`. The live database was probably made by `create_all`, so write steps for: backup, verify the schema matches, `alembic stamp 0f920eac81da` once, then `alembic upgrade head`. Test on a fresh and an existing database.
4. Soil photos are lost on Render's disk. Add a storage interface: local for development, a private Supabase Storage bucket for production, set by environment variables.
5. Do not add the API or database to `render.yaml`; they were created by hand and could be duplicated. Document this.
6. Write `docs/deploy-checklist.md` with every manual step, including the database backup or upgrade.

**Passes when:** both migration paths work and the checklist can be followed by someone new.

## Phase 3: exact rotation search (replaces RL)

1. Rebuild the rain scenarios from a source that passed the Phase 1 checks. Show me old and new scenarios side by side before replacing anything.
2. Use exact search or dynamic programming over the existing simulator: same rules, rain drops, repeat penalty and two-year horizon.
3. Choose one plan **before** rain is known. Maximise the average score over the scenarios and also report the worst case. The search must not see future rain.
4. Prove it is exact by comparing with brute force on small cases.
5. Compare with rules-greedy, the best fixed rotation, and Boro-Aman-Boro on the same 300 seeds. Report run time.
6. Make it the default proposer with a clear API label. Keep `/rl/propose` working so the site does not break. Keep RL code as a labelled experiment that the API does not use.

**Passes when:** it matches brute force and is never worse than the baselines on its own objective.

## Current order (updated after Phase 3b)

Phases 1, 2, 3 and 3b are done. The remaining order is **6a, 8, 6b, 7, 9**.

- **6a:** check that price and cost data exist (`docs/price-data.md`). Build nothing.
- **8:** rice leaf disease model.
- **6b:** build the profit figure, only for the crops and years 6a supports.
- **7:** backtest.
- **9:** frontend, flood note and docs.

**Phases 4 and 5 are future work.** Phase 4 is paused after a feasibility check (`docs/aquacrop-feasibility.md`): Boro and wheat are not decided, and Aman keeps the existing rule. Until Phase 4 resumes, every rain-drop result keeps using the existing rules, labelled "rule-based". `POST /ml/yield` gets no rain-drop input.

## Phase 4 (future work): rain response with AquaCrop (offline only)

1. Check the `aquacrop` package: licence, Python 3.13 support, built-in crops. Use a separate environment if needed.
2. Start with Boro, Aman and wheat. Use published Bangladesh calibrations and cite every parameter. Starting points: Maniruzzaman et al. 2015 (irrigated rice, BRRI) and Mustafa et al. 2017 (wheat).
3. Add Aus, mustard and mung only with defensible published parameters. Otherwise keep the existing rules for them, labelled "rule-based".
4. Simulate many past years for representative districts and soils, rainfed and irrigated, at 0, 10, 20, 30 and 40 % less rain.
5. Save the share of normal yield kept (median, 10th and 90th percentile) by crop, soil, irrigation and rain drop to `backend/models/rain_response_v1.json`.
6. Validate against real year-to-year district changes and published water trials. Report poor agreement honestly.
7. State that irrigated results assume water is available, and that flood losses are not simulated.

**Passes when:** less rain never raises yield without a checked explanation, and every parameter has a source.

## Phase 5 (future work): combine yield and rain response

1. Estimate = Phase 1 normal yield x Phase 4 share kept. Do not also apply a rain effect from the yield model; that would count it twice.
2. Add `rain_drop` (0, 10, 20, 30, 40), soil and irrigation to `POST /ml/yield`. Return both parts, the combined range, sources and `"simulated": true`.
3. Combine the uncertainty of both parts and explain the method.
4. Show the old rule losses beside the AquaCrop losses. Do NOT replace the rule values without my approval.

**Passes when:** a 0 % drop returns exactly the Phase 1 estimate and fallback crops are clearly labelled.

## Phase 6: real profit (6a = item 1, check data only; 6b = items 2-4, build)

1. Find farm-gate prices (for example the Department of Agricultural Marketing or BBS) and production costs (BBS, BRRI or BARI). Report coverage, dates and terms **before** building anything.
2. Profit = yield x farm price - cost, in BDT per bigha (1 bigha = 33 decimals). Check paddy versus milled rice: yield, price and cost must use the same form.
3. Show price dates and a low, middle and high price. Never mix years silently.
4. If data is missing for a crop, show no profit for it. Keep the sample income score labelled as sample.

**Passes when:** every price and cost has a source and date.

## Phase 7: backtest (the main proof)

1. For each test year, choose a rotation using ONLY data available before that year: yields, trends, prices, weather and model fits. Add a test that fails if future data is used.
2. Score it with the real district yields that followed. Use profit if Phase 6 passed; otherwise use yield relative to each crop's own district normal. Never add tonnes of different crops.
3. Compare with Boro-Aman-Boro, the best fixed rotation chosen from past data, and rules-greedy.
4. Report win rate, average gain, worst loss, and results by district and year. The confidence interval must account for districts in the same year not being independent.
5. List excluded crops and years. State that districts are not plots, and that real yields already include farmers' own irrigation and adaptation.
6. Write `docs/backtest.md` with one table and one chart.

**Passes when:** the result is honest and reproducible. Beating the baselines is not required; hiding a loss is a failure.

## Phase 8: rice leaf disease model

1. Use original photos only. Remove duplicates, the file shared between the two image sets, and images whose copies carry conflicting labels. Keep near-duplicates in one split.
2. Split train, validation and test BEFORE augmenting. Augment training photos only.
3. Fine-tune a small pretrained model such as MobileNetV3. This PC has an AMD GPU without CUDA, so use the CPU or give me a Colab notebook.
4. Report per-class recall, macro F1 and a confusion matrix. Test separately on RiceLeafBD for its 3 shared classes: bacterial leaf blight, brown spot and healthy.
5. Export to ONNX and confirm it matches PyTorch. Add `onnxruntime` to Render only after measuring that the whole API stays safely under 512 MB.
6. Add `POST /health/leaf`: JPEG, PNG or WebP up to 10 MB; do not store the photo; return the top 3 classes and "not sure" below a threshold chosen on validation data. State that it covers rice leaves only.
7. Never recommend pesticide doses. Tell the farmer to confirm with the local agriculture officer.

**Passes when:** external results are reported, even if much lower than internal results.

## Phase 9: frontend, flood write-up and docs

1. Show yield, range and profit beside the rule score, clearly labelled. Rain response stays the existing rule, labelled "rule-based" (Phases 4 and 5 are future work).
2. Explain risk in plain words, such as "did well in 8 of 10 past years", using real backtest counts only.
3. Connect the crop-health page and remove its mock-up text only if Phase 8 shipped.
4. Write all new text in Bangla and English, for light and dark themes. Keep the offline fallback. Never show fake ML results when the API is unreachable.
5. Flood: write a short `docs/flood-note.md` about the 2017 Sunamganj loss (Boro area 189,367 to 54,388 ha). No flood model or endpoint; there are too few events.
6. Create `docs/expert-review.md`: a one-page form for an agriculture officer or BRRI/BARI researcher to check the crop calendar, water needs, pH limits and AquaCrop parameters. Leave the answers blank.
7. Update the README: real metrics, limitations, sources, licences and AI disclosure.
8. Run all backend tests and `npm run build`. Give a final table of what is real data, simulated, rule-based and still a sample.

## Out of scope

More RL training, a flood-prediction model, extra chatbot features, login, and collecting farmer outcomes.

## If time is short

Superseded by "Current order" above (6a, 8, 6b, 7, 9). If 6a finds too little price data, the backtest uses relative yield.
