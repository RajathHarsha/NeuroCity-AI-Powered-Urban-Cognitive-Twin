"""
NeuroCity — Pollution Data Cleaner
=====================================
Input:  ml/data/processed/pollution/pollution_ingested.parquet
Output: ml/data/processed/pollution/pollution_clean.parquet
"""

import sys
from pathlib import Path
import pandas as pd
import numpy as np
from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml.config import (
    PROCESSED_POLLUTION_DIR,
    POLLUTION_PM25_MIN,
    POLLUTION_PM25_MAX,
    POLLUTION_AQI_MIN,
    POLLUTION_AQI_MAX,
    LOG_FORMAT,
)
from ml.data.cleaning.validator import validate_pollution

logger.remove()
logger.add(sys.stdout, format=LOG_FORMAT, level="DEBUG", colorize=True)


class PollutionCleaner:
    """Cleans and validates the pollution dataset."""

    INPUT_FILE = "pollution_ingested.parquet"
    OUTPUT_FILE = "pollution_clean.parquet"

    def __init__(self):
        self.input_path = PROCESSED_POLLUTION_DIR / self.INPUT_FILE
        self.output_path = PROCESSED_POLLUTION_DIR / self.OUTPUT_FILE
        self.cleaning_report = {}

    def clean(self) -> pd.DataFrame:
        logger.info(f"Starting Pollution cleaning from: {self.input_path}")

        if not self.input_path.exists():
            raise FileNotFoundError(f"Ingested file not found: {self.input_path}")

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
            f"Pollution cleaning complete. "
            f"Original: {original_shape[0]:,} → Clean: {df.shape[0]:,} "
            f"({self.cleaning_report['removal_pct']}% removed)"
        )
        return df

    def _load(self) -> pd.DataFrame:
        df = pd.read_parquet(self.input_path, engine="pyarrow")
        logger.debug(f"Loaded shape: {df.shape}")
        return df

    def _remove_duplicates(self, df: pd.DataFrame) -> pd.DataFrame:
        before = len(df)
        df = df.drop_duplicates(subset=["timestamp", "location_id"])
        removed = before - len(df)
        logger.debug(f"Removed {removed:,} duplicate rows")
        self.cleaning_report["duplicates_removed"] = removed
        return df

    def _handle_missing_values(self, df: pd.DataFrame) -> pd.DataFrame:
        missing_before = df.isnull().sum().sum()

        # For pollutant readings: forward fill within each location
        pollutant_cols = ["pm25", "pm10", "no2", "co", "o3", "so2"]
        for loc_id in df["location_id"].unique():
            mask = df["location_id"] == loc_id
            for col in pollutant_cols:
                if col in df.columns:
                    df.loc[mask, col] = (
                        df.loc[mask, col].ffill().bfill()
                    )

        # AQI: recompute from pm25 if missing
        if "pm25" in df.columns and "aqi" in df.columns:
            missing_aqi = df["aqi"].isna()
            df.loc[missing_aqi, "aqi"] = (
                (df.loc[missing_aqi, "pm25"] * 1.7).clip(0, 500).astype("int16")
            )

        # Drop rows where pm25 is still missing (core column)
        df = df.dropna(subset=["timestamp", "location_id", "pm25"])

        missing_after = df.isnull().sum().sum()
        logger.debug(
            f"Missing values: {missing_before:,} → {missing_after:,}"
        )
        self.cleaning_report["missing_filled"] = int(missing_before - missing_after)
        return df

    def _remove_outliers(self, df: pd.DataFrame) -> pd.DataFrame:
        before = len(df)

        # Use IQR on pm25 — the most important signal
        Q1 = df["pm25"].quantile(0.01)   # 1st percentile (very low)
        Q3 = df["pm25"].quantile(0.99)   # 99th percentile (very high)
        # Keep everything within 1st–99th percentile
        df = df[(df["pm25"] >= Q1) & (df["pm25"] <= Q3)]

        removed = before - len(df)
        logger.debug(f"Removed {removed:,} pm25 outlier rows")
        self.cleaning_report["outliers_removed"] = removed
        return df

    def _apply_domain_rules(self, df: pd.DataFrame) -> pd.DataFrame:
        before = len(df)

        # PM2.5 must be within physical range
        df = df[
            (df["pm25"] >= POLLUTION_PM25_MIN) &
            (df["pm25"] <= POLLUTION_PM25_MAX)
        ]

        # AQI must be 0–500
        df = df[
            (df["aqi"] >= POLLUTION_AQI_MIN) &
            (df["aqi"] <= POLLUTION_AQI_MAX)
        ]

        # All pollutants must be non-negative
        for col in ["pm10", "no2", "co", "o3", "so2"]:
            if col in df.columns:
                df = df[df[col].fillna(0) >= 0]

        removed = before - len(df)
        logger.debug(f"Removed {removed:,} domain violation rows")
        self.cleaning_report["domain_violations_removed"] = removed
        return df

    def _sort_and_reset(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.sort_values(["location_id", "timestamp"]).reset_index(drop=True)
        return df

    def _validate(self, df: pd.DataFrame) -> None:
        logger.debug("Validating against schema...")
        is_valid, errors = validate_pollution(df)
        if is_valid:
            logger.success("Schema validation passed")
        else:
            logger.warning(f"{len(errors)} validation issues")
            for err in errors[:3]:
                logger.warning(f"  {err}")

    def _save(self, df: pd.DataFrame) -> None:
        PROCESSED_POLLUTION_DIR.mkdir(parents=True, exist_ok=True)
        df.to_parquet(self.output_path, index=False, engine="pyarrow")
        size_mb = self.output_path.stat().st_size / (1024 * 1024)
        logger.info(f"Saved clean Parquet: {self.output_path} ({size_mb:.2f} MB)")


if __name__ == "__main__":
    cleaner = PollutionCleaner()
    df = cleaner.clean()
    print(f"\nClean pollution sample:\n{df.head(3).to_string()}")
    print(f"\nReport: {cleaner.cleaning_report}")