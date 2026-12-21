<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/brand/banner-dark.svg?v=2">
    <img alt="AgroOrbit: Test next season before you plant it." src="docs/brand/banner-light.svg?v=2" width="100%">
  </picture>
</p>

<h1 align="center">AgroOrbit</h1>

<p align="center"><b lang="bn">বোনার আগেই পরের মৌসুম যাচাই করুন</b><br>Test next season before you plant it: a bilingual crop-rotation planner for Bangladeshi farmers</p>

<p align="center">
  <img src="https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB" alt="React 19">
  <img src="https://img.shields.io/badge/TypeScript-strict-3178C6?logo=typescript&logoColor=white" alt="TypeScript strict">
  <img src="https://img.shields.io/badge/python-3.13-3776AB?logo=python&logoColor=white" alt="Python 3.13">
  <img src="https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/LangGraph-agent-1C3C3C?logo=langchain&logoColor=white" alt="LangGraph agent">
  <img src="https://img.shields.io/badge/tests-271%20passing-2ea44f" alt="271 tests passing">
  <img src="https://img.shields.io/badge/API-live%20on%20Render-46E3B7?logo=render&logoColor=black" alt="API live on Render">
  <img src="https://img.shields.io/badge/site-live%20on%20Vercel-000000?logo=vercel&logoColor=white" alt="Site live on Vercel">
  <img src="https://img.shields.io/badge/license-MIT-blue" alt="MIT license">
</p>

<p align="center">Built by Team Last Call for <b>Aethermind 2026</b> at BRAC University, Agriculture track.</p>

| | |
|---|---|
| **Live site** | <https://agroorbit-prototypelast-call.vercel.app> (English and Bangla; switch at the top right) |
| **Live API** | <https://agroorbit-api-drgu.onrender.com> · interactive docs at [`/docs`](https://agroorbit-api-drgu.onrender.com/docs) |
| **Repository** | <https://github.com/Turjo101365/AgroOrbit> |

<p align="center">
  <img src="docs/screens/overview.webp" width="1200" alt="AgroOrbit overview: &quot;Test next season before you plant it&quot; with a before/after field swipe">
</p>

## Contents

- [Overview](#overview)
- [Screenshots](#screenshots)
- [Architecture](#architecture)
- [Request lifecycle](#request-lifecycle)
- [Rule engine](#rule-engine)
- [Agent](#agent)
- [Reinforcement learning](#reinforcement-learning)
- [Yield estimate](#yield-estimate)
- [Backtest](#backtest)
- [Leaf disease check](#leaf-disease-check)
- [Results](#results)
- [Quick start](#quick-start)
- [Deploy](#deploy)
- [Configuration](#configuration)
- [Reliability](#reliability)
- [Limitations](#limitations)
- [Security and privacy](#security-and-privacy)
- [AI disclosure](#ai-disclosure)
- [Credits](#credits)
- [Team](#team)

## Overview

Farmers in flood- and drought-prone districts choose next season's crops by habit, with no simple way to compare rotations or to see which plan survives a weaker monsoon. AgroOrbit lets a farmer pick a plot, lay out two years of crops, say what matters to them, and test each plan against 10 to 40 % less rain. A rule engine makes every score; an AI agent only explains it, and every answer shows its source.

Two rules hold everywhere: **rules score, AI explains**, and **RL proposes, rules decide**. Rotation scores are sample values; climate figures are real NASA POWER data for Sunamganj (25.07 N, 91.40 E, 1995 to 2024).

### What is real, simulated, rule-based or sample

| Part | Kind |
|---|---|
| Climate record (NASA POWER), CHIRPS rain years, district yields (BBS via FEWS NET and Mendeley datasets), BBS harvest prices and 2020 costs | **Real data** |
| 5-day weather forecast on the Crop health page (rain, humidity, wind) | **Real data**, fetched live by the browser from Open-Meteo; the 20 mm spray advice is a simple rule |
| Rotation scores, rain losses, plots and their field details | **Sample values** written for the demo, not field results |
| Flood, water and soil pH checks; crop windows | **Rule-based**, simplified, not yet checked by an expert ([form](docs/expert-review.md)) |
| Next-crop plan (exact search) and RL agents | **Simulated**: they optimise the sample rule scores over past rain years |
| Yield estimate | **Statistical model** trained on real district yields; a separate estimate that never changes a rule score |
| Backtest | Real yields and prices, district averages, **before costs** ([docs/backtest.md](docs/backtest.md)) |
| Leaf photo check | Small image model; met its shipping rule, but tested only on photos from the collections it learned from ([docs/leaf-model.md](docs/leaf-model.md)) |

### Key features

- **Eight screens:** overview, field, climate, planner, compare, stress test, crop health and Ask AgroOrbit, in Bangla and English, light and dark.
- **Weighted scoring:** five factors (climate, water, soil, crop fit, income) that the farmer re-weights with sliders or presets.
- **Rain stress test:** each rotation's score after 10, 20, 30 or 40 % less rain, and its Adaptation Margin, the largest drop it survives above a safe line.
- **Plot rule check:** the Planner checks every crop against the plot's monsoon flood, water (rain, soil moisture and irrigation) and soil pH, and says why a crop is refused.
- **Next-crop plan:** an exact search ranks what can go in next and shows the whole plan, the worst of the 23 past rain years, and each refused crop with the rule's reason. The farmer picks 1, 2 or 3 crops a year (default 2).
- **Yield estimate:** beside the rule score, a normal-season yield for the top crop in the district (t/ha, likely range, harvest year, low-confidence label), from a statistical model of past district yields. It never changes a score; if the server is away it says the estimate is unavailable.
- **Backtest:** on real district yields and BBS harvest prices, before costs, shown with its bad news (it loses once 2020 costs are subtracted).
- **Checked answers:** the LangGraph agent answers in the asker's language, cites a guide or the rule engine, and rejects any number that did not come from a tool.
- **Voice questions:** a microphone button on the Ask page types a spoken question in Bangla (`bn-BD`) or English with the browser's own speech recognition; the farmer checks the text and presses Ask, and the NVIDIA Nemotron model writes the answer. NVIDIA's hosted speech models open to our key do not accept Bangla, so speech stays in the browser (Chrome sends audio to Google's speech service; the page says so).
- **Listen to an answer:** a Listen button beside each finished answer on the Ask page reads it aloud, one sentence at a time, with the browser's own voice (`speechSynthesis`), in the answer's language. It never plays by itself. If the browser has no Bangla voice it says so instead of reading Bangla with an English voice (Microsoft Edge usually has one). Some browsers send the text to an online voice service to speak it.
- **Leaf disease check:** a photo of one rice leaf goes to a small ONNX model on the server, which names the likely disease out of 9 (with Tungro), says "not a rice leaf", or says "not sure". It never gives a dose and always sends the farmer to the agriculture officer. Version 2 met every mark of a rule fixed before training, but its field test came from the same photo collection it trained on (see below).
- **Live 5-day forecast:** the Crop health page asks Open-Meteo for daily rain, average humidity and highest wind at 25.07° N, 91.40° E (Sunamganj), straight from the browser, so it works while our server sleeps. Advice comes only from the real forecast: on days with 20 mm of rain or more it says not to spray and to clear drains. If Open-Meteo fails, the page shows the last real forecast saved in that browser if it is under 24 hours old, clearly labelled with the time it was saved and without days already past; otherwise it says "Forecast unavailable" and offers a retry. It never shows example numbers.
- **Saved plans:** the planner keeps up to 5 named plans in the browser ("Saved on this device only"); nothing is sent to the server.
- **Soil reports:** a photo and the values from a soil test card are saved to the database for the plot, after the farmer confirms them.
- **NVIDIA models:** with the team's key, `nvidia/nemotron-3.5-super-vl-120b-a12b` writes the agent's answers in Bangla or English, about 1.3 s per answer, with its hidden reasoning turned off.
- **Works offline:** if the server cannot be reached, the site falls back to built-in data and scripted answers.

### Endpoints

| Method and path | Purpose |
|---|---|
| `GET /health` | Up check, database check, whether a model key is set |
| `GET /crops`, `GET /climate` | Crop calendar; NASA POWER yearly and monthly rain and soil wetness |
| `GET /rotations` | Rotations with factor scores and rain losses |
| `POST /rotations/score` | Ranked rotations for given weights and rain drop |
| `POST /rotations/place` | Season slots over two years, or the crop that does not fit |
| `POST /rotations/margin` | Largest rain drop a rotation survives above the safe line |
| `POST /rotations/check` | Rule scores and flood, water and soil checks for any crop list, optionally on one plot |
| `GET /plots`, `POST /plots`, `GET /plots/{id}` | Plots with land type and irrigation |
| `POST /plots/{id}/soil`, `PATCH /soil/{id}` | Save a soil report (photo and values), then confirm or correct it |
| `POST /plans`, `GET /plans/{id}` | Save and load a planner layout |
| `POST /agent/ask`, `GET /agent/runs/{id}` | Agent answer with sources, checks and steps |
| `POST /rl/propose`, `GET /rl/policies` | Next-crop proposals with rule checks; trained policies against baselines |
| `POST /health/leaf` | Rice leaf photo (JPEG, PNG or WebP, up to 10 MB, never stored): top 3 answers, "not a rice leaf" or "not sure", fixed advice, blight confusion note |
| `GET /ml/baselines` | Leave-one-year-out results of the ML baselines, when trained |

There is no authentication; this is a public demo and all plots are samples.

## Screenshots

Every page, one picture each, captured from the live site on 11 December 2026 with the API connected. The last row shows the two server features: the Planner's rule check with next-crop ideas, and an answer from the agent with its source and checks.

<table>
<tr><td width="50%" valign="top"><img src="docs/screens/pages/overview.webp" alt="Overview"><br><sub><b>Overview</b></sub></td><td width="50%" valign="top"><img src="docs/screens/pages/field.webp" alt="Your field"><br><sub><b>Your field</b></sub></td></tr>
<tr><td width="50%" valign="top"><img src="docs/screens/pages/climate.webp" alt="Climate (NASA POWER)"><br><sub><b>Climate (NASA POWER)</b></sub></td><td width="50%" valign="top"><img src="docs/screens/pages/planner.webp" alt="Season planner"><br><sub><b>Season planner</b></sub></td></tr>
<tr><td width="50%" valign="top"><img src="docs/screens/pages/compare.webp" alt="Compare rotations"><br><sub><b>Compare rotations</b></sub></td><td width="50%" valign="top"><img src="docs/screens/pages/stress.webp" alt="Rainfall stress test"><br><sub><b>Rainfall stress test</b></sub></td></tr>
<tr><td width="50%" valign="top"><img src="docs/screens/pages/health.webp" alt="Crop health"><br><sub><b>Crop health</b></sub></td><td width="50%" valign="top"><img src="docs/screens/pages/ask.webp" alt="Ask AgroOrbit"><br><sub><b>Ask AgroOrbit</b></sub></td></tr>
<tr><td width="50%" valign="top"><img src="docs/screens/pages/planner-check.webp" alt="Planner: rule check on the Canal plot and what to plant next"><br><sub><b>Planner: rule check and next-crop ideas (server)</b></sub></td><td width="50%" valign="top"><img src="docs/screens/pages/ask-answer.webp" alt="Ask AgroOrbit: an answer with its source and three passing checks"><br><sub><b>Ask: checked answer with its source (server)</b></sub></td></tr>
</table>

## Architecture

```mermaid
flowchart LR
    U["Farmer's browser"] --> W["React site (Vercel)"]
    W -- "HTTPS JSON" --> A["FastAPI (Render)"]
    W -. "server away" .-> L["Built-in data and scripted answers"]
    A --> R["Rule engine"]
    A --> G["LangGraph agent"]
    G --> R
    G --> K["LangChain guide search"]
    G -. "only with a key" .-> N["NVIDIA Nemotron 3.5 Super VL"]
    A --> LF["Leaf model (ONNX)"]
    A --> P["Next-crop proposals"]
    P --> R
    A --> DB[("Database: plots, soil reports, plans, agent runs, RL policies")]
```

| File | Responsibility |
|---|---|
| `frontend/src/data.ts` | Crops, sample rotations, plots, NASA POWER climate |
| `frontend/src/lib.ts` | Browser copy of the rule engine: score, placement, margin, scripted answers |
| `frontend/src/api.tsx` | API client, connection state, fallback to built-in data |
| `frontend/src/pages/` | Overview, the tool pages (field, climate, planner, compare, stress, ask) and crop health |
| `frontend/src/components/` | Header, footer, field scene, soil report upload, charts |
| `backend/app/main.py` | App start, CORS, routes; creates and seeds the database on first start |
| `backend/app/api/core.py` | Health, crops, climate, rotations, plots, soil reports, plans |
| `backend/app/api/ai.py` | Agent, RL and ML endpoints |
| `backend/app/rules/engine.py` | The only place scores are made: placement, score, stress test, margin, land, water and soil checks |
| `backend/app/agent/retriever.py` | LangChain loader, splitter, NVIDIA or word-match (BM25) retriever |
| `backend/app/agent/graph.py` | LangGraph agent with verify and retry |
| `backend/app/rl/` | Gymnasium farm simulator, exact rotation search (proposals), and DQN, Double DQN, offline RL, MaskablePPO as an offline experiment |
| `backend/app/ml/leaf_model.py`, `leaf_data.py`, `train_leaf.py` | Leaf photo preparation and serving (NumPy and Pillow only); data cleaning; training and the one-time test |
| `backend/models/leaf_v2.onnx` | The served leaf model and its reports (`leaf_*_v2.json`); v1 kept for rollback |
| `backend/app/ml/baselines.py` | Logistic regression, LightGBM and XGBoost, leave one year out |
| `backend/app/db/` | Twelve tables, connection, seed data |
| `backend/data/guides/` | Guide notes with source links, used by the retriever |
| `backend/migrations/` | Alembic migrations |
| `backend/tests/` | pytest |

## Request lifecycle

A question on the Ask page:

```mermaid
sequenceDiagram
    participant F as Farmer
    participant W as Site
    participant A as API
    participant G as Agent
    participant R as Rule engine
    F->>W: "বৃষ্টি ২০% কমলে কী হবে?"
    W->>A: POST /agent/ask (question, weights, plot)
    A->>G: run the graph
    G->>G: detect Bangla, route "rain"
    G->>R: rank rotations at 20 % less rain
    R-->>G: Rotation A 76.6, Rotation C loses 17
    G->>G: draft, then verify numbers, source and language
    G-->>A: answer, sources, checks
    A-->>W: saved as an agent run
    W-->>F: answer in Bangla with its source and checks
```

## Rule engine

`backend/app/rules/engine.py` is a port of `frontend/src/lib.ts`, so the site and the API give the same scores, with three checks added on the server.

| # | Step | What it does |
|---|---|---|
| 1 | Placement | Each crop takes its next open season over two years (48 half-months from 1 July), or the engine names the crop that does not fit |
| 2 | Score | Weighted average of the five factors with the farmer's weights |
| 3 | Stress test | Score after 0, 10, 20, 30 or 40 % less rain |
| 4 | Margin | Largest tested drop that stays at or above the safe line (default 70) |
| 5 | Land | Low land floods July to October, so crops there are refused; medium-low land floods August and September, which rice stands |
| 6 | Water | Rain plus soil moisture against the crop's monthly need; below 65 % without irrigation, the crop is refused |
| 7 | Soil | pH limits per crop, and no rice on sand, only from a soil report the farmer has confirmed |

Each check returns pass, fail or "not checked", with a reason in Bangla and English.

Default weights, which the farmer can change:

```mermaid
pie showData
    title Default factor weights
    "Climate" : 25
    "Water" : 20
    "Soil" : 25
    "Crop fit" : 20
    "Income" : 10
```

## Agent

```mermaid
flowchart LR
    Q["Question"] --> D["detect: Bangla or English"]
    D --> R["route: ranking, rain, water, soil, guide, source"]
    R --> T["tools: rule engine, database, guide search"]
    T --> DR["draft: Nemotron, or template without a key"]
    DR --> V{"verify"}
    V -- pass --> A["answer + sources + checks"]
    V -- "fail, up to 2 retries" --> T
    V -- "still failing" --> FB["rule engine results, marked unchecked"]
```

The verify step checks that every number in the answer appears in the tool results, that a source is present, and that the answer is in the asker's language. Every run is saved in `agent_runs`; with a LangSmith key, every node is also traced.

## Reinforcement learning

| Part | Definition |
|---|---|
| Episode | Two crop years on one plot |
| State | Time in the plan, land type, last two crops, this year's rain drop, irrigation, soil pH group |
| Action | One of six crops, or leave the land fallow for three months |
| Rule mask | Crops the rule engine refuses are blocked before the agent picks |
| Reward | Rule score of the season after the rain drop, minus a penalty for repeating a crop |
| Weather | Each year's rain drop is drawn from the 1995 to 2024 NASA POWER record |

Agents: DQN, Double DQN and offline RL (conservative Q-learning) in our own PyTorch trainer, and PPO from sb3-contrib (MaskablePPO). Each is compared with two rules-only baselines over the same 300 simulated runs. Training runs on a laptop and the API does not use the trained policies. Next-crop ideas come from an exact search over the simulator (`app/rl/search.py`), which picks the plan with the best score averaged over CHIRPS rain years for Sunamganj (2003-2025), before rain is known; results are in `docs/rotation-search.md`. All RL and search results are simulated, not field results.

## Yield estimate

One model per crop, picked by fixed rules (method and data rules: [docs/data-sources.md](docs/data-sources.md)). The rule that a model must cut the error by at least 2 % was set after seeing the first results. Errors are on held-out years, t/ha.

| Crop | Served model | Typical error (RMSE) | Error cut against the district average | 80 % range covered |
|---|---|---|---|---|
| Aman | District trend | 0.23 | 34 % | 83 % (3 test years) |
| Aus | Damped trend | 0.32 | 31 % | 72 % (3 test years) |
| Boro | District trend | 0.27 | 20 % | 80 % (6 test years) |
| Wheat | Flat trend | 0.68 | 17 % | 85 % (12 test years) |
| Mustard | Flat trend | 0.19 | 9 % | 77 % (only 2 test years) |
| Mungbean | District average | 0.25 | none (no model beat the average) | 78 % (only 2 test years) |

Future weather is unknown, so every estimate is for a normal season, and estimates for 2027 are up to 5 years past the latest data.

## Backtest

Full table, chart and limits: [docs/backtest.md](docs/backtest.md). Real district yields x that crop year's BBS national harvest price, Tk per bigha over two years, **before costs**, 64 districts, 5 non-overlapping two-year periods (2008–09 to 2017–18), Aman, Aus, Boro and wheat, 2 crops a year.

| Method | Mean, before costs |
|---|---|
| Exact search | 26,570 |
| Aman-Boro | 23,473 |
| Best fixed rotation chosen from past data | 23,313 |
| Fair greedy | 23,167 |

The search optimises our sample rule scores, not income. Most of its lead comes from fitting one more crop into two years on rain-fed land; on irrigated land three of the four methods chose the same plan. With BBS 2020 costs subtracted it **loses** to every other method. Only 5 periods, and districts in one year are not independent.

## Leaf disease check

Full method, numbers and decision: [docs/leaf-model.md](docs/leaf-model.md). The shipping rule was committed before the test photos were read.

| Step | What we did |
|---|---|
| Data | "Original Images" (1,701 photos, 8 classes, CC BY 4.0) plus 60 % of RiceLeafBD Bangladesh field photos (bacterial leaf blight, brown spot, healthy, Tungro), split by near-copy group before training; "not a rice leaf" from Caltech-101 objects and PlantDoc leaves, with train, threshold and test categories kept apart |
| Model | MobileNetV3-Large (same size as v1), 3 seeds, 197 minutes on a laptop CPU; exported to ONNX (matches PyTorch within 0.000004) |
| "Not sure" | Threshold 0.74, chosen on validation photos only |
| Serving | The API prepares a photo exactly as training did (tested), refuses extreme sizes, keeps it in memory only, and returns only sentences from a fixed list |

Final test, run once; v1 and v2 on the same photos:

| Mark | Ship needs | v2 | v1 |
|---|---|---|---|
| Internal test, macro F1 | ≥ 0.85 | 0.871 | 0.851 |
| Held-out field photos, macro F1 (3 shared classes) | ≥ 0.70 | 0.970 | 0.516 |
| Bacterial leaf blight recall, field | ≥ 0.70 | 0.918 | 0.059 |
| Everyday objects answered "not a rice leaf" or "not sure" | ≥ 80 % | 100 % | 82 % |
| Other plants' leaves answered the same | ≥ 80 % | 100 % | 59 % |
| Peak API memory | ≤ 400 MB | 203 MB | 224 MB |

Decision by the rule: **ship v2**. Limits: the held-out field photos come from the same collection, cameras and fields v2 trained on, and v1 never saw that collection, so real farmer photos may score much lower. Sheath blight, blast, scald, hispa and narrow brown spot have no field photos, so their field accuracy is unknown, and the page still says it cannot tell sheath blight from bacterial leaf blight.

## Results

Checked on 11 December 2026.

| Check | Command | Result |
|---|---|---|
| Backend tests | `cd backend && .venv\Scripts\python -m pytest -q` | 259 passed, 3 skipped, 1 expected failure (20 December 2026, branch `final-night`) |
| Frontend tests | `cd frontend && npm test` | 12 passed (forecast, saved plans, money) |
| Frontend type check and build | `cd frontend && npm run build` | Pass |
| Backend matches frontend | `tests/test_rules.py` | Same sample scores as the live site: Rotation A 82.6, B 77.3, C 68.2, current 58.2 |
| Live API | `GET /health` | `{"status":"ok","database":"ok"}` |
| Live site | Ask page on Vercel | Answers come from the server agent with sources and three passing checks |

Sample scores after less rain, from the live API with default weights:

| Rotation | Normal | −10 % | −20 % | −30 % | −40 % | Margin (line 70) |
|---|---|---|---|---|---|---|
| Rotation A (Aman → Mungbean → Boro) | 82.6 | 80.6 | 76.6 | 64.6 | 48.6 | 20 % |
| Rotation B (Aman → Mustard → Boro) | 77.3 | 75.3 | 71.3 | 61.3 | 46.3 | 20 % |
| Rotation C (Aman → Wheat → Mungbean) | 68.2 | 61.2 | 51.2 | 40.2 | 28.2 | below the line |
| Current (Boro → Aman → Boro) | 58.2 | 55.2 | 49.2 | 38.2 | 24.2 | below the line |

```mermaid
xychart-beta
    title "Sample score after less rain (default weights)"
    x-axis ["normal", "-10%", "-20%", "-30%", "-40%"]
    y-axis "score" 0 --> 100
    line [82.6, 80.6, 76.6, 64.6, 48.6]
    line [77.3, 75.3, 71.3, 61.3, 46.3]
    line [68.2, 61.2, 51.2, 40.2, 28.2]
    line [58.2, 55.2, 49.2, 38.2, 24.2]
```

Lines from top: Rotation A, B, C, current. These are sample scores, not field results.

Response time of the live API while awake, median of five calls from Bangladesh:

| Endpoint | Median |
|---|---|
| `GET /health` | 0.12 s |
| `POST /rotations/score` | 0.14 s |
| `POST /agent/ask` (template, no model key) | 0.13 s |
| `POST /rl/propose` | 0.14 s |

## Quick start

Frontend:

```bash
cd frontend
npm ci
npm run dev      # http://localhost:5173, uses the live API
npm run build    # production build in dist/
```

Backend:

```bash
cd backend
python -m venv .venv
.venv/Scripts/pip install torch --index-url https://download.pytorch.org/whl/cpu   # only for RL training
.venv/Scripts/pip install -r requirements.txt
cp .env.example .env
.venv/Scripts/uvicorn app.main:app --reload     # http://127.0.0.1:8000/docs
.venv/Scripts/python -m pytest -q               # 259 passed, 3 skipped, 1 xfailed
.venv/Scripts/python -m app.rl.train            # optional: DQN, Double DQN, PPO, offline RL
.venv/Scripts/python -m app.ml.baselines        # optional: ML baselines
```

To point the site at your own backend, run the frontend with `VITE_API_URL=http://127.0.0.1:8000`.

## Deploy

Both parts redeploy on their own on every push to `main`.

| Part | Service | URL |
|---|---|---|
| Site | Vercel project `agroorbit-prototype.last-call` | <https://agroorbit-prototypelast-call.vercel.app> |
| API | Render web service `agroorbit-api` (Singapore, free plan) | <https://agroorbit-api-drgu.onrender.com> |
| Database | Render PostgreSQL `agroorbit-db` (Singapore, free plan) | Internal only |

### Site on Vercel

| Setting | Value |
|---|---|
| Root directory | `frontend` |
| Framework | Vite |
| Build command | `npm run build` (type check, then build) |
| Output directory | `dist` |
| Routing | `frontend/vercel.json` sends every path to `index.html` |
| Environment | `VITE_API_URL` is optional; without it the site uses the Render API |

### API on Render

| Setting | Value |
|---|---|
| Runtime | Python, `PYTHON_VERSION=3.13.7` |
| Build command | `cd backend && pip install -r requirements-render.txt` |
| Start command | `cd backend && uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
| Check | `GET /health` returns `{"status":"ok","database":"ok"}` |
| Environment | `DATABASE_URL` (the database's internal URL), and optionally `NVIDIA_API_KEY` and `LANGSMITH_API_KEY` |

`requirements-render.txt` leaves out PyTorch and the ML libraries so the build fits the free plan; next-crop ideas then come from the rule engine alone. At start the API creates or upgrades its tables with Alembic and fills them with the sample data. A database made by an older version is left alone until it is stamped; follow [docs/deploy-checklist.md](docs/deploy-checklist.md).

### Connect the database

1. In the Render dashboard, open `agroorbit-db` and copy the **Internal Database URL**.
2. Open `agroorbit-api` → **Environment**, add `DATABASE_URL` with that value, and save. Render redeploys the API.
3. Check `/health`. Until this is done the API uses SQLite on its own disk, and saved soil reports are lost on every deploy.

Keys go only into the Render dashboard, never into the repository. Free plan notes: the API sleeps after about 15 minutes without traffic and takes up to a minute to wake, and the free database expires 30 days after it was created (10 January 2027).

## Configuration

Backend settings come from environment variables or `backend/.env`; see `backend/.env.example`.

| Var | Default | Meaning |
|---|---|---|
| `DATABASE_URL` | SQLite file `backend/agroorbit.db` | PostgreSQL in production; `postgres://` URLs work |
| `CORS_ORIGINS` | `http://localhost:5173` | Extra allowed origins; any `*.vercel.app` and `*.onrender.com` site is always allowed |
| `NVIDIA_API_KEY` | none | Nemotron writes answers and NVIDIA embeddings search the guides; without it, templates and word match |
| `NVIDIA_CHAT_MODEL` | `nvidia/nemotron-3.5-super-vl-120b-a12b` | Chat model (the old Llama 3.3 Nemotron Super 49B was retired by NVIDIA) |
| `NVIDIA_EMBED_MODEL` | empty | Embedding model for guide search; empty means word match. No NVIDIA embedding model worked for our key in December 2026 |
| `RENDER_API_KEY`, `RENDER_SERVICE_ID` | none | Local only: lets maintainers script Render (env vars, deploys) from their own machine; never set on Render itself |
| `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT` | none, `agroorbit` | Trace every agent node in LangSmith |
| `UPLOAD_DIR`, `POLICY_DIR` | `backend/uploads`, `backend/policies` | Soil photos and trained RL policies |
| `VITE_API_URL` (frontend) | `https://agroorbit-api-drgu.onrender.com` | API the site talks to |

## Reliability

| Layer | What it does |
|---|---|
| Fallback | The site waits up to 75 s for a sleeping server, then uses built-in data and scripted answers; requests time out after 30 to 45 s |
| Agent | Up to 2 retries when verify fails, then rule engine results marked as unchecked; a failed model call falls back to the template |
| Rule mask | RL agents can only pick crops the rule engine allows; proposals list the refused crops and why |
| Validation | Five non-negative weights, rain drop of 0, 10, 20, 30 or 40, pH 3.5 to 9.5, organic carbon 0 to 10 %, photos JPEG, PNG or WebP up to 10 MB; bad input returns 422, 413 or 415 with a reason |
| Database | Alembic migrations at start (never `create_all`); `/health` reports `database_kind` and `schema` |
| Tests | pytest: main endpoints, rule engine parity with the site, agent retry, RL mask, yield model, migrations and photo storage |

## Limitations

- Rotation scores, stress losses and plots are illustrative samples; only the climate numbers are real.
- The API runs on Render's free plan, so it sleeps when idle; the first visit can take up to a minute.
- Until `DATABASE_URL` is set, the API uses SQLite on the server's disk, and saved soil reports are lost on each deploy. Soil photos are lost on each deploy unless `STORAGE_BACKEND=supabase` is set. Free Render PostgreSQL expires after 30 days.
- Next-crop plans come from an exact search over the sample rule scores; the trained RL policies are not served.
- The yield estimate is for a normal season only; Aus and wheat errors are large, and mustard and mungbean were tested on only 2 years.
- The backtest uses national prices, district averages and only 5 periods, and does not show higher profit after costs.
- Without the team's NVIDIA key, agent answers are written by fixed templates from rule engine results.
- The leaf check is tested only on photos from the collections it learned from; no photo taken by the team or a farmer has been tested yet. Field accuracy is unknown for 5 of its 9 diseases (see [docs/leaf-model.md](docs/leaf-model.md)). Soil report photos are stored, but the values are typed by the farmer.
- The forecast is for one point near Sunamganj, not for each plot, and the 20 mm rule is a simple rule to confirm with the agriculture officer. Saved plans stay in one browser and are lost if its storage is cleared.
- Voice input uses the browser's speech recognition (Chrome, Edge); NVIDIA's hosted speech models open to our key do not accept Bangla.
- Crop calendars, water needs and pH limits are simplified planning values, still to be checked against BRRI and BARI guides.

## Security and privacy

- There is no authentication. Plots and soil reports are visible to anyone who calls the API, so do not upload personal documents.
- Keys (NVIDIA, LangSmith, database) live only in environment variables, never in the repository or in chat.
- With a key, only the question and the rule engine's tool results go to NVIDIA. Soil and leaf photos are never sent to NVIDIA; leaf photos are read by our own model on the server and not stored.
- The Crop health page's browser calls `api.open-meteo.com` with only the fixed place and the fields it needs; no personal data is sent.
- CORS allows only localhost, `*.vercel.app` and `*.onrender.com` sites.

## AI disclosure

Listed as required by Aethermind 2026 rule 7.2.

- **Claude Code (Anthropic):** wrote most of the frontend and backend code, the pitch deck, the video animation and captions, and the thumbnail, directed by the team.
- **Claude (Anthropic):** used as the AI design tool for the interface: layout, colours, typography, the field scene and the page components. The team reviewed, adjusted and built it into the app.
- **Claude (Anthropic), final day:** code help (the planting calendar and chat fixes), the demo video and the demo documents. The team checked every claim against the live site.
- **ChatGPT (OpenAI):** early project planning. The first sample rotation scores came from this plan and are not field results.
- **Cartesia:** synthetic voice in the pitch video.
- **NVIDIA Nemotron (build.nvidia.com):** writes agent answers from rule engine results, only when the team's key is set. It never sets a score.
- **LangChain, LangGraph, LangSmith:** guide search, the agent graph with verify and retry, and optional tracing.
- **Open-Meteo forecast API:** an outside weather API (not an AI tool), called from the browser for the 5-day forecast.

## Credits

- Weather forecast: [Weather data by Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0), linked on the page under the forecast.
- Climate data: NASA POWER project, <https://power.larc.nasa.gov/>; CHIRPS rainfall (Climate Hazards Center, UC Santa Barbara).
- Yields and prices: Bangladesh Bureau of Statistics yearbooks of agricultural statistics (2012, 2016–2020, 2022 editions) and FEWS NET (BBS values; BBS reuse terms unconfirmed); Islam (2026) Mendeley Data doi:10.17632/h94z4ftts2.1 (CC BY 4.0); bd-boro-data-framework. Full list with licences: [docs/data-sources.md](docs/data-sources.md), [docs/price-data.md](docs/price-data.md).
- Leaf photos: Original Images doi:10.17632/hx6f852hw4.2 and RiceLeafBD doi:10.17632/kx9rx8p2mz.1 (both CC BY 4.0); Caltech-101 (CC BY 4.0) and PlantDoc (CC BY 4.0) for the not-a-rice-leaf check. Photos are not in the repository.
- Open-source packages: React, React Router, Vite, TypeScript, lucide-react, Geist and Noto Sans Bengali fonts (Fontsource); FastAPI, Pydantic, SQLAlchemy, Alembic, psycopg, httpx, LangChain, LangGraph, NumPy, pandas, Pillow, ImageHash, ONNX, ONNX Runtime, Gymnasium, PyTorch, torchvision, Stable-Baselines3, sb3-contrib, scikit-learn, LightGBM, XGBoost, pytest; Node's built-in test runner for frontend tests.
- Visual structure follows the team's earlier MeghBhed prototype.
- Backend design: [docs/backend-design.md](docs/backend-design.md). Backend setup: [backend/README.md](backend/README.md).
- License: [MIT](LICENSE).

## Team

Team: **Last Call**

| Name | Role | GitHub |
|---|---|---|
| Tanmoy Chowdhury Turjo | Team leader | [@Turjo101365](https://github.com/Turjo101365) |
| Prottoy Saha Dip | Team member | [@ProttoyDip](https://github.com/ProttoyDip) |
| S.M. Sao Mio Rashid Sakin | Team member | — |
| Md. Thouhidul Islam | Team member | — |

---

<p align="center"><sub>Part of <a href="https://github.com/Turjo101365">Tanmoy Chowdhury Turjo</a>’s portfolio · <a href="https://turjo-portfolio.onrender.com">turjo-portfolio.onrender.com</a></sub></p>

## Docker

GitHub Actions (`.github/workflows/docker-publish.yml`) builds two images on every push and pushes them to Docker Hub from `main` and from `v*` tags:

| Image | What it runs | Port |
|---|---|---|
| `<dockerhub-user>/agroorbit-web` | the React frontend, served by nginx | 8080 |
| `<dockerhub-user>/agroorbit-api` | the FastAPI backend (Render requirements, no PyTorch) | 8000 |

```bash
docker compose up --build        # both, wired together: http://localhost:8080 and http://localhost:8000/docs
docker run -p 8000:8000 -e NVIDIA_API_KEY=... -v agroorbit-data:/app/var <dockerhub-user>/agroorbit-api
```

The API keeps its SQLite database and uploads in `/app/var`; set `DATABASE_URL` for PostgreSQL. Keys (`NVIDIA_API_KEY`, `LANGSMITH_API_KEY`, `SUPABASE_*`) are passed at run time and never copied into the image. The published web image talks to the Render API unless you build it with `--build-arg VITE_API_URL=...`.
