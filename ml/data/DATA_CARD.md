# Data Card — NeuroCity

Read this before quoting any number produced by the ML pipeline.

---

## 1. Primary traffic corpus

**UCI Machine Learning Repository, dataset 492 — Metro Interstate Traffic Volume**

| | |
|---|---|
| Source | <https://archive.ics.uci.edu/dataset/492/metro+interstate+traffic+volume> |
| Location | **Westbound I-94, midway between Minneapolis and St Paul, Minnesota, USA** |
| Period | 2012-10-02 09:00 → 2018-09-30 23:00 |
| Frequency | Hourly |
| Rows | 48,204 |
| Target | `traffic_volume` (vehicles/hour), renamed `flow` |
| SHA-256 | `749c90d720360a4215bb15345526073c079ba4cc95e3fa558796d083f85fce9e` |
| MD5 | `f13e9456683f057a6a0cf82f7d64bec7` |

### Columns as distributed

```
holiday, temp, rain_1h, snow_1h, clouds_all,
weather_main, weather_description, date_time, traffic_volume
```

### Descriptive statistics (computed from the file above)

| Statistic | Value |
|---|---|
| n | 48,204 |
| mean | 3,259.8 veh/hr |
| std | 1,986.8 |
| min / max | 0 / 7,280 |
| p50 / p95 / p99 | 3,380 / 6,197 / 6,701 |

Hourly means show the expected commuter double-peak, with a minimum of
~371 veh/hr at 03:00 and a maximum of ~5,664 veh/hr at 16:00.

---

## 2. ⚠ The domain mismatch

**NeuroCity presents itself as a Bengaluru system. This corpus is from
Minneapolis.** The two differ in essentially every relevant respect:

| | I-94 Minneapolis | Bengaluru corridors |
|---|---|---|
| Road type | Grade-separated freeway | Arterial roads, signalised junctions |
| Vehicle mix | Cars, trucks | Heavy two-wheeler and auto-rickshaw share |
| Lane discipline | Enforced | Weak |
| Weather regime | Snow, sub-zero | Monsoon, no snow |
| Peak structure | Commuter double-peak | Extended, less sharply defined |

Two consequences:

1. **`snow_1h` is a live model feature for a city where it does not snow.** It
   is retained only so the feature vector matches the training columns; it is
   always zero at inference time.
2. **Offline metrics on this corpus do not describe Bengaluru accuracy.** They
   describe a US freeway in 2012–2018. Live accuracy is measured separately by
   the prediction ledger (`/api/v1/ledger/live-accuracy`).

The corpus is used as a **transferable time-of-day and weather prior**, not as
a model of this city. That is a defensible use. Presenting its R² as the
system's accuracy is not.

---

## 3. ⚠ Columns that were fabricated (now removed)

A previous revision of `ml/data/ingestion/traffic_ingestor.py` synthesised two
columns that **do not exist in the source data**:

```python
max_flow = 8000.0
df["occupancy"] = (df["flow"] / max_flow).clip(0.0, 1.0)
df["speed"]     = (120.0 * (1.0 - df["occupancy"]))
```

Both are strictly monotonic functions of the target. Their lagged forms were
therefore re-encodings of `flow_lag_1h`, and the Random Forest split on all
three:

| Feature | Importance | What it actually was |
|---|---|---|
| `occupancy_lag_1h` | 0.244 | `flow_lag_1h / 8000` |
| `speed_lag_1h` | 0.227 | `120 × (1 − flow_lag_1h/8000)` |
| `flow_lag_1h` | 0.216 | `flow_lag_1h` |
| **Combined** | **0.687** | **one variable, counted three times** |

The reported **R² = 0.9864** was, in substance, a persistence baseline —
"traffic next hour ≈ traffic this hour" — and no persistence baseline was
reported alongside it for comparison.

**Both columns are no longer produced.** `ml/training/data_loader.py`
additionally blocks them and their lagged forms, so a stale parquet file from
the old pipeline cannot silently reintroduce the leak.

---

## 4. Synthetic auxiliary datasets

`scripts/download_data.py` also generates two **entirely synthetic** datasets.

| Dataset | Rows | Nature |
|---|---|---|
| `synthetic_pollution.csv` | 20 zones × 2 years hourly | Log-normal PM2.5 with diurnal, weekly and seasonal cycles |
| `synthetic_crowd.csv` | 10 zones × 2 years hourly | Per-zone-type density profiles with random events |

Both are labelled `city: "Mumbai"` and use coordinates around 19.07 N, 72.87 E
— **Mumbai, not Bengaluru, and not Minneapolis either.**

They are generated with `np.random.seed(42)`, so they are reproducible, but
they contain no information about any real city. They must never be used to
support a claim about pollution or crowding. They exist so the feature
pipeline has columns to join against.

In practice `data_loader.py` drops them: the date ranges do not overlap the
traffic corpus, so the joined columns are >50% NaN and fail the high-NaN
filter.

---

## 5. Graph datasets (not currently used)

`download_data.py` fetches METR-LA and PEMS-BAY sensor distance matrices from
the DCRNN repository. Nothing consumes them yet. They are the natural input
for a spatio-temporal graph model over the corridor adjacency already defined
in `backend/app/brain/engine.py::ADJACENCY`.

---

## 6. Reproducibility

```bash
python scripts/download_data.py --dataset traffic
```

DVC is initialised but **has no configured remote**, so `dvc pull` cannot
retrieve anything. Until a remote is added, the checksums above are the
reproducibility guarantee: verify the downloaded file matches before training.

```bash
sha256sum ml/data/raw/traffic/metro_interstate_traffic_volume.csv
```

---

## 7. Licensing and ethics

- UCI #492 is provided for research use; cite the repository.
- The corpus contains no personal data — it is aggregate vehicle counts.
- The synthetic datasets are generated, not collected, and carry no privacy
  obligations.
- No Bengaluru-specific personal or vehicle data is collected anywhere in this
  project. The TomTom and OpenWeather feeds return aggregate, public data.
