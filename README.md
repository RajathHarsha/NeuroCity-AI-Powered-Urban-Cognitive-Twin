# NeuroCity — Urban Cognitive Twin

A real-time decision-support console for city traffic operations, built around
one principle: **an operator must always be able to tell what the system
measured from what it guessed.**

NeuroCity fuses live traffic-incident and weather feeds with a rule-based
corridor model of Bengaluru, forecasts where congestion is forming, estimates
the economic cost of that congestion, and — the part that makes it unusual —
**keeps score of its own predictions and simulates the city it would have been
had you not intervened.**

---

## Table of contents

- [What is real and what is simulated](#what-is-real-and-what-is-simulated)
- [The two distinguishing features](#the-two-distinguishing-features)
- [Architecture](#architecture)
- [Quick start](#quick-start)
- [Configuration](#configuration)
- [Machine learning](#machine-learning)
- [Testing](#testing)
- [API overview](#api-overview)
- [Known limitations](#known-limitations)

---

## What is real and what is simulated

This section is first because it is the most important thing to understand
about the project.

| Layer | Status | Source |
|---|---|---|
| Traffic incidents | **Measured** | TomTom Traffic Incident Details v5 (needs `TOMTOM_API_KEY`) |
| Weather | **Measured** | OpenWeather Current Weather (needs `OPENWEATHER_API_KEY`) |
| Air quality (PM2.5) | **Measured** | OpenWeather Air Pollution / WAQI |
| Corridor congestion | *Simulated* | Rule-based model of 8 Bengaluru corridors |
| Bus (BMTC) delays | *Simulated* | Derived from corridor congestion |
| Crowd density | *Simulated* | Time-and-event-driven rules |
| Signal timings | *Simulated* | Rule-based retiming proposals |
| "BTP" social posts | *Simulated* | Generated to correlate with real incidents |
| WhatsApp advisories | *Simulated* | Delivery funnel is modelled, nothing is sent |
| CCTV imagery | *Simulated* | Procedurally drawn on `<canvas>`; junction names and coordinates are real |
| Economic loss (₹/hr) | *Simulated* | Derived from simulated congestion and stated constants |

Without API keys the system still runs, and the measured layers report
themselves as unavailable rather than quietly degrading into simulation.

Every API response carries a `provenance` block, and the UI badges values as
**Measured / Inferred / Simulated / Stale**. See
[`frontend/src/lib/provenance.ts`](frontend/src/lib/provenance.ts) and
[`backend/app/brain/engine.py`](backend/app/brain/engine.py).

> An earlier revision of the engine stated its goal as *"Frontend can't tell
> real from simulated because everything exits through the same CityState."*
> That property has been deliberately reversed. This tool proposes dispatching
> advisories to tens of thousands of people; erasing the distinction between an
> observation and a guess is a safety problem, not a presentation choice.

---

## The two distinguishing features

### 1. The Prediction Ledger — live, observed accuracy

Most projects report a frozen test-set score. NeuroCity writes down every
forecast with the time it should come true, then scores it against what
actually happened.

```
GET /api/v1/ledger/live-accuracy?hours=24
GET /api/v1/ledger/timeline?buckets=24
GET /api/v1/ledger/recent?limit=50
```

The response deliberately shows the live figure **next to** the offline one,
with an explanation of why they differ. Live accuracy will be worse. That gap
is the honest measure of domain shift.

When nothing has matured yet the ledger returns `null`, never `0` — "no data"
and "perfect accuracy" must not look the same.

Implementation: [`backend/app/services/ledger_service.py`](backend/app/services/ledger_service.py)

### 2. The Counterfactual Twin ("Ghost City")

When you deploy an intervention on a corridor, the system forks the city. The
real branch continues with the intervention applied; a **ghost branch** keeps
simulating the same corridor as though you had done nothing.

```
POST /api/v1/brain/intervene/{corridor_id}     # planner+
GET  /api/v1/brain/counterfactual
GET  /api/v1/brain/counterfactual/{corridor_id}
GET  /api/v1/brain/intervention-effect
```

The divergence between the branches, integrated over the intervention's life,
is the estimated impact in congestion points, vehicle-hours and rupees — always
returned with the assumptions that produced it.

With staggered rollout enabled, qualifying corridors are assigned to treatment
or control by a deterministic hash, which yields genuine controls and makes
`/intervention-effect` a **difference-in-differences causal estimate** with a
95% confidence interval. This is the mechanism by which the hardcoded
`INTERVENTION_RELIEF = 0.12` constant gets replaced by a measured value.

Randomisation is **off by default**: withholding a beneficial intervention from
a real corridor is a decision a human must opt into.

Implementation: [`backend/app/brain/counterfactual.py`](backend/app/brain/counterfactual.py)

---

## Architecture

```
Next.js 14 (App Router, TypeScript, Tailwind)
   │  React Query · Zustand · Leaflet/deck.gl · Recharts
   ├── HTTP  ──►  FastAPI  /api/v1/*
   └── WS    ──►  FastAPI  /ws?token=…        (authenticated)
                      │
        ┌─────────────┼─────────────────────────────┐
   City Brain    Prediction Ledger        Counterfactual Twin
   (60s tick)    (records + scores)       (ghost timelines)
        │
   ┌────┴────────────────────────┐
   TomTom      OpenWeather        (measured inputs)
        │
   PostgreSQL + PostGIS   users, zones, sensors, incidents, simulations
   MongoDB                predictions ledger, alerts, sensor readings
   Redis                  cache, pub/sub
```

**Known scaling constraint:** the City Brain engine loop, the WebSocket
registry and the in-memory ledger fallback are all per-process. Running more
than one worker gives each worker its own city and multiplies upstream API
calls. Moving that state into Redis is the prerequisite for horizontal
scaling; see [Known limitations](#known-limitations).

---

## Quick start

### Prerequisites

- Docker and Docker Compose
- Python 3.11 and Node 20, if running outside containers

### 1. Configure

```bash
cp .env.example .env
```

Then generate real secrets:

```bash
python -c "import secrets; print('SECRET_KEY=' + secrets.token_urlsafe(48))"
python -c "import secrets; print('JWT_SECRET_KEY=' + secrets.token_urlsafe(48))"
```

The application refuses to start in production with placeholder or short
secrets. In development it generates random ones per process, so sessions do
not survive a restart until you set them.

### 2. Start the datastores

```bash
docker compose -f docker-compose.dev.yml up -d
```

### 3. Backend

```bash
cd backend
python -m venv .venv && . .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
alembic upgrade head
python ../scripts/seed_db.py
uvicorn app.main:app --reload
```

### 4. Frontend

```bash
cd frontend
npm ci
npm run dev
```

Open <http://localhost:3000>. API docs at <http://localhost:8000/docs>
(non-production only).

---

## Configuration

All settings load from `.env` at the repository root via Pydantic Settings.
See [`backend/app/core/config.py`](backend/app/core/config.py).

| Variable | Required | Notes |
|---|---|---|
| `SECRET_KEY`, `JWT_SECRET_KEY` | **Yes in production** | ≥32 chars; startup fails on placeholders |
| `POSTGRES_*` | Yes | Primary datastore |
| `MONGO_*`, `REDIS_*` | No | Features degrade gracefully |
| `TOMTOM_API_KEY` | No | Without it, the incident layer reports unavailable |
| `OPENWEATHER_API_KEY` | No | Without it, weather is simulated and says so |
| `APP_ENV` | No | `production` enables strict checks and hides `/docs` |
| `ENABLE_DOCS` | No | Overrides the `/docs` default |
| `BACKEND_CORS_ORIGINS` | No | Must not be `*` with credentials |

Frontend variables (`NEXT_PUBLIC_*`) are compiled into the browser bundle.
**Never put a secret in one.** `NEXT_PUBLIC_DEMO_EMAIL` / `NEXT_PUBLIC_DEMO_PASSWORD`
enable the login autofill helper and should only ever reference a throwaway
account.

---

## Machine learning

See [`ml/MODEL_CARD.md`](ml/MODEL_CARD.md) and
[`ml/data/DATA_CARD.md`](ml/data/DATA_CARD.md) before quoting any metric.

```bash
python scripts/download_data.py          # fetch UCI #492
python ml/pipeline_phase1.py             # ingest → clean → features
python ml/training/baselines.py          # persistence, seasonal-naive, climatology
python ml/training/train_xgboost.py      # or train_random_forest.py
python ml/evaluation/evaluate_all_models.py
```

**Always run `baselines.py` and quote the skill score.** An R² on hourly
traffic data is close to meaningless on its own: the series is so
autocorrelated that simply repeating the previous hour scores highly. The
number that carries information is how much a model beats seasonal-naive.

Until a model is trained, `GET /api/v1/predictions/model-info` reports
`using_ml_model: false`, `test_r2: null`, and the API serves a clearly
labelled rule-based heuristic.

---

## Testing

```bash
cd backend && pytest                 # unit tests, no database required
cd frontend && npx tsc --noEmit && npm run lint && npm run build
```

Tests that need a live database are marked `@pytest.mark.integration` and skip
unless `NEUROCITY_TEST_DB` is set.

---

## API overview

| Group | Prefix | Auth |
|---|---|---|
| Auth | `/api/v1/auth` | public register/login; rest bearer |
| Zones, sensors, incidents, alerts | `/api/v1/*` | reads public, writes planner+ |
| Simulations | `/api/v1/simulations` | reads public, create planner+ |
| Predictions | `/api/v1/predictions` | public |
| City Brain | `/api/v1/brain` | reads public; `intervene`/`refresh` planner+ |
| Prediction ledger | `/api/v1/ledger` | public |
| WebSocket | `/ws`, `/ws/alerts` | **token required** |

Self-service registration always creates a `viewer`. Role elevation is an
administrative action.

---

## Known limitations

Stated plainly, because a tool that overstates itself is worse than one that
does less.

1. **The corridor model is not learned.** Congestion, BMTC delay, crowd
   density and the economic constants are hand-tuned rules, not fitted to
   data. They are labelled `simulated` everywhere.
2. **The trained model's corpus is not this city.** UCI #492 is Westbound I-94
   in Minneapolis, 2012–2018. It is used as a transferable time-of-day and
   weather prior. Offline metrics do not describe Bengaluru accuracy — the
   prediction ledger does.
3. **`INTERVENTION_RELIEF = 0.12` is an assumption, not a measurement.** The
   counterfactual engine exists to replace it with a measured estimate; until
   enough trials complete, `/brain/intervention-effect` reports
   `insufficient_history` rather than a placeholder.
4. **Single-process only.** Engine loop, WebSocket registry and the in-memory
   ledger fallback are per-process. Multi-worker deployment requires moving
   this state to Redis.
5. **No CCTV feed exists.** The camera view is a procedural drawing.
6. **Accessibility is incomplete.** Landmarks and labels have been added, but
   the dark-only theme has not been contrast-audited to WCAG 2.1 AA, which a
   public-sector deployment would require.
7. **`next@14.2.3` carries a published security advisory.** Upgrading is
   pending and tracked; CI reports it without gating.

---

## License

No license file is present. Until one is added, default copyright applies and
the code is not licensed for reuse.
