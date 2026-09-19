# Model Card — NeuroCity traffic flow forecaster

---

## Intended use

Short-horizon (1–6 hour) forecasts of aggregate vehicle flow, used as **one
input among several** to a human operator's decision about traffic management.

### Out of scope

- Autonomous control of signals or any physical infrastructure.
- Individual routing advice or anything affecting a specific person.
- Enforcement, penalties, or resource allocation decisions.
- Any claim about a corridor the model was not evaluated on.

The system proposes; a human disposes. Interventions require `planner` rights
and every recommendation carries the assumptions behind it.

---

## Model family

Four candidates are trained and compared, always against naive baselines:

| Model | File |
|---|---|
| Ridge regression | `ml/models/baseline/linear_regression.py` |
| Random Forest | `ml/models/baseline/random_forest.py` |
| XGBoost | `ml/models/baseline/xgboost_model.py` |
| LSTM (2-layer, 24-step) | `ml/models/baseline/lstm_model.py` |

Selection is by test MAE, recorded in
`ml/evaluation/phase3_comparison_report.json`.

---

## ⚠ Read this before quoting a metric

### The previously reported R² = 0.9864 was not a valid result

Two independent reasons:

**1. Target leakage.** `speed` and `occupancy` were synthesised from the
target (`occupancy = flow/8000`, `speed = 120(1 − occupancy)`). Their lagged
forms were therefore the same variable as `flow_lag_1h`, and together carried
**68.7%** of Random Forest feature importance. The model was a persistence
baseline with extra steps. Both columns have been removed from the pipeline.

**2. No baseline was reported.** Hourly urban traffic is strongly
autocorrelated. Repeating the previous hour's value already scores a high R².
Without persistence and seasonal-naive on the same page, 0.9864 conveys no
information.

### What to quote instead

Run `python ml/training/baselines.py` and report the **skill score against
seasonal-naive (168h)**:

```
skill = 1 − (model_MAE / baseline_MAE)
```

- `skill > 0` — the model beats the naive alternative.
- `skill ≈ 0` — the model has learned the calendar and nothing else.
- `skill < 0` — the model is worse than doing nothing.

Seasonal-naive is the primary baseline rather than persistence because the
weekly commute cycle is the genuinely hard thing to beat; persistence flatters
any model at a 1-hour horizon.

---

## Features

After removing the fabricated columns:

| Group | Features |
|---|---|
| Lags | `flow_lag_1h`, `flow_lag_2h`, `flow_lag_24h`, `flow_lag_168h` |
| Cyclical time | `hour_sin/cos`, `dow_sin/cos`, `month_sin/cos` |
| Calendar | `is_weekend`, `is_rush_hour`, `holiday` |
| Weather | `temperature`, `rain_1h`, `snow_1h`, `clouds_all`, `weather_encoded` |

Rolling features use `.shift(1).rolling(n)` so the window never includes the
current row. `data_loader.py` asserts no retained feature correlates > 0.95
with the target and blocks the removed columns by name.

**Feature order is taken from the trained artifact** (`model.feature_columns`),
never from a list copied into the serving code. A stale copy silently permutes
the vector and corrupts every prediction while still returning HTTP 200.

---

## Training data

See [`ml/data/DATA_CARD.md`](data/DATA_CARD.md). Summary:

- UCI #492, Westbound I-94, **Minneapolis**, 2012–2018, 48,204 hourly rows.
- Chronological split 70 / 15 / 15 — never shuffled, which would leak the
  future into training.

---

## ⚠ Domain shift

**The model is trained on a US freeway and served in Bengaluru.**

Different road type, vehicle mix, lane discipline and weather regime. The
corpus is used as a transferable *time-of-day and weather prior*, not as a
model of Bengaluru traffic.

Offline metrics therefore describe Minneapolis 2012–2018. They are reported by
`GET /api/v1/predictions/model-info` under `training_corpus`, with
`is_local_to_serving_city: false`.

**Live accuracy is measured separately** by the prediction ledger
(`GET /api/v1/ledger/live-accuracy`), which scores each forecast against what
subsequently happened in Bengaluru. Expect it to be substantially worse than
the offline figure. That gap is the honest measurement of domain shift.

---

## Behaviour when no model is present

Model artifacts are gitignored and DVC has no remote, so a fresh clone has no
`.pkl` files. In that state:

- `model-info` returns `using_ml_model: false`, `is_ready: false`, and **all
  metrics null**.
- Predictions come from an explicitly labelled rule-based heuristic.
- Every response says which engine produced it.

A previous revision hardcoded `test_r2: 0.9864` and `is_ready: true`
regardless, so a heuristic was presented to operators as a 98.64%-accurate ML
model. That is the single most important regression this card exists to
prevent.

---

## Uncertainty

The `confidence` field is a **coverage heuristic** (what fraction of expected
features were supplied), not a calibrated probability. It is returned with
`confidence_basis` stating exactly that.

Genuine prediction intervals are not implemented. Split-conformal prediction
would provide distribution-free, finite-sample-valid intervals whose coverage
could then be verified on the live ledger. This is the most valuable next step
for the ML layer.

---

## Known limitations

1. Single station, single target, single horizon — no spatial model, despite
   METR-LA/PEMS-BAY adjacency data being downloaded and a corridor adjacency
   graph existing in the brain engine.
2. No calibrated uncertainty.
3. No drift detection or automated retraining trigger; the ledger provides the
   signal but nothing acts on it yet.
4. MAPE is reported but unreliable — the target reaches zero at night, so the
   denominator explodes. Use MAE, RMSE or sMAPE.
5. The LSTM validation loss oscillated and was not clearly converged.
6. No fairness analysis. Traffic forecasts affect neighbourhoods unevenly;
   systematically larger errors on particular corridors would mean unequal
   service quality. This has not been measured.

---

## Maintenance

| Question | Answer |
|---|---|
| Retraining trigger | Manual. Ledger MAE trend is the intended signal. |
| Monitoring | `/api/v1/ledger/live-accuracy`, `/api/v1/ledger/timeline` |
| Rollback | Replace the `.pkl`; the service falls back to the heuristic if loading fails |
| Versioning | Not implemented — no model registry |
