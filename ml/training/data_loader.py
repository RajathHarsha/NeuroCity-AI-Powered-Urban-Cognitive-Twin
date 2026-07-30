"""
NeuroCity — Phase 3 Data Loader (Leakage-Free v2)
=================================================
Loads the neurocity_features.parquet and produces clean train/val/test splits.

LEAKAGE ISSUES FIXED:
1. Rolling features computed WITHOUT shift(1) → EXCLUDED
2. occupancy and speed at time t are target-derived (flow = occupancy × speed × const)
   → EXCLUDED. Only lagged versions (speed_lag_1h, occupancy_lag_1h) are kept.

Safe features kept:
    flow_lag_1h, flow_lag_2h, flow_lag_24h, flow_lag_168h
    speed_lag_1h, speed_lag_24h, occupancy_lag_1h
    hour_sin/cos, dow_sin/cos, month_sin/cos
    temperature, rain_1h, snow_1h, clouds_all
    is_weekend, is_rush_hour, weather_encoded
"""
import sys
from pathlib import Path
from typing import Tuple, Dict, List, Any

import numpy as np
import pandas as pd
from loguru import logger
from sklearn.preprocessing import StandardScaler
import joblib
import warnings

PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml.config import (
    PROCESSED_FEATURES_DIR,
    BASELINE_MODELS_DIR,
    LOG_FORMAT,
    ensure_directories,
)

logger.remove()
logger.add(sys.stdout, format=LOG_FORMAT, level="INFO", colorize=True)

FEATURE_FILE = PROCESSED_FEATURES_DIR / "neurocity_features.parquet"
SCALER_PATH = BASELINE_MODELS_DIR / "feature_scaler.pkl"

TARGET_COLUMN = "flow"
TIMESTAMP_COLUMN = "timestamp"

# Metadata columns to always exclude
METADATA_COLUMNS = {
    "timestamp", "station_id", "weather_main", "weather_description",
    "aqi_category_mode", "flow", "hour", "day_of_week", "month", "year",
    "day_of_year", "week_of_year", "quarter", "is_night",
}

# Rolling features computed without shift(1) — include current row's flow
LEAKING_ROLLING_COLUMNS = {
    "flow_rolling_mean_3h", "flow_rolling_mean_24h",
    "flow_rolling_std_3h", "flow_rolling_max_3h",
    "speed_rolling_mean_3h",
}

# TARGET-DERIVED: same-timestamp values used to compute flow
# flow ≈ occupancy × speed × (lanes/100)
# These must be excluded or R² ≈ 1.0 guaranteed
TARGET_DERIVED_COLUMNS = {
    "occupancy",   # same-timestamp occupancy
    "speed",       # same-timestamp speed
}

TRAIN_RATIO = 0.70
VAL_RATIO = 0.15
MIN_VARIANCE_THRESHOLD = 1e-8


class NeuroCityDataLoader:
    def __init__(self, scale_features: bool = True):
        self.scale_features = scale_features
        self.feature_columns: List[str] = []
        self.dropped_columns: Dict[str, str] = {}
        self.scaler = StandardScaler()
        self.meta: Dict[str, Any] = {}
        ensure_directories()

    def load(self):
        logger.info(f"Loading feature matrix from: {FEATURE_FILE}")

        if not FEATURE_FILE.exists():
            raise FileNotFoundError(
                f"Feature file not found: {FEATURE_FILE}\n"
                "Run Phase 1 pipeline first."
            )

        df = pd.read_parquet(FEATURE_FILE, engine="pyarrow")
        logger.info(f"Loaded: {df.shape[0]:,} rows × {df.shape[1]} columns")

        df = df.sort_values(TIMESTAMP_COLUMN).reset_index(drop=True)

        # Step 3: Select candidates
        candidate_cols = self._get_candidate_columns(df)

        # Step 4: Drop high-NaN
        candidate_cols = self._drop_high_nan_columns(df, candidate_cols)

        # Step 5: Convert booleans
        for col in candidate_cols:
            if df[col].dtype == bool or str(df[col].dtype) == "bool":
                df[col] = df[col].astype(np.int8)

        # Step 6: Drop low variance
        candidate_cols = self._drop_low_variance_columns(df, candidate_cols)
        self.feature_columns = candidate_cols

        logger.info(f"Feature columns selected: {len(self.feature_columns)}")
        if self.dropped_columns:
            logger.info(f"Columns dropped: {list(self.dropped_columns.keys())}")

        # Step 7: Build arrays
        X = df[self.feature_columns].values.astype(np.float32)
        y = df[TARGET_COLUMN].values.astype(np.float32)
        timestamps = df[TIMESTAMP_COLUMN].reset_index(drop=True)

        nan_count = np.isnan(X).sum()
        if nan_count > 0:
            logger.warning(f"Found {nan_count} NaN — filling with medians")
            for col_idx in range(X.shape[1]):
                col_nans = np.isnan(X[:, col_idx])
                if col_nans.any():
                    X[col_nans, col_idx] = np.nanmedian(X[:, col_idx])

        # Step 8: Time-based split
        n = len(X)
        n_train = int(n * TRAIN_RATIO)
        n_val = int(n * VAL_RATIO)
        n_test = n - n_train - n_val

        X_train, X_val, X_test = X[:n_train], X[n_train:n_train + n_val], X[n_train + n_val:]
        y_train, y_val, y_test = y[:n_train], y[n_train:n_train + n_val], y[n_train + n_val:]
        ts_train = timestamps.iloc[:n_train]
        ts_val = timestamps.iloc[n_train:n_train + n_val]
        ts_test = timestamps.iloc[n_train + n_val:]

        logger.info(
            f"Split sizes — Train: {n_train:,} ({TRAIN_RATIO*100:.0f}%) | "
            f"Val: {n_val:,} ({VAL_RATIO*100:.0f}%) | "
            f"Test: {n_test:,} ({(1-TRAIN_RATIO-VAL_RATIO)*100:.0f}%)"
        )
        logger.info(f"Train range: {ts_train.iloc[0]} → {ts_train.iloc[-1]}")

        # Step 9: Scale
        if self.scale_features:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                X_train = self.scaler.fit_transform(X_train)
                X_val = self.scaler.transform(X_val)
                X_test = self.scaler.transform(X_test)
            BASELINE_MODELS_DIR.mkdir(parents=True, exist_ok=True)
            joblib.dump(self.scaler, SCALER_PATH)

        # Step 10: Sanity check — no feature correlates >0.95 with target
        unscaled_X = self.scaler.inverse_transform(X_train) if self.scale_features else X_train
        for i, col in enumerate(self.feature_columns):
            corr = float(np.corrcoef(unscaled_X[:, i], y_train)[0, 1])
            if abs(corr) > 0.95:
                logger.warning(f"HIGH CORRELATION: {col} = {corr:.4f} *** LEAKAGE RISK!")

        # Step 11: Metadata
        self.meta = {
            "feature_columns": self.feature_columns,
            "dropped_columns": self.dropped_columns,
            "n_features": len(self.feature_columns),
            "n_train": n_train, "n_val": n_val, "n_test": n_test,
            "target_column": TARGET_COLUMN,
            "train_start": str(ts_train.iloc[0]), "train_end": str(ts_train.iloc[-1]),
            "val_start": str(ts_val.iloc[0]), "val_end": str(ts_val.iloc[-1]),
            "test_start": str(ts_test.iloc[0]), "test_end": str(ts_test.iloc[-1]),
            "y_train_mean": float(y_train.mean()), "y_train_std": float(y_train.std()),
            "y_train_min": float(y_train.min()), "y_train_max": float(y_train.max()),
            "scale_features": self.scale_features,
            "timestamps_test": ts_test,
        }

        logger.success(
            f"Data loading complete — {len(self.feature_columns)} features | "
            f"Target mean: {self.meta['y_train_mean']:.1f} vehicles/hr"
        )
        return X_train, X_val, X_test, y_train, y_val, y_test, self.meta

    def _get_candidate_columns(self, df: pd.DataFrame) -> List[str]:
        excluded = METADATA_COLUMNS | LEAKING_ROLLING_COLUMNS | TARGET_DERIVED_COLUMNS

        for col in df.columns:
            if col in LEAKING_ROLLING_COLUMNS:
                self.dropped_columns[col] = "leaking_rolling_feature"
            elif col in TARGET_DERIVED_COLUMNS:
                self.dropped_columns[col] = "target_derived_same_timestamp"
            elif col in METADATA_COLUMNS and col != TARGET_COLUMN:
                self.dropped_columns[col] = "metadata"

        candidates = []
        for col in df.columns:
            if col in excluded:
                continue
            dtype = str(df[col].dtype)
            if dtype in ("float32", "float64", "int8", "int16", "int32", "int64", "bool", "boolean"):
                candidates.append(col)
        return candidates

    def _drop_high_nan_columns(self, df, columns, threshold=0.50):
        to_keep, dropped = [], []
        for col in columns:
            nan_frac = df[col].isna().mean()
            if nan_frac > threshold:
                self.dropped_columns[col] = f"high_nan_{nan_frac:.1%}"
                dropped.append(col)
            else:
                to_keep.append(col)
        if dropped:
            logger.warning(f"Dropping {len(dropped)} high-NaN columns: {dropped}")
        return to_keep

    def _drop_low_variance_columns(self, df, columns):
        to_keep, dropped = [], []
        for col in columns:
            col_data = df[col].dropna()
            if len(col_data) == 0:
                self.dropped_columns[col] = "all_nan"
                dropped.append(col)
                continue
            col_std = col_data.std()
            if col_std < MIN_VARIANCE_THRESHOLD or col_data.nunique() <= 1:
                self.dropped_columns[col] = f"near_zero_variance (std={col_std:.4f})"
                dropped.append(col)
            else:
                to_keep.append(col)
        if dropped:
            logger.warning(f"Dropping {len(dropped)} constant columns: {dropped}")
        return to_keep


def load_data_for_trees():
    loader = NeuroCityDataLoader(scale_features=False)
    return loader.load()


def load_data_for_linear():
    loader = NeuroCityDataLoader(scale_features=True)
    return loader.load()


if __name__ == "__main__":
    logger.info("Testing NeuroCityDataLoader...")

    loader = NeuroCityDataLoader(scale_features=True)
    X_train, X_val, X_test, y_train, y_val, y_test, meta = loader.load()

    print(f"\nData Loader Test Results:")
    print(f"  X_train shape : {X_train.shape}")
    print(f"  X_val shape   : {X_val.shape}")
    print(f"  X_test shape  : {X_test.shape}")
    print(f"  y_train mean  : {y_train.mean():.1f}")
    print(f"  NaN in X_train: {np.isnan(X_train).sum()}")
    print(f"  Inf in X_train: {np.isinf(X_train).sum()}")

    print(f"\nFEATURES USED ({meta['n_features']}):")
    for i, col in enumerate(meta["feature_columns"], 1):
        print(f"  {i:2d}. {col}")

    print(f"\nDropped: {list(meta['dropped_columns'].keys())}")

    # Correlation check
    unscaled = NeuroCityDataLoader(scale_features=False)
    Xu, _, _, yu, _, _, _ = unscaled.load()

    print(f"\nCORRELATION WITH flow:")
    for i, col in enumerate(meta["feature_columns"]):
        corr = abs(float(np.corrcoef(Xu[:, i], yu)[0, 1]))
        flag = "*** LEAKAGE RISK" if corr > 0.95 else ""
        print(f"  {col:<35} {corr:.6f} {flag}")

    assert X_train.shape[1] == X_test.shape[1]
    assert len(y_train) == X_train.shape[0]
    assert np.isnan(X_train).sum() == 0

    for col in LEAKING_ROLLING_COLUMNS | TARGET_DERIVED_COLUMNS:
        assert col not in meta["feature_columns"], f"LEAKAGE: {col} still in features!"

    print("\ndata_loader.py test PASSED — no leaking features detected")