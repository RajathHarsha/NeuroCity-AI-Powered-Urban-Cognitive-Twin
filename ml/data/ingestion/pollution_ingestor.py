"""
NeuroCity — Pollution Data Ingestor
======================================
Reads raw synthetic pollution CSV and produces standardized Parquet.

Input:  ml/data/raw/pollution/synthetic_pollution.csv
Output: ml/data/processed/pollution/pollution_ingested.parquet
"""

import sys
from pathlib import Path
import pandas as pd
import numpy as np
from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml.config import (
    RAW_POLLUTION_DIR,
    PROCESSED_POLLUTION_DIR,
    AQI_BREAKPOINTS,
    LOG_FORMAT,
)

logger.remove()
logger.add(sys.stdout, format=LOG_FORMAT, level="DEBUG", colorize=True)


class PollutionIngestor:
    """
    Ingests synthetic pollution data and standardizes it.

    Input columns:
        timestamp, location_id, city, country,
        pm25, pm10, no2, co, o3, so2, aqi,
        latitude, longitude

    Output adds:
        hour, day_of_week, month, year, is_weekend,
        aqi_category, pm25_normalized, is_hazardous
    """

    RAW_FILE = "synthetic_pollution.csv"
    OUTPUT_FILE = "pollution_ingested.parquet"

    def __init__(self):
        self.raw_path = RAW_POLLUTION_DIR / self.RAW_FILE
        self.output_path = PROCESSED_POLLUTION_DIR / self.OUTPUT_FILE

    def ingest(self) -> pd.DataFrame:
        logger.info(f"Starting Pollution ingestion from: {self.raw_path}")

        if not self.raw_path.exists():
            raise FileNotFoundError(
                f"Raw file not found: {self.raw_path}\n"
                "Run scripts/download_data.py --dataset pollution first."
            )

        df = self._load_raw()
        df = self._standardize_columns(df)
        df = self._add_temporal_features(df)
        df = self._add_aqi_categories(df)
        self._save(df)

        logger.success(
            f"Pollution ingestion complete. "
            f"Shape: {df.shape}. "
            f"Saved to: {self.output_path}"
        )
        return df

    def _load_raw(self) -> pd.DataFrame:
        logger.debug(f"Loading raw file: {self.raw_path}")
        df = pd.read_csv(self.raw_path, parse_dates=["timestamp"])
        logger.debug(f"Raw shape: {df.shape}")
        logger.debug(f"Raw dtypes:\n{df.dtypes.to_string()}")
        return df

    def _standardize_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        logger.debug("Standardizing pollution columns...")

        # Ensure timestamp is datetime
        df["timestamp"] = pd.to_datetime(df["timestamp"])

        # Ensure numeric columns are float32 (saves memory vs float64)
        numeric_cols = ["pm25", "pm10", "no2", "co", "o3", "so2",
                        "latitude", "longitude"]
        for col in numeric_cols:
            if col in df.columns:
                df[col] = df[col].astype("float32")

        # Ensure aqi is int16
        df["aqi"] = df["aqi"].fillna(0).astype("int16")

        # Normalize location_id: strip whitespace, uppercase
        df["location_id"] = df["location_id"].str.strip().str.upper()

        # Fill missing string fields
        df["city"] = df["city"].fillna("Unknown")
        df["country"] = df["country"].fillna("XX")

        logger.debug(f"After standardization — shape: {df.shape}")
        return df

    def _add_temporal_features(self, df: pd.DataFrame) -> pd.DataFrame:
        logger.debug("Adding temporal features to pollution data...")

        df["hour"] = df["timestamp"].dt.hour
        df["day_of_week"] = df["timestamp"].dt.dayofweek
        df["month"] = df["timestamp"].dt.month
        df["year"] = df["timestamp"].dt.year
        df["is_weekend"] = df["day_of_week"] >= 5

        # Pollution tends to be higher during winter mornings (temperature inversion)
        # Flag this period for feature engineering in Phase 3
        df["is_winter_morning"] = (
            (df["month"].isin([11, 12, 1, 2])) &
            (df["hour"].between(5, 10))
        )

        return df

    def _add_aqi_categories(self, df: pd.DataFrame) -> pd.DataFrame:
        """Map AQI integer to categorical label using EPA breakpoints."""
        logger.debug("Adding AQI category labels...")

        def get_aqi_category(aqi_val: int) -> str:
            for category, (low, high) in AQI_BREAKPOINTS.items():
                if low <= aqi_val <= high:
                    return category
            return "Hazardous"

        df["aqi_category"] = df["aqi"].apply(get_aqi_category)
        df["is_hazardous"] = df["aqi"] > 200

        # Normalize PM2.5 to 0–1 range using WHO guideline (15 µg/m³ = safe)
        # Values above 500 µg/m³ are clipped
        df["pm25_normalized"] = (df["pm25"] / 500.0).clip(0.0, 1.0).astype("float32")

        return df

    def _save(self, df: pd.DataFrame) -> None:
        PROCESSED_POLLUTION_DIR.mkdir(parents=True, exist_ok=True)
        df.to_parquet(self.output_path, index=False, engine="pyarrow")
        size_mb = self.output_path.stat().st_size / (1024 * 1024)
        logger.info(f"Saved Parquet: {self.output_path} ({size_mb:.2f} MB)")


if __name__ == "__main__":
    ingestor = PollutionIngestor()
    df = ingestor.ingest()
    print(f"\nPollution sample:\n{df.head(3).to_string()}")
    print(f"\nAQI categories:\n{df['aqi_category'].value_counts().to_string()}")