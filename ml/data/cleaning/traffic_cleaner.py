"""
NeuroCity — Traffic Data Cleaner
===================================
Reads ingested Parquet, applies cleaning, saves clean Parquet.

Cleaning steps applied:
  1. Remove exact duplicate rows
  2. Handle missing values (impute or drop)
  3. Remove outliers (IQR method + domain rules)
  4. Sort by timestamp
  5. Reset index
  6. Validate against schema (sample)
  7. Save clean Parquet

Input:  ml/data/processed/traffic/metro_traffic_ingested.parquet
Output: ml/data/processed/traffic/metro_traffic_clean.parquet
"""

import sys
from pathlib import Path
import pandas as pd
import numpy as np
from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml.config import (
    PROCESSED_TRAFFIC_DIR,
    TRAFFIC_SPEED_MIN,
    TRAFFIC_SPEED_MAX,
    TRAFFIC_FLOW_MIN,
    TRAFFIC_OCCUPANCY_MIN,
    TRAFFIC_OCCUPANCY_MAX,
    MAX_MISSING_RATIO,
    LOG_FORMAT,
)
from ml.data.cleaning.validator import validate_traffic

logger.remove()
logger.add(sys.stdout, format=LOG_FORMAT, level="DEBUG", colorize=True)


class TrafficCleaner:
    """
    Cleans and validates the Metro Interstate Traffic dataset.
    """

    INPUT_FILE = "metro_traffic_ingested.parquet"
    OUTPUT_FILE = "metro_traffic_clean.parquet"

    def __init__(self):
        self.input_path = PROCESSED_TRAFFIC_DIR / self.INPUT_FILE
        self.output_path = PROCESSED_TRAFFIC_DIR / self.OUTPUT_FILE
        self.cleaning_report = {}

    def clean(self) -> pd.DataFrame:
        """Run the full cleaning pipeline."""
        logger.info(f"Starting Traffic cleaning from: {self.input_path}")

        if not self.input_path.exists():
            raise FileNotFoundError(
                f"Ingested file not found: {self.input_path}\n"
                "Run run_ingestion.py first."
            )

        df = self._load()
        original_shape = df.shape

        df = self._remove_duplicates(df)
        df = self._handle_missing_values(df)
        df = self._remove_outliers(df)
        df = self._apply_domain_rules(df)
        df = self._sort_and_reset(df)
        self._validate(df)
        self._save(df)

        self.cleaning_report["original_rows"] = original_shape[0]
        self.cleaning_report["clean_rows"] = df.shape[0]
        self.cleaning_report["removed_rows"] = original_shape[0] - df.shape[0]
        self.cleaning_report["removal_pct"] = round(
            (original_shape[0] - df.shape[0]) / original_shape[0] * 100, 2
        )

        logger.success(
            f"Traffic cleaning complete. "
            f"Original: {original_shape[0]:,} rows → "
            f"Clean: {df.shape[0]:,} rows "
            f"({self.cleaning_report['removal_pct']}% removed). "
            f"Saved to: {self.output_path}"
        )
        return df

    def _load(self) -> pd.DataFrame:
        logger.debug(f"Loading: {self.input_path}")
        df = pd.read_parquet(self.input_path, engine="pyarrow")
        logger.debug(f"Loaded shape: {df.shape}")
        return df

    def _remove_duplicates(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Remove exact duplicate rows.
        A real duplicate means same timestamp AND same station.
        """
        logger.debug("Removing duplicates...")
        before = len(df)
        df = df.drop_duplicates(subset=["timestamp", "station_id"])
        removed = before - len(df)
        logger.debug(f"Removed {removed:,} duplicate rows")
        self.cleaning_report["duplicates_removed"] = removed
        return df

    def _handle_missing_values(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Handle missing values column by column with appropriate strategies.
        """
        logger.debug("Handling missing values...")
        missing_before = df.isnull().sum().sum()

        # Strategy per column:
        # flow, speed, occupancy — forward fill then backward fill (time series)
        for col in ["flow", "speed", "occupancy"]:
            if col in df.columns:
                df[col] = (
                    df.sort_values("timestamp")[col]
                    .ffill()
                    .bfill()
                )

        # temperature — forward fill (temperature changes slowly)
        if "temperature" in df.columns:
            df["temperature"] = df["temperature"].ffill().bfill()

        # weather_main — forward fill
        if "weather_main" in df.columns:
            df["weather_main"] = df["weather_main"].ffill().bfill().fillna("Clear")

        # weather_description — fill with weather_main value if missing
        if "weather_description" in df.columns:
            df["weather_description"] = (
                df["weather_description"].fillna(df["weather_main"])
            )

        # Boolean columns — fill False
        for col in ["holiday", "is_weekend", "is_rush_hour", "is_night"]:
            if col in df.columns:
                df[col] = df[col].fillna(False)

        # rain, snow, clouds — fill 0 (no precipitation if missing)
        for col in ["rain_1h", "snow_1h", "clouds_all"]:
            if col in df.columns:
                df[col] = df[col].fillna(0.0)

        # Drop any remaining rows where core columns are still missing
        core_columns = ["timestamp", "station_id", "flow"]
        df = df.dropna(subset=core_columns)

        missing_after = df.isnull().sum().sum()
        logger.debug(
            f"Missing values: {missing_before:,} before → {missing_after:,} after"
        )
        self.cleaning_report["missing_filled"] = int(missing_before - missing_after)
        return df

    def _remove_outliers(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Remove statistical outliers using the IQR method.
        Only applied to continuous sensor readings.
        """
        logger.debug("Removing statistical outliers...")
        before = len(df)

        for col in ["flow", "speed"]:
            if col not in df.columns:
                continue
            Q1 = df[col].quantile(0.25)
            Q3 = df[col].quantile(0.75)
            IQR = Q3 - Q1
            lower = Q1 - 3.0 * IQR   # using 3*IQR (less aggressive than 1.5*IQR)
            upper = Q3 + 3.0 * IQR
            outlier_mask = (df[col] < lower) | (df[col] > upper)
            outliers = outlier_mask.sum()
            if outliers > 0:
                logger.debug(f"  {col}: {outliers:,} outliers (range [{lower:.2f}, {upper:.2f}])")
            df = df[~outlier_mask]

        removed = before - len(df)
        logger.debug(f"Removed {removed:,} statistical outlier rows")
        self.cleaning_report["outliers_removed"] = removed
        return df

    def _apply_domain_rules(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Apply traffic engineering domain rules.
        These are hard physical constraints — violating them means bad sensor data.
        """
        logger.debug("Applying domain rules...")
        before = len(df)

        # Rule 1: Flow must be non-negative (can't have negative vehicles)
        df = df[df["flow"] >= TRAFFIC_FLOW_MIN]

        # Rule 2: Speed must be within physical range
        df = df[
            (df["speed"] >= TRAFFIC_SPEED_MIN) &
            (df["speed"] <= TRAFFIC_SPEED_MAX)
        ]

        # Rule 3: Occupancy must be 0 to 1 (it's a fraction)
        df = df[
            (df["occupancy"] >= TRAFFIC_OCCUPANCY_MIN) &
            (df["occupancy"] <= TRAFFIC_OCCUPANCY_MAX)
        ]

        # Rule 4: Temperature must be in physical range for earth
        if "temperature" in df.columns:
            df = df[
                (df["temperature"] >= -50) &
                (df["temperature"] <= 60)
            ]

        removed = before - len(df)
        logger.debug(f"Removed {removed:,} rows violating domain rules")
        self.cleaning_report["domain_violations_removed"] = removed
        return df

    def _sort_and_reset(self, df: pd.DataFrame) -> pd.DataFrame:
        """Sort by timestamp and reset index."""
        df = df.sort_values(["station_id", "timestamp"]).reset_index(drop=True)
        return df

    def _validate(self, df: pd.DataFrame) -> None:
        """Run schema validation on a sample."""
        logger.debug("Validating against schema...")
        is_valid, errors = validate_traffic(df)
        if is_valid:
            logger.success("Schema validation passed")
        else:
            logger.warning(f"Schema validation: {len(errors)} issues found")
            for err in errors[:5]:  # show first 5 errors only
                logger.warning(f"  {err}")

    def _save(self, df: pd.DataFrame) -> None:
        PROCESSED_TRAFFIC_DIR.mkdir(parents=True, exist_ok=True)
        df.to_parquet(self.output_path, index=False, engine="pyarrow")
        size_mb = self.output_path.stat().st_size / (1024 * 1024)
        logger.info(f"Saved clean Parquet: {self.output_path} ({size_mb:.2f} MB)")


if __name__ == "__main__":
    cleaner = TrafficCleaner()
    df = cleaner.clean()
    print(f"\nClean traffic sample:\n{df.head(3).to_string()}")
    print(f"\nCleaning report: {cleaner.cleaning_report}")
    print(f"\nColumn dtypes:\n{df.dtypes.to_string()}")
    print(f"\nMissing values:\n{df.isnull().sum().to_string()}")