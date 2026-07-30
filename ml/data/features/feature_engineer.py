"""
NeuroCity — Feature Engineering Pipeline (Leakage-Fixed)
==========================================================
Reads clean Parquet files and produces the final feature matrix
for Phase 3 ML baseline models.

CRITICAL FIX: Rolling features now use .shift(1) before .rolling()
    WRONG (causes data leakage — R²=1.0):
        df["flow"].rolling(3).mean()
        → window at row i: [flow[i-2], flow[i-1], flow[i]]
        → includes current target value

    CORRECT (no leakage):
        df["flow"].shift(1).rolling(3).mean()
        → window at row i: [flow[i-3], flow[i-2], flow[i-1]]
        → uses only PAST values, never current row

Features created:
  Temporal (cyclical):
    hour_sin, hour_cos, dow_sin, dow_cos, month_sin, month_cos

  Traffic lag features (computed with explicit shift — safe):
    flow_lag_1h       = flow.shift(1)
    flow_lag_2h       = flow.shift(2)
    flow_lag_24h      = flow.shift(24)
    flow_lag_168h     = flow.shift(168)
    speed_lag_1h      = speed.shift(1)
    speed_lag_24h     = speed.shift(24)
    occupancy_lag_1h  = occupancy.shift(1)

  Traffic rolling features (computed with shift(1) FIRST — leakage-free):
    flow_rolling_mean_3h   = flow.shift(1).rolling(3).mean()
    flow_rolling_mean_24h  = flow.shift(1).rolling(24).mean()
    flow_rolling_std_3h    = flow.shift(1).rolling(3).std()
    flow_rolling_max_3h    = flow.shift(1).rolling(3).max()
    speed_rolling_mean_3h  = speed.shift(1).rolling(3).mean()

  Pollution (joined from synthetic_pollution — may be NaN if date ranges differ):
    pm25_city_avg, aqi_city_avg, pm25_lag_1h, pm25_rolling_mean_24h
    aqi_category_encoded

  Crowd:
    crowd_density_avg, crowd_count_total, is_any_event

  Weather:
    weather_encoded

Output:
    ml/data/processed/features/neurocity_features.parquet
    ml/data/processed/features/feature_metadata.json
"""

import sys
import json
import warnings
from pathlib import Path
import pandas as pd
import numpy as np
from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml.config import (
    PROCESSED_TRAFFIC_DIR,
    PROCESSED_POLLUTION_DIR,
    PROCESSED_CROWD_DIR,
    PROCESSED_FEATURES_DIR,
    LOG_FORMAT,
)

logger.remove()
logger.add(sys.stdout, format=LOG_FORMAT, level="INFO", colorize=True)


class FeatureEngineer:
    """
    Builds the master feature matrix for NeuroCity Phase 3 ML training.
    All rolling features use .shift(1) before .rolling() to prevent leakage.
    """

    TRAFFIC_FILE = "metro_traffic_clean.parquet"
    POLLUTION_FILE = "pollution_clean.parquet"
    CROWD_FILE = "crowd_clean.parquet"
    OUTPUT_FILE = "neurocity_features.parquet"
    METADATA_FILE = "feature_metadata.json"

    AQI_ENCODING = {
        "Good": 0,
        "Moderate": 1,
        "UnhealthyForSensitiveGroups": 2,
        "Unhealthy": 3,
        "VeryUnhealthy": 4,
        "Hazardous": 5,
    }

    def __init__(self):
        self.traffic_path = PROCESSED_TRAFFIC_DIR / self.TRAFFIC_FILE
        self.pollution_path = PROCESSED_POLLUTION_DIR / self.POLLUTION_FILE
        self.crowd_path = PROCESSED_CROWD_DIR / self.CROWD_FILE
        self.output_path = PROCESSED_FEATURES_DIR / self.OUTPUT_FILE
        self.metadata_path = PROCESSED_FEATURES_DIR / self.METADATA_FILE
        self.feature_columns = []

    def build(self) -> pd.DataFrame:
        """Run the full leakage-free feature engineering pipeline."""
        logger.info("Starting Feature Engineering Pipeline (leakage-free)...")

        df_traffic = self._load_traffic()
        df_pollution = self._load_pollution()
        df_crowd = self._load_crowd()

        df = self._build_traffic_features(df_traffic)
        df = self._add_cyclical_features(df)
        df = self._add_lag_features(df)
        df = self._add_rolling_features(df)   # FIXED: uses .shift(1)
        df = self._join_pollution_features(df, df_pollution)
        df = self._join_crowd_features(df, df_crowd)
        df = self._encode_weather(df)
        df = self._drop_warmup_rows(df)
        self._verify_no_leakage(df)
        self._save(df)
        self._save_metadata(df)

        logger.success(
            f"Feature engineering complete. "
            f"Final shape: {df.shape}. "
            f"Total features: {len(self.feature_columns)}."
        )
        return df

    def _load_traffic(self) -> pd.DataFrame:
        logger.info(f"Loading traffic data from: {self.traffic_path}")
        if not self.traffic_path.exists():
            raise FileNotFoundError(
                f"Not found: {self.traffic_path}\n"
                "Run: python ml/data/cleaning/run_cleaning.py --dataset traffic"
            )
        df = pd.read_parquet(self.traffic_path, engine="pyarrow")
        logger.info(f"Traffic loaded: {df.shape}")
        return df

    def _load_pollution(self) -> pd.DataFrame:
        logger.info(f"Loading pollution data from: {self.pollution_path}")
        if not self.pollution_path.exists():
            logger.warning(
                f"Pollution file not found: {self.pollution_path}. "
                "Pollution features will be NaN — this is expected if "
                "download_data.py was not run with --dataset pollution."
            )
            return pd.DataFrame()
        df = pd.read_parquet(self.pollution_path, engine="pyarrow")
        logger.info(f"Pollution loaded: {df.shape}")
        return df

    def _load_crowd(self) -> pd.DataFrame:
        logger.info(f"Loading crowd data from: {self.crowd_path}")
        if not self.crowd_path.exists():
            logger.warning(
                f"Crowd file not found: {self.crowd_path}. "
                "Crowd features will be NaN."
            )
            return pd.DataFrame()
        df = pd.read_parquet(self.crowd_path, engine="pyarrow")
        logger.info(f"Crowd loaded: {df.shape}")
        return df

    def _build_traffic_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Select and prepare base traffic features."""
        logger.info("Building base traffic features...")

        base_cols = [
            "timestamp", "station_id", "flow", "occupancy", "speed",
            "temperature", "rain_1h", "snow_1h", "clouds_all",
            "holiday", "weather_main", "hour", "day_of_week",
            "month", "year", "is_weekend", "is_rush_hour",
        ]

        existing_cols = [c for c in base_cols if c in df.columns]
        df = df[existing_cols].copy()
        df = df.sort_values("timestamp").reset_index(drop=True)

        return df

    def _add_cyclical_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Encode cyclical time features using sine and cosine.
        Wraps time around a circle so hour 23 is close to hour 0.
        """
        logger.info("Adding cyclical temporal features...")

        df["hour_sin"] = np.sin(2 * np.pi * df["hour"] / 24).round(6)
        df["hour_cos"] = np.cos(2 * np.pi * df["hour"] / 24).round(6)
        df["dow_sin"] = np.sin(2 * np.pi * df["day_of_week"] / 7).round(6)
        df["dow_cos"] = np.cos(2 * np.pi * df["day_of_week"] / 7).round(6)
        df["month_sin"] = np.sin(2 * np.pi * df["month"] / 12).round(6)
        df["month_cos"] = np.cos(2 * np.pi * df["month"] / 12).round(6)

        return df

    def _add_lag_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Add lag features using explicit .shift(n).
        .shift(n) at row i gives the value from n rows (hours) ago.
        These are SAFE — they never include the current row's value.
        """
        logger.info("Adding lag features (leakage-free: explicit .shift())...")

        df = df.sort_values("timestamp").reset_index(drop=True)

        # Flow lags
        df["flow_lag_1h"] = df["flow"].shift(1)
        df["flow_lag_2h"] = df["flow"].shift(2)
        df["flow_lag_24h"] = df["flow"].shift(24)
        df["flow_lag_168h"] = df["flow"].shift(168)

        # Speed lags
        df["speed_lag_1h"] = df["speed"].shift(1)
        df["speed_lag_24h"] = df["speed"].shift(24)

        # Occupancy lags
        df["occupancy_lag_1h"] = df["occupancy"].shift(1)

        return df

    def _add_rolling_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Add rolling window statistics using .shift(1).rolling().

        CRITICAL: .shift(1) is applied BEFORE .rolling().
        This ensures the window at row i uses rows [i-n, ..., i-1],
        never including row i itself.

        WITHOUT .shift(1):  window at i = [flow[i-2], flow[i-1], flow[i]]
                            → includes target → R²=1.0 (data leakage)

        WITH .shift(1):     window at i = [flow[i-3], flow[i-2], flow[i-1]]
                            → uses only past values → no leakage
        """
        logger.info(
            "Adding rolling features (leakage-free: .shift(1).rolling())..."
        )

        flow_shifted = df["flow"].shift(1)
        speed_shifted = df["speed"].shift(1)

        # 3-hour rolling statistics (using shifted series)
        df["flow_rolling_mean_3h"] = (
            flow_shifted.rolling(window=3, min_periods=1).mean().round(2)
        )
        df["flow_rolling_std_3h"] = (
            flow_shifted.rolling(window=3, min_periods=1).std().fillna(0).round(2)
        )
        df["flow_rolling_max_3h"] = (
            flow_shifted.rolling(window=3, min_periods=1).max().round(2)
        )

        # 24-hour rolling mean (shifted)
        df["flow_rolling_mean_24h"] = (
            flow_shifted.rolling(window=24, min_periods=1).mean().round(2)
        )

        # Speed rolling
        df["speed_rolling_mean_3h"] = (
            speed_shifted.rolling(window=3, min_periods=1).mean().round(2)
        )

        return df

    def _join_pollution_features(
        self, df_traffic: pd.DataFrame, df_pollution: pd.DataFrame
    ) -> pd.DataFrame:
        """Join city-wide average pollution features by hour."""
        logger.info("Joining pollution features...")

        if df_pollution.empty:
            logger.warning(
                "No pollution data available — "
                "pm25_city_avg, aqi_city_avg will be NaN. "
                "These will be dropped by data_loader.py automatically."
            )
            df_traffic["pm25_city_avg"] = np.nan
            df_traffic["aqi_city_avg"] = np.nan
            df_traffic["aqi_category_encoded"] = np.nan
            df_traffic["pm25_lag_1h"] = np.nan
            df_traffic["pm25_rolling_mean_24h"] = np.nan
            return df_traffic

        # Aggregate to hourly city average
        df_poll_agg = (
            df_pollution
            .groupby("timestamp")
            .agg(
                pm25_city_avg=("pm25", "mean"),
                aqi_city_avg=("aqi", "mean"),
                aqi_category_mode=("aqi_category", lambda x: x.mode()[0]),
            )
            .reset_index()
        )

        df_traffic["timestamp_hour"] = pd.to_datetime(
            df_traffic["timestamp"]
        ).dt.floor("h")
        df_poll_agg["timestamp_hour"] = pd.to_datetime(
            df_poll_agg["timestamp"]
        ).dt.floor("h")

        df = df_traffic.merge(
            df_poll_agg[[
                "timestamp_hour", "pm25_city_avg",
                "aqi_city_avg", "aqi_category_mode",
            ]],
            on="timestamp_hour",
            how="left",
        )

        df["aqi_category_encoded"] = (
            df["aqi_category_mode"]
            .map(self.AQI_ENCODING)
            .fillna(0)
            .astype("int8")
        )

        # Pollution lags — also shifted to prevent leakage
        df["pm25_lag_1h"] = df["pm25_city_avg"].shift(1)
        df["pm25_rolling_mean_24h"] = (
            df["pm25_city_avg"].shift(1).rolling(window=24, min_periods=1).mean().round(2)
        )

        df = df.drop(
            columns=["timestamp_hour", "aqi_category_mode"],
            errors="ignore",
        )

        logger.info(f"After pollution join — shape: {df.shape}")
        return df

    def _join_crowd_features(
        self, df_traffic: pd.DataFrame, df_crowd: pd.DataFrame
    ) -> pd.DataFrame:
        """Join aggregate crowd features by hour."""
        logger.info("Joining crowd features...")

        if df_crowd.empty:
            logger.warning(
                "No crowd data available — crowd features will be NaN. "
                "These will be dropped by data_loader.py automatically."
            )
            df_traffic["crowd_density_avg"] = np.nan
            df_traffic["crowd_count_total"] = np.nan
            df_traffic["is_any_event"] = np.nan
            return df_traffic

        df_crowd_agg = (
            df_crowd
            .groupby("timestamp")
            .agg(
                crowd_density_avg=("density", "mean"),
                crowd_count_total=("count", "sum"),
                is_any_event=("is_event", "any"),
            )
            .reset_index()
        )

        df_traffic["timestamp_hour"] = pd.to_datetime(
            df_traffic["timestamp"]
        ).dt.floor("h")
        df_crowd_agg["timestamp_hour"] = pd.to_datetime(
            df_crowd_agg["timestamp"]
        ).dt.floor("h")

        df = df_traffic.merge(
            df_crowd_agg[[
                "timestamp_hour", "crowd_density_avg",
                "crowd_count_total", "is_any_event",
            ]],
            on="timestamp_hour",
            how="left",
        )

        df["is_any_event"] = df["is_any_event"].fillna(False)
        df["crowd_density_avg"] = df["crowd_density_avg"].fillna(0.0)
        df["crowd_count_total"] = df["crowd_count_total"].fillna(0)

        df = df.drop(columns=["timestamp_hour"], errors="ignore")

        logger.info(f"After crowd join — shape: {df.shape}")
        return df

    def _encode_weather(self, df: pd.DataFrame) -> pd.DataFrame:
        """Encode weather_main as ordinal integer."""
        weather_encoding = {
            "Clear": 0, "Clouds": 1, "Mist": 2, "Fog": 3,
            "Haze": 4, "Rain": 5, "Drizzle": 6, "Snow": 7,
            "Thunderstorm": 8, "Squall": 9, "Smoke": 10,
        }
        if "weather_main" in df.columns:
            df["weather_encoded"] = (
                df["weather_main"]
                .map(weather_encoding)
                .fillna(0)
                .astype("int8")
            )
        return df

    def _drop_warmup_rows(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Drop rows where flow_lag_168h is NaN.
        The first 168 rows (1 week) cannot have a valid 168h lag.
        """
        logger.info("Dropping warm-up rows (first 168 rows — lag_168h is NaN)...")
        before = len(df)
        if "flow_lag_168h" in df.columns:
            df = df.dropna(subset=["flow_lag_168h"])
        removed = before - len(df)
        logger.info(f"Dropped {removed:,} warm-up rows")
        return df.reset_index(drop=True)

    def _verify_no_leakage(self, df: pd.DataFrame) -> None:
        """
        Verify that no rolling feature has correlation > 0.99 with target.
        If it does, the rolling feature is still leaking.
        """
        logger.info("Verifying no data leakage in rolling features...")

        rolling_cols = [
            c for c in df.columns
            if "rolling" in c and c != "flow"
        ]

        leaked = []
        for col in rolling_cols:
            if col in df.columns and "flow" in df.columns:
                clean = df[[col, "flow"]].dropna()
                if len(clean) > 100:
                    corr = abs(float(
                        np.corrcoef(clean[col].values, clean["flow"].values)[0, 1]
                    ))
                    if corr > 0.99:
                        leaked.append((col, corr))

        if leaked:
            for col, corr in leaked:
                logger.error(
                    f"LEAKAGE DETECTED: {col} has correlation {corr:.6f} with flow. "
                    "This column includes the current row's flow value. "
                    "The .shift(1) fix may not have been applied correctly."
                )
            raise ValueError(
                f"Data leakage detected in rolling features: {leaked}. "
                "Regenerate the feature file after verifying feature_engineer.py "
                "uses .shift(1).rolling() for all rolling features."
            )
        else:
            logger.success(
                "Leakage verification passed — "
                "all rolling features have correlation < 0.99 with target"
            )

    def _save(self, df: pd.DataFrame) -> None:
        """Save the final feature matrix as Parquet."""
        PROCESSED_FEATURES_DIR.mkdir(parents=True, exist_ok=True)

        # Record feature columns
        exclude = {
            "timestamp", "station_id", "weather_main",
            "weather_description", "aqi_category_mode",
        }
        self.feature_columns = [
            c for c in df.columns
            if c not in exclude
            and str(df[c].dtype) in (
                "float64", "float32", "int64", "int32",
                "int16", "int8", "bool"
            )
        ]

        df.to_parquet(self.output_path, index=False, engine="pyarrow")
        size_mb = self.output_path.stat().st_size / (1024 * 1024)
        logger.info(f"Saved features Parquet: {self.output_path} ({size_mb:.2f} MB)")

    def _save_metadata(self, df: pd.DataFrame) -> None:
        """Save metadata JSON describing the feature matrix."""
        metadata = {
            "total_rows": len(df),
            "total_columns": len(df.columns),
            "feature_columns": self.feature_columns,
            "target_column": "flow",
            "timestamp_column": "timestamp",
            "leakage_fix_applied": True,
            "rolling_features_use_shift1": True,
            "date_range": {
                "start": str(df["timestamp"].min()),
                "end": str(df["timestamp"].max()),
            },
        }

        PROCESSED_FEATURES_DIR.mkdir(parents=True, exist_ok=True)
        with open(self.metadata_path, "w") as f:
            json.dump(metadata, f, indent=2, default=str)

        logger.info(f"Saved feature metadata: {self.metadata_path}")


if __name__ == "__main__":
    engineer = FeatureEngineer()
    df = engineer.build()
    print(f"\nFinal feature matrix:")
    print(f"  Shape:    {df.shape}")
    print(f"  Columns:  {list(df.columns)}")

    # Quick leakage check
    rolling_cols = [c for c in df.columns if "rolling" in c]
    print(f"\nRolling columns created: {rolling_cols}")
    print("\nVerifying no leakage (correlation with flow):")
    for col in rolling_cols:
        clean = df[[col, "flow"]].dropna()
        corr = abs(float(np.corrcoef(clean[col].values, clean["flow"].values)[0, 1]))
        flag = " *** LEAKAGE" if corr > 0.99 else " OK"
        print(f"  {col:<35} corr={corr:.6f}{flag}")