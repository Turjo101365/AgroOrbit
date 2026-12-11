<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/banner-dark.svg">
  <img alt="AgroOrbit: Test next season before you plant it." src="docs/brand/banner-light.svg" width="100%">
</picture>

<p align="center"><b lang="bn">বোনার আগেই পরের মৌসুম যাচাই করুন</b><br><sub>"Test next season before you plant it."</sub></p>

**A bilingual crop-rotation planner for Bangladeshi farmers, built by Team Last Call for Aethermind 2026 at BRAC University.** A farmer compares rotations for their own field, weights what matters to them, and stress-tests each plan against rainfall drops using 30 years of NASA POWER climate data.

![Aethermind 2026: BRAC University](https://img.shields.io/badge/Aethermind%202026-BRAC%20University-0F766E) ![React: 19](https://img.shields.io/badge/React-19-1F1214?logo=react) ![TypeScript: strict](https://img.shields.io/badge/TypeScript-strict-1F1214?logo=typescript) ![Vite: build](https://img.shields.io/badge/Vite-build-1F1214?logo=vite) ![FastAPI: backend](https://img.shields.io/badge/FastAPI-backend-1F1214?logo=fastapi) ![LangGraph: agent](https://img.shields.io/badge/LangGraph-agent-1F1214?logo=langchain) ![Designed with: Claude](https://img.shields.io/badge/Designed%20with-Claude-1F1214?logo=anthropic&logoColor=D97757) [![licence: MIT](https://img.shields.io/badge/licence-MIT-1F1214)](LICENSE)

|  |  |
| --- | --- |
| **Live app** | <https://agroorbit-prototypelast-call.vercel.app> (English and Bangla; switch at the top right). Also on Render: <https://agroorbit-ljio.onrender.com> |
| **Live API** | <https://agroorbit-api-drgu.onrender.com> · interactive docs at [`/docs`](https://agroorbit-api-drgu.onrender.com/docs) |
| **Event** | Aethermind 2026 · BRAC University |
| **Repository** | https://github.com/Turjo101365/agroorbit |

<p align="center">
  <img src="docs/screens/overview.webp" width="1200" alt="AgroOrbit overview: &quot;Test next season before you plant it&quot; with a before/after field swipe">
</p>

**Contents:** [In 30 seconds](#in-30-seconds) · [How it works](#how-it-works) · [What's inside](#whats-inside) · [Screenshots](#screenshots) · [Tech stack](#tech-stack) · [Design](#design) · [Quick start](#quick-start) · [Backend](#backend) · [Project structure](#project-structure) · [Limitations](#limitations) · [AI tools](#ai-tools-outside-tools-and-data) · [Team](#team)

## In 30 seconds

- **The problem.** Farmers in flood- and drought-prone districts choose next season’s crops by habit, with no simple way to compare rotations or see which plan survives a weaker monsoon.
- **What we built.** An eight-screen planner: field, climate, planner, compare, stress test, crop health and an “Ask AgroOrbit” helper.
- **How it decides.** Rotations are scored on five factors the farmer can re-weight; the stress test shows yield loss under −10 % to −40 % rainfall and an Adaptation Margin.
- **Where it stands.** Frontend and backend are both live and connected. The server rule engine scores rotations and checks each plan against the plot's flood risk, water and soil; a LangGraph agent answers questions with sources and checks every number; soil reports are saved to the database. Rotation scores are still sample values; climate figures are real NASA POWER data for Sunamganj (25.07 N, 91.40 E, 1995–2024).

## How it works

```mermaid
flowchart LR
  A["Your field<br/>soil & water"] --> C["Score rotations<br/>5 weighted factors"]
  B["NASA POWER<br/>30-year climate"] --> C
  C --> D["Season planner<br/>half-month calendar"]
  C --> E["Stress test<br/>−10 % … −40 % rain"]
  E --> F["Adaptation Margin<br/>which plan holds up"]
```

Under the screens, the backend follows two rules: **rules score, AI explains**, and **RL proposes, rules decide**.

```mermaid
flowchart LR
  UI["React site<br/>Vercel"] -->|HTTPS JSON| API["FastAPI<br/>Render"]
  API --> R["Rule engine<br/>score · stress · flood · water · soil"]
  API --> G["LangGraph agent<br/>detect → route → tools → draft → verify → answer"]
  G --> R
  G --> K["LangChain guide search<br/>with sources"]
  API --> P["Next-crop proposals<br/>RL policy or rules, masked by rules"]
  P --> R
  API --> DB[("Database<br/>plots · soil reports · plans · agent runs")]
```

## What's inside

| For | What they get |
| --- | --- |
| Farmers | Compare current vs. alternative rotations, re-weight climate / water / soil / crop fit / income, see the season on a calendar, and get a rule check plus next-crop ideas for their own plot |
| Extension workers | Rainfall stress test with yield loss per plan, NASA POWER climate history and a crop-health photo mock-up |
| Everyone | Illustrated before/after field swipe, “Ask AgroOrbit” answers from the server agent with sources and checks, Bangla ⇄ English and light ⇄ dark |

## Screenshots

Every page, one picture each. Captured from the live site.

<table>
<tr><td width="50%" valign="top"><img src="docs/screens/pages/overview.webp" alt="Overview"><br><sub><b>Overview</b></sub></td><td width="50%" valign="top"><img src="docs/screens/pages/field.webp" alt="Your field"><br><sub><b>Your field</b></sub></td></tr>
<tr><td width="50%" valign="top"><img src="docs/screens/pages/climate.webp" alt="Climate (NASA POWER)"><br><sub><b>Climate (NASA POWER)</b></sub></td><td width="50%" valign="top"><img src="docs/screens/pages/planner.webp" alt="Season planner"><br><sub><b>Season planner</b></sub></td></tr>
<tr><td width="50%" valign="top"><img src="docs/screens/pages/compare.webp" alt="Compare rotations"><br><sub><b>Compare rotations</b></sub></td><td width="50%" valign="top"><img src="docs/screens/pages/stress.webp" alt="Rainfall stress test"><br><sub><b>Rainfall stress test</b></sub></td></tr>
<tr><td width="50%" valign="top"><img src="docs/screens/pages/health.webp" alt="Crop health"><br><sub><b>Crop health</b></sub></td><td width="50%" valign="top"><img src="docs/screens/pages/ask.webp" alt="Ask AgroOrbit"><br><sub><b>Ask AgroOrbit</b></sub></td></tr>
</table>

## Tech stack

| Layer | Technology |
| --- | --- |
| Frontend | React 19, TypeScript, Vite, React Router 7, lucide-react |
| Backend | FastAPI, SQLAlchemy, Alembic, PostgreSQL or SQLite, pytest |
| AI | LangChain, LangGraph, LangSmith (optional), NVIDIA Nemotron (only with the team's key) |
| RL and ML | Gymnasium, PyTorch, Stable-Baselines3, sb3-contrib, LightGBM, XGBoost, scikit-learn (training runs on a laptop) |
| Data | NASA POWER climate (fixed), sample rotation scores |
| Hosting | Frontend on Vercel (also a Render static site via `render.yaml`); API on a Render web service |
| Design | Claude (Anthropic), used as the AI design tool |

## Design

The interface was designed with **[Claude](https://claude.ai)** by Anthropic, used as an AI design tool. Claude produced the visual design: layout, colours, typography, the field scene and the page components. The team then reviewed, adjusted and built it into this app.

## Quick start

```bash
cd frontend
npm ci
npm run dev      # http://localhost:5173
npm run build    # production build in dist/
```

The site talks to the live API by default. To use a backend on your own computer, start it (see [backend/README.md](backend/README.md)) and run the frontend with `VITE_API_URL=http://127.0.0.1:8000`. If the server cannot be reached, the site keeps working from its built-in data and says so in the bar at the top.

## Backend

Started on 11 December 2026, in [`backend/`](backend). FastAPI with SQLAlchemy (SQLite on a laptop, PostgreSQL when deployed), a rule engine ported from `frontend/src/lib.ts`, a LangChain guide search, a LangGraph agent that checks every number against the rule engine before answering, and a two-year farm simulator for RL (DQN, Double DQN, PPO, offline RL) in which the rule engine blocks any crop it refuses. It is deployed on Render and the live site uses it for the Ask page, the stress test, the plot facts, soil reports and the Planner's rule check. Setup, keys and the API list: [backend/README.md](backend/README.md). Design: [docs/backend-design.md](docs/backend-design.md).

Rules that hold everywhere: **rules score, AI explains; RL proposes, rules decide;** every answer shows its source; sample scores and simulated results stay labelled.

## Project structure

```text
frontend/
├── src/data.ts        fixed data: crops, rotations, NASA POWER climate
├── src/lib.ts         scoring, season placement, Adaptation Margin
├── src/state.tsx      language, theme and shared choices
├── src/api.tsx        API client, live/offline status, fallbacks
├── src/pages/         Overview, Tools, Health
└── src/components/    field scene, soil report, swipe, layout
backend/
├── app/rules/         rule engine: placement, score, stress test, land, water, soil checks
├── app/api/           FastAPI routes
├── app/db/            tables and seed data
├── app/agent/         LangChain retriever, LangGraph agent
├── app/rl/            farm simulator and RL trainers
├── app/ml/            LightGBM, XGBoost and logistic regression baselines
└── tests/             pytest
render.yaml            Render static-site blueprint
```

## Limitations

- The API runs on Render's free plan, so it sleeps when idle; the first visit can take up to a minute while it wakes. The site shows this in the bar at the top.
- The deployed API has no trained RL policy yet, so next-crop ideas come from the rule engine alone. Policies are trained on a laptop with `python -m app.rl.train`.
- Without the team's NVIDIA key, agent answers are written by fixed templates from rule engine results.
- Rotation scores, stress drops and plots are illustrative samples; only the climate numbers are real.
- The crop-health screen is a mock-up — photos are not analysed. Soil report photos are stored, but values are typed by the farmer.

## AI tools, outside tools and data

Listed as required by Aethermind 2026 rule 7.2.

- **Claude Code (Anthropic):** wrote most of the frontend and backend code, the pitch deck, the video animation and captions, and the thumbnail, directed by the team.
- **ChatGPT (OpenAI):** early project planning. The first sample rotation scores came from this plan and are not field results.
- **Cartesia:** synthetic voice in the pitch video.
- **NVIDIA Nemotron (build.nvidia.com):** writes agent answers from rule engine results, only when the team's key is set. Never sets a score.
- **LangChain, LangGraph, LangSmith:** guide search, the agent graph with verify and retry, and optional tracing.
- **Open-source packages:** FastAPI, SQLAlchemy, Alembic, Gymnasium, PyTorch, Stable-Baselines3, sb3-contrib, scikit-learn, LightGBM, XGBoost, pytest, plus the frontend packages above.
- **Data:** NASA POWER monthly data, 25.07 N 91.40 E, 1995 to 2024, stored as fixed numbers.

RL and ML results come from a simulator, not from fields.

## Team

| Name | Role | GitHub |
| --- | --- | --- |
| Tanmoy Chowdhury Turjo | Team leader | [@Turjo101365](https://github.com/Turjo101365) |
| Prottoy Saha Dip | Team member | [@ProttoyDip](https://github.com/ProttoyDip) |
| S.M. Sao Mio Rashid Sakin | Team member | — |
| Md. Thouhidul Islam | Team member | — |

## Licence

Released under the [MIT licence](LICENSE).

## Acknowledgements

Climate data: NASA POWER project. UI design: Claude by Anthropic (AI design tool). Visual structure follows the team’s earlier MeghBhed prototype.

---

<p align="center"><sub>Part of <a href="https://github.com/Turjo101365">Tanmoy Chowdhury Turjo</a>’s portfolio · <a href="https://turjo-portfolio.onrender.com">turjo-portfolio.onrender.com</a></sub></p>
