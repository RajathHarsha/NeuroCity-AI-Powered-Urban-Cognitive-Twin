"""
NeuroCity — Crowd Data Ingestor
==================================
Reads raw synthetic crowd CSV and produces standardized Parquet.

Input:  ml/data/raw/crowd/synthetic_crowd.csv
Output: ml/data/processed/crowd/crowd_ingested.parquet
"""

import sys
from pathlib import Path
import pandas as pd
import numpy as np
from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml.config import (
    RAW_CROWD_DIR,
    PROCESSED_CROWD_DIR,
    CROWD_DENSITY_MAX,
    LOG_FORMAT,
)

logger.remove()
logger.add(sys.stdout, format=LOG_FORMAT, level="DEBUG", colorize=True)


class CrowdIngestor:
    """
    Ingests synthetic crowd density data.

    Input columns:
        timestamp, zone_id, density, count, zone_area_sqm,
        source, latitude, longitude, event_type

    Output adds:
        hour, day_of_week, month, year, is_weekend,
        is_rush_hour, density_level, is_event,
        count_normalized
    """

    RAW_FILE = "synthetic_crowd.csv"
    OUTPUT_FILE = "crowd_ingested.parquet"

    # Density level thresholds (persons per square meter)
    # Based on Fruin's Level of Service (LoS) for pedestrian facilities
    DENSITY_THRESHOLDS = {
        "LoS_A": 0.31,   # Free flow — <0.31 p/sqm
        "LoS_B": 0.43,   # Reasonably free flow
        "LoS_C": 0.72,   # Stable flow
        "LoS_D": 1.08,   # Approaching unstable
        "LoS_E": 2.17,   # Unstable — crowded
        "LoS_F": 999.0,  # Breakdown — dangerous crush
    }

    def __init__(self):
        self.raw_path = RAW_CROWD_DIR / self.RAW_FILE
        self.output_path = PROCESSED_CROWD_DIR / self.OUTPUT_FILE

    def ingest(self) -> pd.DataFrame:
        logger.info(f"Starting Crowd ingestion from: {self.raw_path}")

        if not self.raw_path.exists():
            raise FileNotFoundError(
                f"Raw file not found: {self.raw_path}\n"
                "Run scripts/download_data.py --dataset crowd first."
            )

        df = self._load_raw()
        df = self._standardize_columns(df)
        df = self._add_temporal_features(df)
        df = self._add_density_levels(df)
        self._save(df)

        logger.success(
            f"Crowd ingestion complete. "
            f"Shape: {df.shape}. "
            f"Saved to: {self.output_path}"
        )
        return df

    def _load_raw(self) -> pd.DataFrame:
        logger.debug(f"Loading raw file: {self.raw_path}")
        df = pd.read_csv(self.raw_path, parse_dates=["timestamp"])
        logger.debug(f"Raw shape: {df.shape}")
        return df

    def _standardize_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        logger.debug("Standardizing crowd columns...")

        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df["zone_id"] = df["zone_id"].str.strip().str.upper()
        df["source"] = df["source"].str.strip().str.lower()
        df["event_type"] = df["event_type"].str.strip().str.lower().fillna("normal")

        # Numeric casts
        df["density"] = df["density"].astype("float32")
        df["count"] = df["count"].astype("int32")
        df["zone_area_sqm"] = df["zone_area_sqm"].astype("float32")
        df["latitude"] = df["latitude"].astype("float32")
        df["longitude"] = df["longitude"].astype("float32")

        logger.debug(f"After standardization — shape: {df.shape}")
        return df

    def _add_temporal_features(self, df: pd.DataFrame) -> pd.DataFrame:
        logger.debug("Adding temporal features to crowd data...")

        df["hour"] = df["timestamp"].dt.hour
        df["day_of_week"] = df["timestamp"].dt.dayofweek
        df["month"] = df["timestamp"].dt.month
        df["year"] = df["timestamp"].dt.year
        df["is_weekend"] = df["day_of_week"] >= 5
        df["is_rush_hour"] = df["hour"].apply(
            lambda h: (7 <= h <= 9) or (17 <= h <= 19)
        )

        return df

    def _add_density_levels(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Classify crowd density into Level of Service (LoS) categories.
        LoS is a standard pedestrian engineering metric.
        """
        logger.debug("Adding LoS density levels...")

        def get_los(density: float) -> str:
            if density < 0.31:
                return "LoS_A"
            elif density < 0.43:
                return "LoS_B"
            elif density < 0.72:
                return "LoS_C"
            elif density < 1.08:
                return "LoS_D"
            elif density < 2.17:
                return "LoS_E"
            else:
                return "LoS_F"

        df["density_level"] = df["density"].apply(get_los)
        df["is_event"] = df["event_type"] != "normal"

        # Normalize count: divide by maximum possible count
        # Max = density_max * max_area
        max_area = df["zone_area_sqm"].max()
        df["count_normalized"] = (
            df["count"] / (CROWD_DENSITY_MAX * max_area)
        ).clip(0.0, 1.0).astype("float32")

        return df

    def _save(self, df: pd.DataFrame) -> None:
        PROCESSED_CROWD_DIR.mkdir(parents=True, exist_ok=True)
        df.to_parquet(self.output_path, index=False, engine="pyarrow")
        size_mb = self.output_path.stat().st_size / (1024 * 1024)
        logger.info(f"Saved Parquet: {self.output_path} ({size_mb:.2f} MB)")


if __name__ == "__main__":
    ingestor = CrowdIngestor()
    df = ingestor.ingest()
    print(f"\nCrowd sample:\n{df.head(3).to_string()}")
    print(f"\nDensity levels:\n{df['density_level'].value_counts().to_string()}")