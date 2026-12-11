# AgroOrbit backend design

Written on 11 December 2026, before 12:00, as a plan. Code started after 12:00 the same day and now lives in `backend/`. Where the code differs from the first plan, this document has been updated.

## Goals for the ten build days

| Days | Deliver |
|---|---|
| 1-2 | Database, seed data, core API (crops, climate, rotations, plots, soil reports) |
| 3-4 | Rule engine: season fit, water and soil checks, scoring, rain stress test |
| 5-6 | Guide search with LangChain, with a source on every result |
| 7-8 | LangGraph agent with verify and retry, Bangla and English answers |
| 9 | LightGBM and XGBoost baselines, LangSmith traces, RL simulator with DQN, Double DQN, PPO and Offline RL |
| 10 | Tests, connect the frontend, deploy |

Rules that hold throughout:

1. **Rules score. AI explains.** No language model sets or changes a score.
2. **RL proposes, rules decide.** The rule engine refuses any crop that cannot grow in that season or on that land.
3. **Every answer shows its source.** If no source is found, the answer says so.
4. **Samples stay labelled.** Sample scores and simulated RL results are marked as such in every response.

## Stack

| Part | Choice | Why |
|---|---|---|
| Language | Python 3.13 | Same language for API, ML and RL |
| API | FastAPI | Typed requests, automatic docs page at /docs |
| Database | PostgreSQL when deployed, SQLite on a laptop | Same models work on both through SQLAlchemy |
| Migrations | Alembic | Schema changes are tracked in Git |
| Agent | LangChain and LangGraph | Retrieval, tools, and a graph with a retry loop |
| Tracing | LangSmith | Optional, turned on only when its key is set |
| LLM | NVIDIA Nemotron through build.nvidia.com | Matches the deck. Without a key, answers use fixed templates |
| ML | LightGBM, XGBoost, scikit-learn | Baselines only, trained on simulated and NASA data |
| RL | Gymnasium environment; DQN, Double DQN and Offline RL (conservative Q-learning) in our own PyTorch trainer; PPO from sb3-contrib (MaskablePPO) | Every agent must respect the rule mask, which plain Stable-Baselines3 DQN does not support |
| Tests | pytest | Every endpoint and every rule has a test |

Keys (NVIDIA, LangSmith, database URL) live only in a local `.env` file that Git ignores. The repository holds `.env.example` with empty values.

## Folder layout

| Path | Holds |
|---|---|
| backend/app/main | App start, routes registered |
| backend/app/db | Connection, tables, seed data |
| backend/app/api | One file per resource: crops, climate, rotations, plots, soil, agent, rl |
| backend/app/rules | Season placement, checks, scoring, stress test |
| backend/app/agent | LangChain retriever, LangGraph graph, prompt text |
| backend/app/rl | Simulator, trainers, saved policies |
| backend/app/ml | Feature building, LightGBM and XGBoost training |
| backend/data | NASA POWER numbers, crop calendar, guide text with source links |
| backend/tests | pytest tests |

## Database tables

### crops

| Column | Type | Notes |
|---|---|---|
| id | text, key | aman, boro, aus, mustard, mung, wheat |
| name_en, name_bn | text | Shown in each language |
| early_slot, late_slot | number | Earliest and latest start, in half-months from 1 July (same as the frontend) |
| length_slots | number | Half-months in the field |
| water_need | text | low, medium or high |
| flood_tolerant | yes/no | For deep haor land |
| source | text | Guide the values came from |

### climate_years and climate_months

| Table | Columns |
|---|---|
| climate_years | location, year, rain_mm, source |
| climate_months | location, month 1-12, rain_mm, soil_wetness, source |

Seeded from the NASA POWER numbers already on the Climate page (25.07 N, 91.40 E, 1995 to 2024).

### rotations

| Column | Type | Notes |
|---|---|---|
| id | text, key | now, a, b, c, or a new id |
| name_en, name_bn | text | |
| crops | list of crop ids | In planting order |
| is_sample | yes/no | True for the four samples from the frontend |

### rotation_scores

One row per rotation and factor: rotation_id, factor (climate, water, soil, fit, income), value 0-100, method (sample or rule), updated_at.

### rotation_losses

One row per rotation and rain drop: rotation_id, drop (0, 10, 20, 30, 40), points lost, method (sample or rule).

### plots

| Column | Type | Notes |
|---|---|---|
| id | number, key | |
| name_en, name_bn | text | |
| area_ha | decimal | |
| land_type | text | high, medium-high, medium-low, low |
| outline | list of points | Same as the frontend map |
| created_at | time | |

### soil_reports

| Column | Type | Notes |
|---|---|---|
| id | number, key | |
| plot_id | link to plots | |
| photo_path | text | Stored file, not in the database |
| ph | decimal | Checked: 3.5 to 9.5 |
| organic_carbon | decimal | Checked: 0 to 10 % |
| texture | text | sand, loam, clay, and so on |
| read_by | text | farmer, ocr, or agronomist |
| confirmed | yes/no | Farmer confirms before it is used |
| created_at | time | |

### plans

plot_id, rotation crops, weights (five numbers), created_at. Saves what the farmer built on the Planner page.

### guide_chunks

source_name, source_url, language, text, embedding. Used by the LangChain retriever.

### agent_runs

question, language, route taken, tools called, checks passed or failed, answer, sources, created_at. Lets us show each step even without LangSmith.

### rl_policies

name (dqn, double_dqn, ppo, offline), trained_at, episodes, mean reward, file path, note that results are simulated.

## API

All responses are JSON. Every score response carries `method` (sample or rule) and every agent answer carries `sources`.

| Method and path | Does |
|---|---|
| GET /health | Up check, database check |
| GET /crops | All crops with calendar |
| GET /climate | Yearly and monthly NASA POWER numbers |
| GET /rotations | Rotations with factor scores and losses |
| POST /rotations/score | Body: weights, rain drop, optional plot. Returns ranked rotations with score after the drop |
| POST /rotations/place | Body: crop list. Returns season slots over two years, or which crop does not fit |
| POST /rotations/margin | Body: rotation, weights, safe line. Returns largest rain drop it survives |
| POST /rotations/check | Body: crop list, optional plot. Rule scores and checks for any rotation |
| GET /plots, POST /plots, GET /plots/{id} | Plots |
| POST /plots/{id}/soil | Photo and values. Saves a report waiting for confirmation |
| PATCH /soil/{id} | Farmer confirms or corrects values |
| POST /plans, GET /plans/{id} | Save and load a planner layout |
| POST /agent/ask | Body: question, language, weights, plot. Returns answer, sources, steps |
| GET /agent/runs/{id} | Steps of one answer |
| POST /rl/propose | Body: plot, history. Returns proposed next crops, each with rule check result |
| GET /rl/policies | Trained policies and their simulated results |
| GET /ml/baselines | Leave-one-year-out results of the ML baselines |

## Rule engine

Ported first from the frontend, so the backend and the live site agree:

1. **Placement:** each crop takes its next open season over two years. If one does not fit, say which.
2. **Score:** weighted average of the five factors with the farmer's weights.
3. **Stress test:** score after a rain drop of 0, 10, 20, 30 or 40 %.
4. **Margin:** largest tested drop that stays above the safe line (default 70).

Then added on days 3-4:

5. **Water check:** a crop's water need against the month's rain and the irrigation the farmer has.
6. **Land check:** deep low land floods in the monsoon, so non-tolerant crops are refused there.
7. **Soil check:** pH and texture limits per crop, only from a confirmed soil report.

Each check returns pass or fail with a reason in both languages.

## LangChain

1. **Load** guide text from `backend/data/guides`, each file with its source name and link.
2. **Split** into short chunks, keeping the source on each.
3. **Embed** with Nemotron Embed when a key is set, otherwise a simple word-match search, so it still works offline.
4. **Retrieve** the top chunks for a question and pass them, with their sources, to the agent.

Only guides we have the right to use go in. BRRI and BARI terms are still to be confirmed, so the first guides are our own short notes with links.

## LangGraph agent

State carried between steps: question, language, weights, plot, route, tool results, sources, draft answer, check results, retry count.

| Node | Does | Next |
|---|---|---|
| detect | Language from the script used (Bangla or English) | route |
| route | Picks one: ranking, rain test, water, soil, crop guide, data source, or unknown | tools |
| tools | Calls the rule engine, database or retriever. Never invents numbers | draft |
| draft | Writes the answer from tool results only. Template if no LLM key | verify |
| verify | Checks every number in the answer appears in the tool results, a source is present, and the language matches | answer, or back to tools |
| answer | Returns answer, sources and steps; saves an agent_runs row | end |

Retry limit: 2. After that, the agent says it could not check the answer and shows the tool results instead.

LangSmith: when its key is set, each node is traced. Without it, the same steps are in agent_runs.

## Reinforcement learning

### Simulator

| Part | Definition |
|---|---|
| Episode | Six seasons (two years), on one plot |
| State | Season index, land type, soil pH and texture group, last two crops, rain drop this year, water available |
| Action | Next crop, or leave fallow (7 choices) |
| Rule mask | Actions the rule engine refuses are blocked before the agent picks |
| Reward | Rule score of the season after the rain drop, minus a penalty for repeating the same crop |
| Weather | Rain drop drawn from the NASA POWER yearly record, so dry years appear as often as they did |

### Agents

| Agent | Plan |
|---|---|
| DQN | Own PyTorch trainer, refused actions masked when acting and in the target |
| Double DQN | Same network, target uses the online network to pick the action |
| PPO | sb3-contrib MaskablePPO |
| Offline RL | Trained only on logged seasons (first simulated, later real ones), with a conservative value update so it does not trust actions it has not seen |

Each policy is compared with two rules-only baselines over the same 300 simulated two-year runs: the best sample rotation played as a fixed plan, and a greedy policy that takes the best-scoring allowed crop each time. Results are shown as simulated, never as field results.

## ML baselines (day 9)

- Features: rainfall anomaly, dry spells, heat days, soil wetness, crop, land type.
- Target: whether a season's score stays above the safe line.
- Models: LightGBM and XGBoost, with logistic regression as the floor to beat.
- Validation: leave one year out, so the model is never tested on a year it saw.
- These do not set scores. They flag risky seasons for the rule engine to explain.

## Tests

- Every endpoint: one good request and one bad one.
- Rule engine: the four sample rotations give the same scores and losses as the live frontend.
- Agent: numbers in answers match tool results; a failed check loops back; Bangla in, Bangla out.
- RL: masked actions are never chosen; one short training run finishes.

## Before coding starts

- [x] After 12:00 on 11 December only
- [x] README lists AI tools used (Claude Code for code, NVIDIA Nemotron for answers, and others), as rule 7.2 requires
- [ ] `.env` with keys made by the team, never sent in chat
- [ ] Each team member commits their own work from their own account
