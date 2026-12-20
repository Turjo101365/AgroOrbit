# Overnight report (20–21 December 2026)

Kept up to date after every task. After a restart, read this file, `docs/AGROORBIT_ML_PLAN.md` and `git log`, then continue.

## Status

| Task | State | Notes |
|---|---|---|
| 0. Publish Part A | Partly done | `leaf-safety` pushed. Pull request **not opened**: `gh` is not logged in on this PC, and logging in would change an account. Open it yourself: <https://github.com/Turjo101365/AgroOrbit/compare/main...leaf-safety> (title "Leaf check safety fixes"). Branch `overnight` created from `leaf-safety`. |
| 1. Leaf model v2 | In progress | Rules committed (779c47b). Data built (edfb39f): RiceLeafBD split 60/15/25 by near-copy group; Tungro class; non-rice from Caltech-101 objects and PlantDoc leaves, categories in 3 disjoint groups; leak check passes. Trainer committed (097ca30). Training paused at 08:25 on 20 Dec because the laptop was turned off: seed 0 finished (best validation macro F1 0.885), seed 1 saved after epoch 2 of 12, seed 2 not started. Resume with `cd backend && .venv\Scripts\python -u -m app.ml.train_leaf_v2 train` (about 2 hours left); it continues from the saved epoch. |
| 2. Prices and backtest | Done | BBS yearbooks 2012, 2017-2020, 2022 downloaded (2021 not linked on the BBS page). Harvest prices read from rendered pages. Backtest in `docs/backtest.md`: before costs, exact search leads by about 3,100-3,800 Tk per bigha over 2 years in 4-5 of 5 periods; with 2020 costs it loses to every method. Only 5 periods. |
| 3. Website | Done | Planner page: yield estimate beside the rule score (labelled as a statistical model's estimate, with range, harvest year and a low-confidence badge); crops-per-year control 1-3 (default 2); chosen plan, worst of the 23 past years, refused crops with reasons; backtest numbers marked "district averages, before costs" with the cost result. Bangla answers no longer repeat "(Rotation A)" and the source label is in the answer's language. Checked in Chrome: light/dark, 390/1366 px, server away. Screenshots in `docs/overnight/`. |
| 4. Docs and final check | Not started | |

## Decisions made for you

- Task 0: no `gh auth login` (account change); compare link given instead.
- Task 1: the Mendeley leaf database (doi:10.17632/hb74ynkjcn.5) blocks photo downloads with a Cloudflare check (HTTP 403). Skipped, as the night rules say. Other plants' leaves come from **PlantDoc** instead (GitHub, CC BY 4.0, commit 5467f60). PlantDoc's authors collected its photos from the web, so the rights to each photo are less clean than first-party data. Used locally for training only; not committed.
- Task 1: Caltech-101 `Faces` and `Faces_easy` are the same photos, so they count as one category (otherwise the same face could be in train and test).
- Task 1: Original Images keep exactly the v1 split, so internal macro F1 uses the same 241 photos as v1.
- Task 1: RiceLeafBD near-copies (within 4 phash bits) with conflicting labels are removed before the split (133 photos), so the held-out field photos are not identical to the set v1 was scored on. v1 is re-scored on the new held-out photos for the comparison.

- Task 2: for each crop year the price comes from the latest edition that prints it; editions agree where they overlap.
- Task 2: the 2020 cost check uses HYV rows (wheat: all wheat). HYV Boro rows for Khulna, Rajshahi and Sylhet in BBS table 8.4 copy the HYV Aman rows; the national HYV Boro cost was used there.
- Task 2: the best fixed rotation is chosen per district on the crop years before each period, valuing each rotation on the years where all its crops have data.
- Task 3: the yield estimate is shown for the top proposed crop in Sunamganj only (the sample plots' district), not for every crop in the list.
- Task 3: the plan is shown as "rest of this crop year" and "next crop year", because the search plans from the current crop year, which already holds the last crops you added.
- Task 3: Bangla reasons from the server use Latin digits ("58%"); the page now shows them in Bangla digits. The server text itself was not changed.
- Task 2: low, rain-fed rows are dropped because Aman-Boro plants nothing there. Left as is, so the comparison was not changed after seeing results.

## What you must do, in order

1. Open the pull request for `leaf-safety` with the link above.

## Risky or uncertain

- None yet.
