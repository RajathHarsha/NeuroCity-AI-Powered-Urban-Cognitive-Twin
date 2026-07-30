"""
NeuroCity — Crowd Data Cleaner
================================
Input:  ml/data/processed/crowd/crowd_ingested.parquet
Output: ml/data/processed/crowd/crowd_clean.parquet
"""

import sys
from pathlib import Path
import pandas as pd
import numpy as np
from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml.config import (
    PROCESSED_CROWD_DIR,
    CROWD_DENSITY_MIN,
    CROWD_DENSITY_MAX,
    CROWD_COUNT_MIN,
    CROWD_COUNT_MAX,
    LOG_FORMAT,
)
from ml.data.cleaning.validator import validate_crowd

logger.remove()
logger.add(sys.stdout, format=LOG_FORMAT, level="DEBUG", colorize=True)


class CrowdCleaner:
    """Cleans and validates the crowd density dataset."""

    INPUT_FILE = "crowd_ingested.parquet"
    OUTPUT_FILE = "crowd_clean.parquet"

    def __init__(self):
        self.input_path = PROCESSED_CROWD_DIR / self.INPUT_FILE
        self.output_path = PROCESSED_CROWD_DIR / self.OUTPUT_FILE
        self.cleaning_report = {}

    def clean(self) -> pd.DataFrame:
        logger.info(f"Starting Crowd cleaning from: {self.input_path}")

        if not self.input_path.exists():
            raise FileNotFoundError(f"Ingested file not found: {self.input_path}")

        df = self._load()
        original_shape = df.shape

        df = self._remove_duplicates(df)
        df = self._handle_missing_values(df)
        df = self._apply_domain_rules(df)
        df = self._remove_outliers(df)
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
            f"Crowd cleaning complete. "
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
        df = df.drop_duplicates(subset=["timestamp", "zone_id"])
        removed = before - len(df)
        logger.debug(f"Removed {removed:,} duplicate rows")
        self.cleaning_report["duplicates_removed"] = removed
        return df

    def _handle_missing_values(self, df: pd.DataFrame) -> pd.DataFrame:
        missing_before = df.isnull().sum().sum()

        # Density and count: forward fill per zone
        for zone_id in df["zone_id"].unique():
            mask = df["zone_id"] == zone_id
            df.loc[mask, "density"] = df.loc[mask, "density"].ffill().bfill().fillna(0.0)
            df.loc[mask, "count"] = df.loc[mask, "count"].ffill().bfill().fillna(0)

        # event_type: fill with "normal"
        df["event_type"] = df["event_type"].fillna("normal")

        # Drop rows still missing core fields
        df = df.dropna(subset=["timestamp", "zone_id", "density"])

        missing_after = df.isnull().sum().sum()
        logger.debug(f"Missing values: {missing_before:,} → {missing_after:,}")
        self.cleaning_report["missing_filled"] = int(missing_before - missing_after)
        return df

    def _apply_domain_rules(self, df: pd.DataFrame) -> pd.DataFrame:
        before = len(df)

        # Density must be 0 to 10 persons/sqm
        df = df[
            (df["density"] >= CROWD_DENSITY_MIN) &
            (df["density"] <= CROWD_DENSITY_MAX)
        ]

        # Count must be non-negative and below absolute maximum
        df = df[
            (df["count"] >= CROWD_COUNT_MIN) &
            (df["count"] <= CROWD_COUNT_MAX)
        ]

        # Area must be positive
        df = df[df["zone_area_sqm"] > 0]

        removed = before - len(df)
        logger.debug(f"Removed {removed:,} domain violation rows")
        self.cleaning_report["domain_violations_removed"] = removed
        return df

    def _remove_outliers(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        For crowd data, we only remove extreme count outliers.
        Density spikes from events are VALID and should be kept.
        We only remove sensor/simulation errors.
        """
        before = len(df)

        # Only remove if count is non-zero but density is zero (impossible)
        invalid_mask = (df["count"] > 0) & (df["density"] == 0)
        df = df[~invalid_mask]

        # Remove if count dramatically exceeds density * area
        # (means count and density are inconsistent)
        expected_count = df["density"] * df["zone_area_sqm"]
        ratio = df["count"] / (expected_count + 1)  # +1 to avoid division by zero
        # If actual count is more than 3x the expected count, it's suspicious
        df = df[ratio <= 3.0]

        removed = before - len(df)
        logger.debug(f"Removed {removed:,} consistency violation rows")
        self.cleaning_report["outliers_removed"] = removed
        return df

    def _sort_and_reset(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.sort_values(["zone_id", "timestamp"]).reset_index(drop=True)
        return df

    def _validate(self, df: pd.DataFrame) -> None:
        logger.debug("Validating against schema...")
        is_valid, errors = validate_crowd(df)
        if is_valid:
            logger.success("Schema validation passed")
        else:
            logger.warning(f"{len(errors)} validation issues")
            for err in errors[:3]:
                logger.warning(f"  {err}")

    def _save(self, df: pd.DataFrame) -> None:
        PROCESSED_CROWD_DIR.mkdir(parents=True, exist_ok=True)
        df.to_parquet(self.output_path, index=False, engine="pyarrow")
        size_mb = self.output_path.stat().st_size / (1024 * 1024)
        logger.info(f"Saved clean Parquet: {self.output_path} ({size_mb:.2f} MB)")


if __name__ == "__main__":
    cleaner = CrowdCleaner()
    df = cleaner.clean()
    print(f"\nClean crowd sample:\n{df.head(3).to_string()}")
    print(f"\nReport: {cleaner.cleaning_report}")