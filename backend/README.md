# AgroOrbit backend

FastAPI service for AgroOrbit. Design: [docs/backend-design.md](../docs/backend-design.md).

Rules that hold everywhere:

1. **Rules score. AI explains.** Only `app/rules/engine.py` makes scores.
2. **RL proposes, rules decide.** The simulator masks every crop the rule engine refuses.
3. **Every answer shows its source.** The agent's verify step rejects numbers that are not in tool results.
4. **Samples stay labelled.** Rotation scores and plots are sample values; RL and ML results are simulated.

## Run it

```powershell
cd backend
python -m venv .venv
.venv\Scripts\pip install torch --index-url https://download.pytorch.org/whl/cpu
.venv\Scripts\pip install -r requirements.txt
copy .env.example .env
.venv\Scripts\uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs. The database (SQLite by default) is created and filled on first start.

Optional training, a few minutes on a laptop CPU:

```powershell
.venv\Scripts\python -m app.rl.train
.venv\Scripts\python -m app.ml.baselines
```

Tests: `.venv\Scripts\python -m pytest -q`

## Keys

Put keys only in `backend/.env`, which Git ignores. Without them everything still runs:

| Key | With it | Without it |
|---|---|---|
| `NVIDIA_API_KEY` | Nemotron writes answers; NVIDIA embeddings search the guides | Fixed templates write answers; word-match search |
| `LANGSMITH_API_KEY` | Every LangGraph node is traced in LangSmith | Steps are still saved in the `agent_runs` table |
| `DATABASE_URL` | PostgreSQL (`postgres://` URLs work) | Local SQLite file |

## Layout

| Path | Holds |
|---|---|
| `app/main.py` | App start, CORS, routes |
| `app/db` | Tables, connection, seed data |
| `app/api/core.py` | Health, crops, climate, rotations, plots, soil reports, plans |
| `app/api/ai.py` | Agent, RL and ML endpoints |
| `app/rules/engine.py` | Placement, score, rain stress test, margin, land, water and soil checks |
| `app/agent/retriever.py` | LangChain loader, splitter, NVIDIA or word-match retriever |
| `app/agent/graph.py` | LangGraph: detect, route, tools, draft, verify (2 retries), answer |
| `app/rl/env.py` | Gymnasium farm simulator with the rule mask |
| `app/rl/agents.py` | DQN, Double DQN, offline conservative Q-learning, MaskablePPO |
| `app/rl/train.py` | Trains all four and compares with rules-only baselines |
| `app/ml/baselines.py` | Logistic regression, LightGBM, XGBoost, leave one year out |
| `data/guides` | Guide notes with source links, used by the retriever |
| `migrations` | Alembic migrations |
| `tests` | pytest |

## API

| Method and path | Does |
|---|---|
| GET /health | Up check, database check, whether a model key is set |
| GET /crops, GET /climate | Crop calendar; NASA POWER yearly and monthly rain |
| GET /rotations | Rotations with factor scores and losses |
| POST /rotations/score | Ranked rotations after a rain drop; with `plot_id`, rule checks for that plot |
| POST /rotations/place | Season slots over two years, or which crop does not fit |
| POST /rotations/margin | Largest rain drop a rotation survives above the safe line |
| POST /rotations/check | Rule scores and checks for any crop list |
| GET/POST /plots, GET /plots/{id} | Plots |
| POST /plots/{id}/soil | Soil photo and values, waiting for the farmer to confirm |
| PATCH /soil/{id} | Farmer confirms or corrects values |
| POST /plans, GET /plans/{id} | Save and load a planner layout |
| POST /agent/ask, GET /agent/runs/{id} | Agent answer with sources, checks and steps |
| POST /rl/propose, GET /rl/policies | Next-crop proposals with rule checks; trained policies vs baselines |
| GET /ml/baselines | Leave-one-year-out results |

## Deployed

Live at <https://agroorbit-api-drgu.onrender.com> (docs at `/docs`), a Render web service in Singapore that redeploys on every push to `main`.

| Setting | Value |
|---|---|
| Build | `cd backend && pip install -r requirements-render.txt` |
| Start | `cd backend && uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
| Env | `PYTHON_VERSION=3.13.7`; add `DATABASE_URL`, `NVIDIA_API_KEY`, `LANGSMITH_API_KEY` in the Render dashboard |

`requirements-render.txt` leaves out PyTorch and the ML libraries to fit the free plan; `/rl/propose` then ranks next crops with the rule engine. CORS allows `localhost:5173` and any `*.vercel.app` or `*.onrender.com` site.
