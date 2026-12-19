# Price and cost data check (Phase 6a)

This check covers farm-gate and wholesale prices and production costs for Aman, Aus, Boro, wheat, mustard and mung. **Nothing was built.** The files read are kept in `backend/data/raw/prices/`, which Git ignores; none is committed. Checked 19 December 2026.

## Summary

| Crop | Price (national, paddy where relevant) | Cost | Real profit possible? |
|---|---|---|---|
| Aman | Yes: BBS harvest-time 2010-11 onward; DAM monthly 2020-21 onward | BBS Sample Census 2020 by division; IGC 2023-24 (one division, model budget) | **Yes, for the cost years only** |
| Boro | Yes, same sources | Same as Aman | **Yes, for the cost years only** |
| Aus | Yes, from 2015-16 (BBS) and 2020-21 (DAM); many months missing | BBS Sample Census 2020 only | **Yes, one cost year; thin price data** |
| Wheat | Yes, same sources as Aman | BBS Sample Census 2020; IGC 2023-24 | **Yes, for the cost years only** |
| Mustard | Yes, same sources | IGC 2023-24 only (model budget, not a survey) | **Experimental only**: one modelled cost |
| Mung | Yes, BBS and DAM; DAM has gaps | **None found** | **No**: show no profit |

**No price or cost series has district values.** Prices are national averages, and BBS costs are by division (8 divisions). A per-district profit would apply national or divisional numbers to each district, and must say so.

## Prices

| Source | Crops | Years | Districts | Unit | Paddy or milled | Type | Terms | Table opened? |
|---|---|---|---|---|---|---|---|---|
| BBS Yearbook of Agricultural Statistics, table "Harvest Time Market Price of Agricultural Crops" (10.3.1 in the 2016 edition; 10.5.1 in 2025) | Aman, Aus, Boro paddy; wheat; mung; mustard | 2016 edition: 2010-11 to 2015-16. 2025 edition: 2021-22 to 2024-25. Editions 2012 to 2025 are online. | National only | Tk per quintal (100 kg) | **Paddy** | Harvest-time market price | Not found on the BBS page (plan: "BBS reuse terms are unconfirmed") | **Yes**: 2016 and 2025 editions |
| BBS Yearbook 2025, table 10.5.2 "Farmers received average monthly Market Price" | Paddy and milled rice by season and grade; others | 2019-20 to 2023-24 | National only | Tk per quintal | Both, separate rows | Farm-gate (received by farmers) | Not found | **Yes**, but the text layout is scrambled; values must be read from the PDF page |
| DAM, "পণ্য ভিত্তিক কৃষক প্রাপ্ত পাইকারী গড় বাজারদর" (average wholesale price received by farmers, by commodity), https://dam.gov.bd/pages/static-pages/6922dc0f933eb65569e0e38c | Paddy for Boro, Aman and Aus (fine, medium, coarse); wheat (red, white); mung; mustard | Monthly: July 2020 to June 2023 (financial years), then January 2024 to July 2026. **July to December 2023 is missing.** | National only | Tk per 100 kg | **Paddy**; milled rice in separate rows | Farm-gate wholesale | Not found on the page | **Yes**: all six PDFs |
| WFP Bangladesh food prices (HDX, CC BY-IGO), https://data.humdata.org/dataset/wfp-food-prices-for-bangladesh | Milled rice (retail; wholesale Dhaka only), wheat (wholesale Dhaka 1998-2017), mung (retail 2024-26, 2 districts) | 1998-2026 | Up to 63 for some retail items | Tk/kg or Tk/100 kg | **Milled** rice only | Retail; wholesale only in Dhaka | CC BY-IGO | **Yes**: full CSV |
| FAOSTAT producer prices | - | - | National | - | - | - | CC BY 4.0 | **No**: the API needs an account token |

**Problems found in the tables:**
- **Grade names change.** The 2016 BBS edition splits paddy into Local, HYV and Pajam. The 2025 edition splits it into Coarse, Medium and Fine (Saru). The two cannot be joined without a stated mapping.
- **DAM text is misaligned.** The 2020-21 to 2022-23 PDFs use a legacy Bangla font, and their columns come out shifted when extracted. They must be checked by hand against the PDF.
- **Some DAM values look wrong:**
  - Red wheat, 2020-21: 1,761-1,904 Tk until December, then 7,547-9,966 Tk from January.
  - Red wheat, 2024: annual average 3,837 Tk, higher than every monthly value.
  - Coarse Aus, 2025: 1,388 Tk in February and March.
  - These need checking before use and must not be smoothed silently.
- **Aus paddy has many gaps:** none before 2015-16 in BBS, and many empty months in DAM.
- **Mung has many gaps in DAM:** most months are missing in 2024 and 2025.

## Costs

| Source | Crops | Year | Area | Unit | Paddy or milled | What it includes | Terms | Table opened? |
|---|---|---|---|---|---|---|---|---|
| BBS Yearbook 2025, tables 8.2-8.5 "Productivity and expenditure of Aus / Amon / Boro / Wheat by Division"; source line: "Agriculture Sample Census-2020, BBS" | Aus, Aman, Boro (local, HYV, hybrid for each); wheat | One census year (exact reference season not stated in the rows read) | National and 8 divisions | Tk per acre, with yield (tonnes per acre), value of crop per acre and by-product value per acre | Paddy (yields such as 1.59 t per acre for HYV Aus fit paddy) | Expenditure categories **not checked**. Unknown whether family labour and land rent are included. | Not found | **Yes**, for Aus; the headers of the other tables were read |
| IGC Final Report BGD-25165 (April 2026), "Crop Cost and Return Guide for Bangladesh", Al-Amin et al., https://www.theigc.org/sites/default/files/2026-05/Amin-Aman-DeBoer-Antu-Azanta-Joy-Final-Report-April-2026.pdf | Aman, Boro, wheat, mustard (also maize, lentil). **No Aus, no mung.** | 2023-24 | One representative division per crop (Aman: Rangpur) | BDT per hectare, for 4 mechanisation scenarios and 2 machinery markets | Grain price from DAM's yearly average wholesale price; Aman 32,116 BDT/t fits paddy | Itemised operating costs, interest, land rent and machinery. Built from published data, expert interviews and BADC/DAM prices, **not a farm survey**. | No licence stated | **Yes**: Table 1 (Aman) |
| DAM, "2025 summer 6 crops: cost of production and fair price" (scanned PDF), https://objectstorage.ap-dcc-gazipur-1.oraclecloud15.com/n/axvjbnqprylg/b/V2Ministry/o/office-dam/2024/12/feed56039a284f9dac9594ea4a732146.pdf | **Unknown** | 2025 | ? | ? | ? | ? | Not found | **Opened, not readable**: the scan is split into 326 image strips and has no text layer |
| DAM, "2023 summer crops: cost of production and price spread" (scanned PDF) | 10 summer vegetables only, none of our crops | 2023 | National, 6-23 districts per crop | Tk per acre | - | - | Not found | **Yes**: contents page |
| BRRI, BARI | - | - | - | - | - | - | - | No national cost series found. Only one-off study figures, which are not used. |

## Please download or check by hand

1. **The DAM 2025 "summer 6 crops" cost report** (URL above). Please check which six crops it covers. If Aus or mung is among them, it may give a second cost year.
2. **BBS Yearbooks 2017 to 2024** (links on https://bbs.gov.bd/pages/static-pages/6922e0d6933eb65569e28cbf). These are open; I did not open them only to save time. They should fill the harvest-price years 2016-17 to 2020-21, and they may hold earlier "productivity and expenditure" tables, giving more cost years.
3. **Terms of use for BBS and DAM data.** No terms were found on either site. Please confirm before any value is shown on the website.
4. **FAOSTAT** (optional national cross-check): needs a free account token.

No site blocked access in this check, and nothing was worked around. The only failures were the unreadable DAM scan and FAOSTAT's token requirement.

## Recommendation for 6b

- **Profit for Aman, Boro, Aus and wheat**, using the BBS Sample Census 2020 costs by division, with the harvest-time paddy price **of the same crop year**.
  - Use IGC 2023-24 as a second cost year for Aman, Boro and wheat. Label it a model budget for one division.
  - Do not carry a cost to another year unless a stated price index is used. None has been chosen yet, so profit is shown only for years that have a cost.
- **Mustard:** show profit only as "experimental", from the single IGC model budget, or show none. Your choice.
- **Mung:** no profit. Keep the sample income score, labelled as sample.
- **Paddy throughout.** Our yields are paddy, BBS harvest prices are paddy, and BBS and IGC costs are per tonne of paddy. Milled rice prices (WFP, DAM rice rows) are not used for profit.
- **Low, middle and high price:** use the lowest, median and highest of DAM's monthly farm-gate prices in the harvest months of that crop year. Months with a value flagged above stay out until checked.
- **Backtest (Phase 7):** profit is available for only one or two cost years, which is too few for a yearly backtest. The backtest should use relative yield, as the plan allows.
