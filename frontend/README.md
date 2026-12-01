# AgroOrbit frontend

React + TypeScript (Vite). Frontend only: no server, database, API calls or AI model.

    npm install
    npm run dev
    npm run build

- `src/data.ts`: all fixed data. Rotation scores, stress drops, plots and soil values are samples; climate numbers are NASA POWER, 25.07 N 91.40 E, 1995-2024.
- `src/lib.ts`: scoring, season placement, Adaptation Margin and scripted answers.
- `src/state.tsx`: language, theme and shared choices.
- `src/pages`, `src/components`: screens and parts.

Visual structure follows the team's MeghBhed prototype. `vercel.json` sends every route to the app.
