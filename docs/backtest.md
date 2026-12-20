# Backtest: do rule-chosen rotations earn well on real yields and prices?

Run with `python -m app.rl.backtest` (backend). Results: `backend/models/backtest_v1.json`. Data stays in
`backend/data/raw/derived/` (not committed). Built 21 December 2026.

**In three sentences.** On real district yields and national harvest prices, the exact search earned about
3,100–3,800 Tk more per bigha over two years than Aman-Boro, the best fixed rotation and fair greedy, before costs,
in 4 or 5 of the 5 test periods. Most of that lead comes from fitting one more crop into two years on rain-fed land,
and on irrigated land three of the four methods chose the same plan. With BBS 2020 costs subtracted, the exact search
**loses** to every other method, so this backtest does not show that its plans earn more after costs.

## Result

District averages, before costs unless stated. Tk per bigha over one two-year period. 64 districts, 5 periods.

| Check | Crops a year | Exact search | Aman-Boro | Best fixed (past data) | Fair greedy | Exact minus Aman-Boro (95 % range over periods) | Best |
|---|---|---|---|---|---|---|---|
| **Main: mean price** | 2 | **26,570** | 23,473 | 23,313 | 23,167 | +3,092 (+1,766 to +4,007), ahead in 5 of 5 | Exact |
| Main: mean price | 3 | 26,795 | 23,311 | 23,492 | 23,001 | +3,471 (+2,904 to +4,007), 5 of 5 | Exact |
| Lowest grade price | 2 | 25,226 | 22,278 | 22,094 | 22,025 | +2,943, 5 of 5 | Exact |
| Highest grade price | 2 | 27,892 | 24,668 | 24,567 | 24,294 | +3,218, 5 of 5 | Exact |
| **Minus 2020 costs** (not profit) | 2 | −15,387 | −13,467 | **−4,304** | −13,419 | −1,918 (−2,296 to −1,593), 0 of 5 | Best fixed |
| Mustard check (2 periods) | 2 | 25,914 | 25,966 | **32,550** | 23,307 | −52 | Best fixed |

Exact search against the other two baselines (main, 2 a year): +3,250 against best fixed (+1,498 to +4,299, ahead
in 4 of 5 periods), +3,399 against fair greedy (+2,216 to +4,203, 5 of 5). Rows where all four methods chose the
same plan: 819 of 2,195 (2 a year), 633 of 2,168 (3 a year).

![Mean income before costs per method](backtest_chart.svg)

## What was compared

- **Methods**, all with the same allowed crops (Aman, Aus, Boro, wheat) and the same limit of 2, then 3, crops a
  year, for each land type and irrigation setting (no soil report):
  - **Exact search** (`app/rl/search.py`): maximises the **sample rule scores** averaged over rain scenarios. It does
    not see yields or prices. It optimises our rule scores, not income.
  - **Aman-Boro**: the repeating rotation; a refused crop is skipped.
  - **Best fixed rotation from past data**: every repeating rotation of 1–3 allowed crops, valued per district on the
    crop years before the period; the best one is used.
  - **Fair greedy**: each season, the allowed crop with the best average rule score.
- **Periods**: non-overlapping two-year periods 2008-09/09-10, 2010-11/11-12, 2012-13/13-14, 2014-15/15-16,
  2016-17/17-18. 2007-08 is history only.
- **Only past information**: rain scenarios use calendar years before the period starts; the best fixed rotation uses
  yields and prices from earlier crop years only. `tests/test_backtest.py` fails if future yields, prices or rain
  change any plan.
- **Income before costs** = district yield (BBS, t/ha) × that crop year's national harvest price (BBS, Tk per quintal
  of paddy) × 10 × 0.1335 ha per bigha (1 bigha = 33 decimals). A crop counts in the crop year it is harvested.
- **Prices**: BBS Yearbook of Agricultural Statistics, table "Harvest Time Market Price of Agricultural Crops"
  (10.3.1; 10.5.1 in 2025). Each value was read from the rendered PDF page, not the text layer:
  2012 edition p. 341 (2007-08 to 2009-10), 2016 p. 571 (2010-11), 2017 p. 575 (2011-12), 2018 p. 587 (2012-13),
  2022 p. 653 (2013-14 to 2017-18), 2025 p. 653 (2021-22 to 2024-25). Overlapping editions agree.
- **Grades**: never mapped between editions. For each year the edition's own grades give the lowest, mean (main
  result) and highest price. This is our choice.
- **Resampling**: districts in the same year share prices and weather, so ranges resample whole periods, not
  districts.

## Limits

- **Only 5 periods.** The 95 % ranges come from resampling 5 numbers and are rough.
- **The price series has a gap.** BBS prints harvest-time prices for 2007-08 to 2017-18 and 2021-22 onward. The 2019,
  2020 and 2022 editions repeat 2013-14 to 2017-18 (the 2020 edition's title says "to 2019-20", but its columns stop at
  2017-18). Wheat yields stop at 2021-22, so no complete period exists after 2017-18. The 2021 edition is not linked on
  the BBS page (its slot opens the BBS Citizen's Charter).
- **Aus has prices only from 2015-16**, so Aus was allowed only in the last period, for every method.
- **Before costs, more crops always earn more.** That is where most of the exact search's lead comes from.
- **The cost check mixes years.** 2020 costs (Agriculture Sample Census 2020, HYV rows of tables 8.2–8.5 of the 2025
  edition, by division) are subtracted from 2008–2018 incomes, so the numbers are negative and are **not profit**. They
  only show that the ranking changes once costs count. In BBS table 8.4 the HYV Boro rows for Khulna, Rajshahi and
  Sylhet are identical to the HYV Aman rows, which looks like a copying error; the national HYV Boro cost was used
  for those three divisions.
- **Low, rain-fed land is missing**: Aman-Boro plants nothing there, so those rows were dropped for every method.
- **Mustard check** (separate; 2021 harvest left out; harvest year shifted −1, 0 and +1): only 2 periods have mustard
  prices and yields. The best fixed rotation won in every shift (shift −1: 1 period only). Mung was not used.
- **National prices, district yields.** No district prices exist. Farm-gate prices, quality and selling time are not
  modelled.
- Nothing was tuned after seeing results.
