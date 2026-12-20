# Overnight report (20–21 December 2026)

Kept up to date after every task. After a restart, read this file, `docs/AGROORBIT_ML_PLAN.md` and `git log`, then continue.

## Status

| Task | State | Notes |
|---|---|---|
| 0. Publish Part A | Partly done | `leaf-safety` pushed. Pull request **not opened**: `gh` is not logged in on this PC, and logging in would change an account. Open it yourself: <https://github.com/Turjo101365/AgroOrbit/compare/main...leaf-safety> (title "Leaf check safety fixes"). Branch `overnight` created from `leaf-safety`. |
| 1. Leaf model v2 | In progress | Rules committed (779c47b). Data built (edfb39f): RiceLeafBD split 60/15/25 by near-copy group; Tungro class; non-rice from Caltech-101 objects and PlantDoc leaves, categories in 3 disjoint groups; leak check passes. Trainer committed (097ca30). Training 3 seeds in the background. |
| 2. Prices and backtest | Not started | |
| 3. Website | Not started | |
| 4. Docs and final check | Not started | |

## Decisions made for you

- Task 0: no `gh auth login` (account change); compare link given instead.
- Task 1: the Mendeley leaf database (doi:10.17632/hb74ynkjcn.5) blocks photo downloads with a Cloudflare check (HTTP 403). Skipped, as the night rules say. Other plants' leaves come from **PlantDoc** instead (GitHub, CC BY 4.0, commit 5467f60). PlantDoc's authors collected its photos from the web, so the rights to each photo are less clean than first-party data. Used locally for training only; not committed.
- Task 1: Caltech-101 `Faces` and `Faces_easy` are the same photos, so they count as one category (otherwise the same face could be in train and test).
- Task 1: Original Images keep exactly the v1 split, so internal macro F1 uses the same 241 photos as v1.
- Task 1: RiceLeafBD near-copies (within 4 phash bits) with conflicting labels are removed before the split (133 photos), so the held-out field photos are not identical to the set v1 was scored on. v1 is re-scored on the new held-out photos for the comparison.

## What you must do, in order

1. Open the pull request for `leaf-safety` with the link above.

## Risky or uncertain

- None yet.
