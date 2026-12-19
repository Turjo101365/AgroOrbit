# Rice leaf disease model (Phase 8)

Status: **rules fixed, test results not yet known.** Sections 1 to 4 were committed before the
one-time test run (`python -m app.ml.train_leaf final`). Section 6 is filled in afterwards and must
not change sections 1 to 4.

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

Not yet run.
