# Overnight report (20–21 December 2026)

After a restart, read this file, `docs/AGROORBIT_ML_PLAN.md` and `git log`, then continue.

## Done, partly done, not done

| Task | State | Notes |
|---|---|---|
| 0. Publish Part A | Partly | `leaf-safety` pushed. Pull request not opened: `gh` is not logged in, and logging in changes an account. |
| 1. Leaf model v2 | Done | Rules fixed first (779c47b). Trained 3 seeds in 197 min (paused once while the laptop was off, resumed from the saved epoch). Final test run once. The rule says **Ship** (db81c20). |
| 2. Prices and backtest | Done | BBS yearbooks 2012, 2017–2020, 2022 (2021 is not linked on the BBS page). `docs/backtest.md`. |
| 3. Website | Done | Yield estimate, crops-per-year control, plan, refused crops, backtest panel, Bangla fixes. Screenshots in `docs/overnight/`. |
| 4. Docs and final check | Partly | README, `docs/expert-review.md`, tests (233 passed, 3 skipped), build, and diff review all done. `overnight` pushed. The draft pull request was not opened (same `gh` reason). |

## Leaf v1 against v2 (same held-out photos)

| | v2 | v1 | Ship mark |
|---|---|---|---|
| Internal macro F1 | 0.871 | 0.851 | ≥ 0.85 |
| Held-out field macro F1 | 0.970 | 0.516 | ≥ 0.70 |
| Bacterial leaf blight field recall | 0.918 | 0.059 | ≥ 0.70 |
| Everyday objects caught as "not rice / not sure" | 100 % | 82 % | ≥ 80 % |
| Other plants' leaves caught | 100 % | 59 % | ≥ 80 % |

All five marks are met, so the decision is **Ship**. API peak memory with v2 is 203 MB (limit 400). Caveats: the field test photos come from the same collection as the training photos, so they are not independent. The non-rice test uses the same two sources as training, with categories held out. Field performance is unknown for sheath blight, blast, scald, hispa and narrow brown spot, which have no field photos. The "cannot tell them apart" blight message is kept. v1 files stay in `backend/models/` for rollback.

## Backtest in 3 sentences

Before costs, exact search earns the most: about 26,570 Tk per bigha over two years on average, against 23,473 for Aman-Boro, 23,313 for the best past rotation and 23,167 for greedy, and it leads in 4–5 of the 5 periods. When the BBS 2020 division costs are subtracted, exact search loses to every other method. There are only 5 non-overlapping periods, and the search optimises our sample rule scores, not income, so this is weak evidence either way.

## Decisions made for you

- No `gh auth login`: compare links are given below instead.
- The Mendeley leaf database blocked downloads (Cloudflare 403), so I skipped it. Other plants' leaves come from PlantDoc (CC BY 4.0, web-collected photos) and objects from Caltech-101. They are used locally only and not committed.
- Caltech `Faces` and `Faces_easy` count as one category. Original Images keep v1's exact split. 133 RiceLeafBD near-copies with conflicting labels were removed before the split.
- Prices come from the latest edition that prints each year. The 2020 cost check uses HYV rows; BBS copied the Aman rows into the Boro rows for 3 divisions, so the national Boro cost was used there. Low rain-fed rows were dropped and left as they were.
- The yield estimate is shown for the top proposed crop in Sunamganj only. The plan reads "rest of this crop year / next crop year".
- The gstack review ran in a lean mode because you were away. Its one-time prompts (telemetry, upgrade) were deferred. Two findings were fixed (5732ac5): a broken model file now gives 503 instead of 500, and the yield estimate no longer shows the previous crop's numbers while loading.

## What you must do, in order

1. Open the PR **Leaf check safety fixes**: <https://github.com/Turjo101365/AgroOrbit/compare/main...leaf-safety>. Review it, then merge it.
2. Open a **draft** PR for the overnight work: <https://github.com/Turjo101365/AgroOrbit/compare/main...overnight> (choose "Create draft pull request"). It contains Part A too, so merge `leaf-safety` first.
3. Read `docs/leaf-model.md` §10 and `docs/backtest.md`, then fill in `docs/expert-review.md` with an agronomist.
4. When you merge into `main`, Render and Vercel redeploy, and the site serves leaf v2. To roll back, point `MODEL_JSON` / `MODEL_ONNX` in `backend/app/ml/leaf_model.py` back to the `leaf_v1` files.

## Risky or uncertain

- The leaf field test is not independent, and none of our own photos have been tested yet (`docs/leaf-model.md` §9 is empty).
- Two ONNX files (16.8 MB each) are in git. The v1 file was already in history.
- The BBS yearbook reuse terms are not stated on the BBS site. Only extracted prices are committed, with page references.
- The backtest has 5 periods and no costs except for 2020. Do not call it profit.
