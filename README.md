# AgriPlan AI — Intelligent Crop Planning and Profit Prediction System

AgriPlan AI is a Telangana-focused decision-support application for small and medium farmers. It combines harvest-price forecasts, agronomic screening, regional yield estimates, editable cultivation expenses and a risk-aware crop ranking. All five initial crops and English/Telugu navigation are supported. The recommended plan can be examined, stress-tested, diversified and saved locally.

**Data status:** the active market observations are official historical AGMARKNET records. The active price model was trained on observed prices. Two state-level annual yield figures are transcribed from the Telangana Socio Economic Outlook 2026. Genuine historical weather was downloaded from Open-Meteo for five district centres (9,130 daily records, 2021–2025) and summarized for agronomic context. The configured API key has been verified against the historical and current-day OGD feeds. The active price archive contains 422,733 accepted observations across five district areas and 102 market names; forecasts use Random Forest with clearly marked historical seasonal estimates for sparse markets. Published crop-credit norms are editable expense proxies. See [DATA_SOURCES.md](DATA_SOURCES.md) and [MODEL_CARD.md](MODEL_CARD.md).

## Quick start (Windows)

Install Python 3.12/3.13 and Node.js 20+. From the project directory run:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/start.ps1
```

Open [AgriPlan AI](http://127.0.0.1:8000) and [Swagger API docs](http://127.0.0.1:8000/docs). The script installs dependencies when needed, prepares the historical archive and trains the observed model if absent, builds the frontend and starts the backend. Stop with Ctrl+C. Existing historical planning works offline. Live mandi data and Gemini chat use the API keys configured in `.env`.

For subsequent launches using an already verified frontend build, append `-SkipBuild` to the startup command.

## Manual development setup

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m ml.train --observed
.\.venv\Scripts\python -m backend.db
.\.venv\Scripts\python -m uvicorn backend.main:app --reload --port 8000
```

In a second terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Open [Vite dev server](http://127.0.0.1:5173). To run a single production server, run `npm run build` inside `frontend`, then restart Uvicorn from the root.

Linux/macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m ml.train --observed
python -m backend.db
cd frontend && npm ci && npm run build && cd ..
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Docker: `docker compose up --build` starts one service with a persistent SQLite volume. Docker is optional. Container build has not been verified locally. The supplied processed observed market CSV is required; district yield model may fall back to sourced state-level yields in the container. Copy `.env.example` to `.env` for custom environment values. The app accepts `GEMINI_API_KEY` for contextual agricultural chat and `AGMARKNET_API_KEY` for OGD downloads. Keys are kept on the backend. There is no registration. Deployment on a public server requires authentication, rate limiting and appropriate CORS configuration for shared plans.

## Workflow

1. Choose a farmer sample or enter district, market, acreage, sowing date, irrigation, soil, water, budget, risk preference and optional crops.
2. Analyze and review up to three suitable affordable crops. Comparison includes excluded crops and reasons.
3. Inspect crop price history, harvest estimate, expenses, expected and downside profit, and risk factors.
4. Change total cost per acre and yield estimate, test 20% lower prices, 15% higher costs or 25% lower yields. Customize acreage and check allocation constraints.
5. Ask a grounded English/Telugu question and save the plan. Data & methods exposes actual evaluation and source information.

## Architecture

```mermaid
flowchart LR
  F[Farmer / mobile browser] --> UI[React + Vite + Recharts]
  UI --> API[FastAPI REST + Pydantic]
  API --> DB[(SQLite / SQLAlchemy)]
  API --> E[Planning engine]
  E --> M[Trained price forecast]
  E --> S[Agronomic rules + yield estimates]
  E --> P[Profit + heuristic risk + allocation]
  API --> W[Open-Meteo weather]
  API --> A[Grounded templates / optional Gemini chat]
  CSV[Imported or synthetic price CSV] --> T[Chronological ML training]
  T --> M
  CSV --> DB
```

```mermaid
flowchart TD
  R[AGMARKNET/OGD CSV or separate synthetic generator] --> C[Validate units, rows and duplicates]
  C --> Q[Monthly market/crop medians]
  Q --> X[Origin-only lags, volatility, rolling means, target month and horizon]
  X --> TR[Chronological training]
  TR --> V[Validation selects model and empirical band]
  V --> T[Test metrics and coverage]
  T --> B[Saved model and metadata]
  B --> H[Harvest-price estimate or unavailable state]
  F[Farmer profile] --> H
  H --> P[Suitability, yields, costs, ROI and loss scenarios]
  P --> K[Risk-adjusted rank and constrained allocation]
  K --> UI[Dashboard, charts, saved plans]
```

## API

Swagger is generated from Pydantic schemas. Refer to [API_REFERENCE.md](docs/API_REFERENCE.md) for endpoint definitions. SQLite reference tables include crops, markets, requirements, expenses, yields, prices, model/source metadata and saved plan snapshots. Imported and synthetic prices have distinct provenance.

## Tests

From the root with the virtual environment active:

```bash
python -m pytest -q
python -m ruff check backend ml scripts tests
python -m compileall backend ml scripts
cd frontend
npm test
npm run lint
npm run typecheck
npm run build
```

With production Uvicorn already running on port 8000 and Chrome installed:

```bash
npx playwright test
```

For current executed results and incomplete checks, see [PROJECT_STATUS.md](PROJECT_STATUS.md).

## Modules

- `ml/data.py`, `ml/train.py` — labeled data generation, CSV normalization, chronological evaluation.
- `backend/forecast.py`, `backend/planning.py` — forecasts, feasibility, yield, finance, risk, ranking and allocation.
- `backend/main.py`, `schemas.py`, `db.py`, `external.py` — REST, validation, storage and external services.
- `frontend/src/` — dashboard, charts, forms, translations and API client.
- `data/` — source registry, crop requirements, separate synthetic/observed files; `models/` — artifacts and evaluation.
- `docs/` — API and methodology; `scripts/` — import/startup; `tests/` — backend tests.

## Demonstration documents

- [HACKATHON_PITCH.md](HACKATHON_PITCH.md)
- [DEMO_SCRIPT.md](DEMO_SCRIPT.md)
- [JUDGES_QA.md](JUDGES_QA.md)
- [MODEL_CARD.md](MODEL_CARD.md)
- [DATA_SOURCES.md](DATA_SOURCES.md)
- [Technical methodology](docs/METHODOLOGY.md)

## Limitations and next steps

Refresh and expand the verified AGMARKNET archive by commodity/market/grade and newer district yield and actual expense surveys; retrain and validate on independent periods. Validate screening rules with a local agronomist and measure actual water availability rather than ordinal categories. Expand Telugu coverage and conduct offline/local-language usability testing. Legacy synthetic fixtures are isolated from the observed planner. Weather, yield, prices and profit carry uncertainty.

## Active market data and live services

The normal planner uses the observed-data artifact, with 422,733 historical market observations spanning 2001-12-20 to 2026-12-18. `models/observed.json` records the actual chronological evaluation (Random Forest, 12.45% held-out WAPE). No synthetic prices are substituted when historical coverage is sparse. The live mandi feed and weather have independent refresh controls and timestamped fallback notices. Gemini can be used with a farm plan or for general farming questions. API keys remain server-side. Default costs use published Telangana SLTC 2025–26 crop-credit norms as editable investment proxies, not actual farm receipts.
