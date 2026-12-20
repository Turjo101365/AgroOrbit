# Rice leaf disease model (Phase 8)

Status: **shipped as experimental (20 December 2026).** Sections 1 to 4 were committed before the
one-time test run (`python -m app.ml.train_leaf final`, commit 096edde). Section 6 was filled in
afterwards and does not change sections 1 to 4.

## 1. Shipping rule (fixed before the test results)

These marks are AgroOrbit project choices for a student project on a free server. They are not a
scientific or agricultural standard.

| Decision | All of these must hold |
|---|---|
| **Ship** | Internal test macro F1 at least 0.85; no class recall below 0.70; RiceLeafBD macro F1 over the 3 shared classes at least 0.70; "not sure" catches at least 80 % of the non-rice test photos |
| **Ship as experimental** | Misses a "Ship" mark, but beats the best baseline (macro F1) on both test sets, and RiceLeafBD macro F1 is at least 0.50. The API returns a `warning` field and the website shows the warning |
| **Do not ship** | Anything lower, or the whole API is not safely under Render's 512 MB |

- "Internal" numbers are from the shipped ONNX model on the internal test set (8 classes).
- "Baseline" is the better of majority-class and a colour-histogram logistic regression, both trained
  on the same training photos (Section 5).
- The memory check runs the API with only `requirements-render.txt` plus `onnxruntime` and `pillow`,
  loads the model and serves photos. "Safely under" means peak memory at most 400 MB, leaving room
  for traffic.

## 2. "Not sure" threshold (chosen on validation data only)

1. Rice threshold: the lowest top probability that keeps 95 % of the correct validation answers.
2. Non-rice threshold: the lowest top probability that answers "not sure" for 80 % of the
   threshold-only non-rice photos (Section 3).
3. Use the higher of the two, if it still keeps at least 80 % of the correct validation answers.
   Otherwise use the rice threshold alone, and the report says the non-rice target was not met on
   validation.

The model (best of 3 seeds) is also chosen on validation macro F1. Test photos are not read until
`final`, which refuses to run twice.

## 3. Test data and scoring

| Set | Source | Licence | Use |
|---|---|---|---|
| Internal test | 15 % of the cleaned "Original Images" set, split by near-duplicate group before augmenting | CC BY 4.0 (doi:10.17632/hx6f852hw4.2) | Final test only |
| RiceLeafBD | Separate Bangladesh field photos; 3 classes shared with ours (bacterial leaf blight, brown spot, healthy) | CC BY 4.0 (doi:10.17632/kx9rx8p2mz.1) | Final test only |
| RiceLeafBD Tungro | Same set, a disease we did not train on | as above | Reported separately: what the model says |
| Non-rice, threshold half | Caltech-101, half of its 102 categories (chosen with seed 7), 300 photos | CC BY 4.0, [data.caltech.edu/records/mzrjq-6wc02](https://data.caltech.edu/records/mzrjq-6wc02) | Choosing the threshold only |
| Non-rice, test half | Caltech-101, the other categories, 300 photos | as above | Final test only |

The two non-rice halves share no category, so no photo or object type is used for both.

RiceLeafBD scoring uses the model's normal 8-class answer. A shared-class photo predicted as any
other disease counts as wrong. The report gives, for each test set:

- how often "not sure" is returned;
- accuracy ignoring "not sure", accuracy counting "not sure" as wrong, and accuracy on sure answers only;
- per-class recall, macro F1 and the confusion matrix (internal); recall and "predicted as" counts (RiceLeafBD).

## 4. Serving rules

- The API prepares photos with the same steps as training, in one shared function
  (`app/ml/leaf_model.py`): phone EXIF rotation, RGB, bicubic to shorter side 288, JPEG quality 92
  (as the training cache), torchvision-equivalent resize 256 and centre crop 224, ImageNet
  normalisation. `tests/test_leaf_parity.py` checks this matches torchvision exactly and that
  PyTorch and the API give the same probabilities for the same photo.
- Photos: JPEG, PNG or WebP up to 10 MB, kept in memory only and never stored. The type is read
  from the file itself, not from what the browser claims. Photos with more pixels than 40 million
  (JPEG, which decodes already shrunk) or 16 million (PNG, WebP), a side over 12,000 or under 64
  pixels, or longer than 6:1 are refused even when the file is small.
- Every sentence the endpoint returns comes from a fixed list in `app/api/ai.py` (`LEAF_TEXT`).
  `tests/test_leaf_text.py` checks the response holds nothing else and that no sentence contains a
  number, so it cannot give a pesticide dose. It always tells the farmer to confirm with the local
  agriculture officer.
- It covers rice leaves only, and says so in every answer.

## 5. Data cleaning and split (from `models/leaf_data_v1.json`)

- Training set "Original Images": 1,701 photos in 8 classes.
- Removed 48 exact duplicates (same file hash, same label) and 2 photos whose copies carry
  conflicting labels. 1,651 kept; 147 groups of near-copies (perceptual hash within 4 bits) are kept
  inside one split.
- The plan mentions a file shared between the training set and RiceLeafBD. None was found by file
  hash, by perceptual hash within 4 bits, or by file name. The check stays in the code.
- Split by group, stratified, seed 20261219: train 1,167, validation 243, test 241.

| Class | Train | Val | Test |
|---|---|---|---|
| Bacterial Leaf Blight | 127 | 26 | 26 |
| Brown Spot | 183 | 42 | 35 |
| Healthy Rice Leaf | 110 | 22 | 22 |
| Leaf Blast | 196 | 35 | 39 |
| Leaf scald | 134 | 28 | 27 |
| Narrow Brown Leaf Spot | 81 | 19 | 17 |
| Rice Hispa | 150 | 29 | 36 |
| Sheath Blight | 186 | 42 | 39 |

- RiceLeafBD after the same cleaning: 87 exact duplicates and 44 conflicting photos removed;
  1,429 kept (bacterial leaf blight 335, brown spot 347, healthy 252, Tungro 495).

Training: MobileNetV3-Large (ImageNet weights), fully fine-tuned on the CPU, 12 epochs, AdamW,
balanced class weights, augmentation on training photos only, 3 seeds (0, 1, 2).

## 6. Results and decision

Full numbers: `models/leaf_train_v1.json` (validation, threshold, baselines) and
`models/leaf_eval_v1.json` (the one test run). CPU training took 69 minutes for 3 seeds.

### Validation (used for every choice)

| Seed | Best epoch | Validation macro F1 |
|---|---|---|
| 0 | 12 | 0.905 |
| 1 | 10 | 0.875 |
| 2 | 10 | **0.928** (chosen) |
| Mean ± SD | | 0.903 ± 0.026 |
| Colour-histogram baseline | | 0.638 |
| Majority-class baseline | | 0.031 |

Threshold: **0.730**, from the non-rice rule (rice-only threshold was 0.603). On validation it keeps
90.7 % of correct answers, catches 80 % of the threshold-half non-rice photos, and says "not sure"
for 10.7 % of rice photos (94.5 % accurate when sure). ONNX and PyTorch differ by at most 0.000004 in
probability.

### Test (run once)

| Set | Model | Colour-histogram baseline | Majority baseline |
|---|---|---|---|
| Internal test, macro F1 (shipped seed 2) | **0.851** | 0.620 | 0.035 |
| Internal test, macro F1, all 3 seeds | 0.862 ± 0.010 (0.868, 0.867, 0.851) | | |
| RiceLeafBD, macro F1 over 3 shared classes | **0.548** | 0.103 | 0.000 |

The seed with the best validation score was the weakest of the three on the internal test. It is
still the shipped one, because the choice was fixed on validation.

Internal test (241 photos), shipped model: accuracy 86.3 %; "not sure" 12.0 %; accuracy when sure
91.5 %; accuracy counting "not sure" as wrong 80.5 %. Recall per class: bacterial leaf blight 0.73,
brown spot 0.83, healthy 0.95, leaf blast 0.87, leaf scald 0.74, narrow brown leaf spot **0.71**
(lowest), rice hispa 1.00, sheath blight 0.95.

RiceLeafBD shared classes (934 field photos from Bangladesh, 8-class output, other diseases count as
wrong): "not sure" 35.3 %; accuracy ignoring "not sure" 45.6 %; counting it as wrong 34.8 %; when sure
53.8 %.

| RiceLeafBD class | Recall | Most common wrong answer |
|---|---|---|
| Bacterial leaf blight (335) | **0.04** | Sheath blight (224), rice hispa (67) |
| Brown spot (347) | 0.58 | Sheath blight (53), narrow brown leaf spot (40) |
| Healthy (252) | 0.83 | Sheath blight (27) |

Tungro (495 photos, not a trained class): "not sure" for 54 %; otherwise named mostly brown spot
(156), sheath blight (130) or narrow brown leaf spot (89). The model cannot recognise Tungro.

Non-rice test half (300 Caltech-101 photos): "not sure" for **77 %**; the rest were named mostly
sheath blight (131), rice hispa (69) or healthy rice (58).

Memory (only `requirements-render.txt` plus `onnxruntime==1.32.0` and `pillow==13.0.0`, measured on
Windows with a 1.25 MB photo): 157 MB after start, 210 MB after the first photo, 214 MB after 21
photos, peak 224 MB; 0.09 s per photo. Under the 400 MB mark.

### Decision: ship as experimental

| Mark | Needed | Result | Met |
|---|---|---|---|
| Internal macro F1 | ≥ 0.85 | 0.851 | yes (just) |
| Lowest class recall | ≥ 0.70 | 0.706 | yes (just) |
| RiceLeafBD macro F1 | ≥ 0.70 | 0.548 | **no** |
| Non-rice caught | ≥ 80 % | 77 % | **no** |
| Beats baseline on both test sets | yes | yes | yes |
| RiceLeafBD macro F1 ≥ 0.50 | yes | 0.548 | yes |
| Peak memory ≤ 400 MB | yes | 224 MB | yes |

`models/leaf_v1.json` has `"status": "experimental"`, so every answer carries the warning, and the
Crop health page shows it.

Known weaknesses a farmer must not be exposed to without the warning:

- On field photos from another source, bacterial leaf blight is almost never recognised and is
  usually called sheath blight. The model learned its training photos' look more than the disease.
- About 1 in 4 photos of other things still get a rice disease name.
- Tungro and any other untrained disease get a wrong name about half the time.

Next steps that could reach "Ship" (not done): train on RiceLeafBD-style field photos too (with a new
untouched test set), add a separate "is this a rice leaf?" check, and add Tungro as a class.

## 7. Changes made after seeing the test results

These were added on 20 December 2026, after the one-time test run. They change what the farmer is
told, not the model, the threshold or any number above.

- **Blight warning.** When the closest match is sheath blight or bacterial leaf blight (also when the
  answer is "not sure"), the API adds `confusion` and the website shows: "Sheath blight or bacterial
  leaf blight: this model cannot tell them apart." / "খোলপোড়া নাকি ব্যাকটেরিয়াজনিত পাতা পোড়া: এই
  মডেল দুটিকে আলাদা করতে পারে না।" Reason: on RiceLeafBD, 224 of 335 bacterial leaf blight photos
  were called sheath blight (Section 6).
- **No sample after a failed check.** If a photo cannot be checked, the page shows only the error and
  a retry button, so a sample disease is never shown next to the farmer's own photo.

## 8. Version 2: rules fixed before training (20 December 2026)

Written and committed before any v2 photo is split or trained on. These marks are AgroOrbit project
choices, not a scientific standard.

### Data

- **RiceLeafBD** (CC BY 4.0, doi:10.17632/kx9rx8p2mz.1), cleaned as in Section 5, is split **by
  near-duplicate group, stratified by class, seed 20261221**, into about 60 % train, 15 % validation
  and 25 % final test, before any training. The final-test part is called **held-out field photos**.
- **Tungro** becomes a new class. v2 has 10 outputs: the 8 v1 classes, Tungro, and **not a rice leaf**.
- **Not a rice leaf** uses everyday objects (Caltech-101) and other plants' leaves. Categories (object
  types, plant species) are split into three disjoint groups: train, threshold choice, final test. No
  category is in more than one group. Each dataset's licence is checked on its own page and recorded.
- RiceLeafBD is **no longer an independent test** once part of it is used for training: the held-out
  part comes from the same collection, cameras and fields. A slot is kept for a new test set of our
  own photos (Section 9, empty).

### Definitions

- **Internal macro F1:** the same 241 internal test photos as v1, 8 v1 classes; any other answer
  (Tungro, not a rice leaf, not sure) counts as wrong only through the confusion matrix, as in v1.
- **Held-out field macro F1:** macro F1 over the 3 classes v1 also knows (bacterial leaf blight, brown
  spot, healthy) on the held-out field photos, 10-class output, other answers count as wrong. This is
  the same definition as v1's RiceLeafBD score, so v1 and v2 are compared on exactly the same photos.
  Tungro recall is reported separately.
- **Blight recall:** bacterial leaf blight recall on the held-out field photos.
- **Caught:** the answer is "not sure" or "not a rice leaf". Measured separately on final-test
  everyday objects and final-test other plants' leaves.
- **Memory:** peak API memory at most 400 MB, measured as in Section 6.

### Decision

| Decision | All of these must hold |
|---|---|
| **Ship** | Internal macro F1 ≥ 0.85; held-out field macro F1 ≥ 0.70; blight recall ≥ 0.70; caught ≥ 80 % of everyday objects **and** ≥ 80 % of other plants' leaves; memory ≤ 400 MB |
| **Replace v1 as experimental** | Misses a Ship mark, but beats v1 on held-out field macro F1 **and** on blight recall, and internal macro F1 is no more than 0.05 below v1's (0.851); memory ≤ 400 MB |
| **Keep v1** | Anything else |

- Model, epoch and thresholds are chosen on validation data only (v1's rule, Section 2, with the
  threshold-group non-rice photos). The final test runs once.
- The "cannot tell them apart" blight message (Section 7) stays in v2 whatever its scores, because
  sheath blight has no field test photos.
- Shortcut check: sheath blight, leaf blast, leaf scald, rice hispa and narrow brown leaf spot have
  **no field photos**, so v2 may learn "field-looking photo" instead of the disease. Predictions are
  reported by photo source, and field performance for those 5 classes is stated as unknown.

## 9. Our own test photos

Empty. No photos taken by the team yet. This is the only test that would be independent of RiceLeafBD.

How to run it, once an agriculture officer has confirmed the labels:

1. Put the photos in `backend/data/raw/own_photos/` (git-ignored; never inside `data/raw/leaf/`, the script
   refuses that folder). Leave out photos that show people.
2. Write `labels.csv` with the columns `filename,label`, using the class names in `models/leaf_v2.json`.
3. `cd backend` then `.venv\Scripts\python -m app.ml.eval_own_photos --photos data/raw/own_photos --labels data/raw/own_photos/labels.csv --out own_photos_report.json`

It prints recall, precision and the "not sure" rate per class, and lists photos that carry GPS location
(strip it before sharing; never commit them). These photos are only scored: never use them to train the
model or to choose its threshold.

## 10. Version 2 results and decision (20 December 2026)

Training: 3 seeds, 12 epochs each, 197 minutes on a laptop CPU (paused once and resumed from the saved epoch).
Validation macro F1 (10 classes) 0.867 ± 0.022 over seeds; seed 0 chosen on validation. Threshold 0.7396
(the keep-95 % rice rule; it already caught 93 % of threshold-group non-rice photos). ONNX matches PyTorch
within 0.000004. Peak API memory with v2 loaded: 203 MB, measured before the final test. Files:
`models/leaf_train_v2.json`, `models/leaf_eval_v2.json`.

### Final test (run once), v1 and v2 on the same photos

| Mark | Ship needs | v2 | v1 |
|---|---|---|---|
| Internal macro F1 (241 photos, 8 v1 classes) | ≥ 0.85 | **0.871** | 0.851 |
| Held-out field macro F1 (235 photos, 3 shared classes) | ≥ 0.70 | **0.970** | 0.516 |
| Bacterial leaf blight recall, field (85 photos) | ≥ 0.70 | **0.918** | 0.059 |
| Everyday objects caught (150, unseen Caltech categories) | ≥ 80 % | **100 %** | 82 % |
| Other plants' leaves caught (150; grape, peach, tomato) | ≥ 80 % | **100 %** | 59 % |
| Peak API memory | ≤ 400 MB | **203 MB** | 224 MB |

Also: Tungro recall on field photos 0.904 (125 photos); "not sure" on field photos 6 % (v1 35 %).
Internal macro F1 by seed: 0.871, 0.836, 0.874 (mean 0.860).

**Decision by the rule: Ship.** v2 is served from 20 December 2026; v1 files stay in `models/` for rollback.

### Read this before trusting the numbers

- **The field test is not independent.** The held-out field photos come from the same RiceLeafBD
  collection, cameras and fields as the 60 % v2 trained on (split by near-copy group). v1 never saw
  RiceLeafBD. So the jump from 0.52 to 0.97 is partly "v2 has seen this collection". Real farmer
  photos may score much lower. Section 9 is the test that would settle it.
- **The non-rice test is in-distribution too.** Test categories are unseen, but they come from the same
  two sources (Caltech-101, PlantDoc) as the training categories.
- **Shortcut check (predictions by photo source).** On the 241 internal photos (white-background
  collection) v2 never answered Tungro, a field-only class. On the 360 field photos it answered one of
  the 5 classes that have no field photos only twice (0.6 %). That is what a "photo source" shortcut
  would look like as well as what a correct model would do, so it cannot rule the shortcut out: a real
  field photo of sheath blight, blast, scald, hispa or narrow brown spot may be called a field class.
- **How the field score is counted.** As Section 8 defines it: the 3 shared classes only, the model's
  top answer (argmax), so "not sure" answers are not counted as wrong, the same way for v1 and v2. The
  125 Tungro field photos are not in it: a Tungro photo called blight or brown spot does not lower it.
  The score is therefore somewhat flattering; Tungro recall (0.904) is the only Tungro figure.
- **Why v1 reads 0.516 here and 0.548 in Section 6.** Different photos: Section 6 used all 934
  shared-class RiceLeafBD photos; here only the 235 held-out ones, after a new cleaning that removed 133
  near-copies with conflicting labels.
- **No near-copies across collections.** A separate check after the final test found no pair of photos
  within 4 hash bits between Original Images (1,651) and RiceLeafBD (1,427), in any split.
- **Field performance is unknown** for sheath blight, leaf blast, leaf scald, rice hispa and narrow brown
  leaf spot. The "cannot tell them apart" blight message stays, as Section 8 requires.

## 11. Served as experimental by our choice (21 December 2026)

Version 2 met every Ship mark in Section 8, and Section 10's results and the rule are unchanged. We still
serve it as **experimental**, because:

- the held-out field photos come from the same collection (RiceLeafBD) as the training photos, so the field
  test is not independent; and
- sheath blight, leaf blast, leaf scald, rice hispa and narrow brown leaf spot have no field photos at all.

Every result now shows: "Experimental: not yet tested on independent farm photos." The model file keeps
`"status": "ship"` (the rule's decision) and adds `"serve_as": "experimental"`. The "has not met
AgroOrbit's accuracy marks" warning is **not** shown, because v2 did meet them. We will drop the notice
only after the model passes the same marks on our own officer-labelled photos (Section 9,
`python -m app.ml.eval_own_photos`).
