# AquaCrop feasibility (Phase 4a, paused)

Phase 4 is paused. aquacrop was **not installed**, and **no paper was downloaded**. Everything below comes from package metadata, search results, abstracts, and public data pages read on 19 December 2026. Until Phase 4 resumes, every rain-drop result uses the existing rules, labelled "rule-based".

## Decision per crop

| Crop | Decision | Reason |
|---|---|---|
| Boro | **Not decided** | Bangladesh calibrations exist (Maniruzzaman et al. 2015; Hossain et al. 2021), but no parameter value has been read in a full text. |
| Wheat | **Not decided** | A Bangladesh calibration exists (Mustafa et al. 2017), but no parameter value has been read in a full text. |
| Aman | **Keep the existing rule** | No AquaCrop calibration for rainfed transplanted Aman in Bangladesh was found. Boro values cannot be assumed to transfer. |
| Aus, mustard, mung | Keep the existing rule | Not searched, as the plan says (only with defensible published parameters). |

## The aquacrop package

From PyPI metadata (`https://pypi.org/pypi/aquacrop/json`):

| Item | Value |
|---|---|
| Latest version | 3.1.2 |
| Licence | Apache-2.0 |
| Python | `>=3.10`; classifiers list 3.10 to 3.13 |
| Dependencies | numpy, pandas, tqdm, matplotlib, seaborn |
| Wheel | pure Python (`py3-none-any`) |
| Source | https://github.com/aquacropos/aquacrop |

- **Not checked:** the built-in crop list and the package example result. Both need the package installed.
- It needs pandas, matplotlib and seaborn, so it can only go in `backend/requirements-train.txt`, never `requirements-render.txt`.

## Parameter sources

No parameter value below has been read in a paper, so none is filled in. "Seen" means what was actually visible.

| Paper | Crop, site | What was seen | Open copy (found through OpenAlex, not opened) |
|---|---|---|---|
| Maniruzzaman et al. 2015, *Agric. Water Manage.* 159:331-340, doi 10.1016/j.agwat.2015.06.022 | Irrigated dry-season rice, BRRI Gazipur, 2008-09 and 2009-10; three irrigation regimes (continuous standing water; 3 or 5 days after water disappears) | **Abstract only**, via RePEc; cut off after "The model calibration yielded 0.94" | Submitted version: https://hdl.handle.net/11250/4817084 |
| Hossain et al. 2021, *Int. J. Agronomy*, doi 10.1155/2021/9963201, CC BY | Boro BRRI dhan28, Gazipur, 2014-15; coefficients reportedly taken from Maniruzzaman et al. | **Search snippet only**: a table comparing default BR14 with BRRI dhan28 | Publisher PDF (gold open access): https://downloads.hindawi.com/journals/ija/2021/9963201.pdf |
| Mustafa, Vanuytrecht & Huysmans 2017, *Agric. Water Manage.* 191:124-137, doi 10.1016/j.agwat.2017.06.011 | Wheat, drought-prone Bangladesh; deficit irrigation, soil fertility, soil texture | **Search snippets only**; site, variety and parameters not seen | Lirias: https://lirias.kuleuven.be/handle/123456789/595199 ; WUR (accepted version): https://research.wur.nl/en/publications/combined-deficit-irrigation-and-soil-fertility-management-on-diff |

- The publisher pages (ScienceDirect, Wiley, Hindawi), ResearchGate and the University of Canberra portal returned HTTP 403 to automated access. No workaround was tried.
- One search snippet cites a separate study, "Simulation of Boro Rice Yield in South-west Coastal Bangladesh Using the AquaCrop Model" (ResearchGate 280578342), with a few values. It was not opened, so they are not used.

**For each crop, parameters to read before use:**
- base and upper temperature
- plant density
- initial and maximum canopy cover (CCo, CCx), canopy growth and decline (CGC, CDC)
- timing of emergence, maximum canopy, senescence, flowering and maturity (days or GDD)
- minimum and maximum rooting depth
- normalised water productivity (WP*), reference harvest index (HIo), crop coefficient (KcTr,x)
- water-stress thresholds and shapes for expansion, stomata, senescence and pollination
- aeration stress
- cold and heat stress temperatures

Each value must be tagged "read in the paper", "seen only in an abstract", or "package default".

## Daily weather

AquaCrop needs daily rain, minimum and maximum temperature, and reference evapotranspiration (ET0). Our CHIRPS file is monthly. Daily rain will not be made up from monthly totals.

| Input | Candidate | Account | Terms | Limit |
|---|---|---|---|---|
| Rain | CHIRPS v3.0 daily (`https://data.chc.ucsb.edu/products/CHIRPS/v3.0/daily/final/`, `rnl` from 1981, `sat` from 1998) | None (open folder) | "public domain ... licensed under CC BY 4.0"; citation doi 10.15780/G2JQ0P | **Not observed daily.** Per the readme, 5-day totals are split into days using ERA5 (`rnl`) or IMERG (`sat`) ratios. When those show no rain, the total is spread evenly, which "can create artificial runs of consecutive wet days". CHC recommends 5-day or monthly totals where possible. File sizes not checked. |
| Rain | ENACTS-BMD (Bangladesh Meteorological Department, daily 0.05°, from 1981) | Unknown | Unknown (a preprint is said to state CC BY 4.0; not confirmed) | Preprint page blocked; access and licence not confirmed. Possibly the better daily source. |
| Rain | NASA POWER `PRECTOTCORR` | None | Citation requested | **Not usable**: POWER rain jumps in 2016 (see `docs/data-sources.md`). |
| Max/min temperature, solar radiation, humidity, wind at 2 m | NASA POWER daily, AG community (`T2M_MAX`, `T2M_MIN`, `ALLSKY_SFC_SW_DWN`, `RH2M`, `WS2M`) | None | Citation requested; no licence text found | Confirmed with a 3-day request for Rajshahi (24.37 N, 88.6 E), November 2020. Grid is 0.5°. |
| ET0 | Computed with FAO-56 Penman-Monteith from the POWER variables above | - | - | POWER gives no ET0. Its `EVPTRNS` is actual evapotranspiration, not ET0. |

## Not done

- No package example run, no wheat trial for Rajshahi, no simulation.

## What is needed to resume

1. Your approval to install aquacrop 3.1.2 in a separate environment, not in `backend/.venv`.
2. The three papers, either downloaded by hand from the open copies above, or your approval for me to download them.
3. A choice of daily rain source: CHIRPS v3 daily (with its disaggregation limit stated), or ENACTS-BMD if its access and licence can be confirmed.
4. Then: list built-in crops, run the package example against its documented result, fill the parameter tables with sources, run the Rajshahi wheat trial, and give a go or no-go for Boro and wheat.
