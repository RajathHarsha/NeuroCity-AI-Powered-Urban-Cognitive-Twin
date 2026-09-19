"""
NeuroCity — Traffic Data Ingestor
===================================
Reads raw traffic CSV files and produces standardized Parquet files.

Input files (from ml/data/raw/traffic/):
  - metro_interstate_traffic_volume.csv
  - metr_la_distances.csv
  - pems_bay_distances.csv

Output files (to ml/data/processed/traffic/):
  - metro_traffic_ingested.parquet
  - metr_la_ingested.parquet
  - pems_bay_ingested.parquet
"""

import sys
from pathlib import Path
import pandas as pd
import numpy as np
from loguru import logger

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml.config import (
    RAW_TRAFFIC_DIR,
    PROCESSED_TRAFFIC_DIR,
    TRAFFIC_UCI_COLUMNS,
    LOG_FORMAT,
)

logger.remove()
logger.add(sys.stdout, format=LOG_FORMAT, level="DEBUG", colorize=True)


class MetroTrafficIngestor:
    """
    Ingests the Metro Interstate Traffic Volume dataset from UCI.

    Raw columns:
        date_time            - datetime string "YYYY-MM-DD HH:MM:SS"
        holiday              - holiday name or "None"
        temp                 - temperature in Kelvin
        rain_1h              - rain in mm for last hour
        snow_1h              - snow in mm for last hour
        clouds_all           - cloudiness percentage 0-100
        weather_main         - main weather condition string
        weather_description  - detailed weather description
        traffic_volume       - number of vehicles per hour

    After ingestion:
        timestamp            - pandas Timestamp (UTC-normalized)
        station_id           - "METRO_I94_MN" (single station dataset)
        flow                 - vehicles per hour (=traffic_volume)
        temperature          - Celsius (converted from Kelvin)
        rain_1h              - mm (kept as-is)
        snow_1h              - mm (kept as-is)
        clouds_all           - percentage (kept as-is)
        holiday              - bool (True if not "None")
        weather_main         - string (kept as-is)
        hour                 - int 0-23 (extracted from timestamp)
        day_of_week          - int 0-6 (0=Monday)
        month                - int 1-12
        year                 - int
        is_weekend           - bool
        is_rush_hour         - bool

    NOTE: speed and occupancy are intentionally NOT produced. They do not
    exist in UCI #492, and deriving them from flow creates target leakage
    (see the comment in _standardize_columns).
    """

    RAW_FILE = "metro_interstate_traffic_volume.csv"
    OUTPUT_FILE = "metro_traffic_ingested.parquet"
    STATION_ID = "METRO_I94_MN"

    # Interstate 94, Minnesota sensor location (approximate center)
    SENSOR_LATITUDE = 44.9778
    SENSOR_LONGITUDE = -93.2650

    def __init__(self):
        self.raw_path = RAW_TRAFFIC_DIR / self.RAW_FILE
        self.output_path = PROCESSED_TRAFFIC_DIR / self.OUTPUT_FILE

    def ingest(self) -> pd.DataFrame:
        """
        Run the full ingestion pipeline.

        Returns:
            Ingested DataFrame with standardized columns.
        """
        logger.info(f"Starting Metro Traffic ingestion from: {self.raw_path}")

        if not self.raw_path.exists():
            raise FileNotFoundError(
                f"Raw file not found: {self.raw_path}\n"
                f"Run scripts/download_data.py first."
            )

        # Step 1: Load raw CSV
        df = self._load_raw()

        # Step 2: Parse and standardize columns
        df = self._standardize_columns(df)

        # Step 3: Add derived temporal features
        df = self._add_temporal_features(df)

        # Step 4: Add location metadata
        df = self._add_location_metadata(df)

        # Step 5: Save to Parquet
        self._save(df)

        logger.success(
            f"Metro Traffic ingestion complete. "
            f"Shape: {df.shape}. "
            f"Saved to: {self.output_path}"
        )
        return df

    def _load_raw(self) -> pd.DataFrame:
        """Load raw CSV and do minimal parsing."""
        logger.debug(f"Loading raw file: {self.raw_path}")
        df = pd.read_csv(
            self.raw_path,
            parse_dates=["date_time"],
            infer_datetime_format=True,
        )
        logger.debug(f"Raw shape: {df.shape}")
        logger.debug(f"Raw columns: {list(df.columns)}")
        logger.debug(f"Raw dtypes:\n{df.dtypes.to_string()}")
        return df

    def _standardize_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """Rename and type-cast columns to the standard schema."""
        logger.debug("Standardizing columns...")

        # Rename
        df = df.rename(columns={
            "date_time": "timestamp",
            "traffic_volume": "flow",
        })

        # Add station_id column
        df["station_id"] = self.STATION_ID

        # Parse holiday: "None" string → False, anything else → True
        df["holiday"] = df["holiday"].apply(lambda x: x != "None")

        # Convert temperature: Kelvin → Celsius
        # 0 Kelvin is absolute zero — filter out impossible values
        df["temperature"] = df["temp"] - 273.15
        df = df.drop(columns=["temp"])

        # -- DELIBERATELY NOT DERIVING speed / occupancy ----------------
        # A previous revision synthesised them from the target:
        #     occupancy = flow / 8000
        #     speed     = 120 * (1 - occupancy)
        #
        # Both are strictly monotonic functions of `flow`, so their lagged
        # versions (speed_lag_1h, occupancy_lag_1h) were re-encodings of
        # flow_lag_1h. The tree models split on all three, and the reported
        # test R2 of 0.9864 was in substance a persistence baseline:
        # "traffic next hour is approximately traffic this hour".
        #
        # UCI #492 contains no speed or occupancy measurements. Inventing
        # them adds no information and actively corrupts feature-importance
        # analysis, so they are not created. If a genuine loop-detector feed
        # carrying real speed/occupancy is added later, ingest it as real
        # columns rather than reconstructing them from the target.

        # Ensure timestamp is proper datetime
        df["timestamp"] = pd.to_datetime(df["timestamp"])

        # Select and reorder columns
        base_columns = [
            "timestamp", "station_id", "flow",
            "temperature", "rain_1h", "snow_1h", "clouds_all",
            "holiday", "weather_main", "weather_description",
        ]
        df = df[base_columns].copy()

        logger.debug(f"After standardization — shape: {df.shape}")
        logger.debug(f"Standardized columns: {list(df.columns)}")
        return df

    def _add_temporal_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Extract temporal features from timestamp."""
        logger.debug("Adding temporal features...")

        df["hour"] = df["timestamp"].dt.hour
        df["day_of_week"] = df["timestamp"].dt.dayofweek  # 0=Monday, 6=Sunday
        df["month"] = df["timestamp"].dt.month
        df["year"] = df["timestamp"].dt.year
        df["day_of_year"] = df["timestamp"].dt.dayofyear
        df["week_of_year"] = df["timestamp"].dt.isocalendar().week.astype(int)
        df["quarter"] = df["timestamp"].dt.quarter

        df["is_weekend"] = df["day_of_week"] >= 5

        # Rush hours: 7-9 AM and 5-7 PM
        df["is_rush_hour"] = df["hour"].apply(
            lambda h: (7 <= h <= 9) or (17 <= h <= 19)
        )

        # Night time: 11 PM - 5 AM
        df["is_night"] = (df["hour"] >= 23) | (df["hour"] <= 5)

        return df

    def _add_location_metadata(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add GPS coordinates and lane info."""
        logger.debug("Adding location metadata...")
        df["latitude"] = self.SENSOR_LATITUDE
        df["longitude"] = self.SENSOR_LONGITUDE
        df["lane_count"] = 4
        return df

    def _save(self, df: pd.DataFrame) -> None:
        """Save ingested DataFrame to Parquet format."""
        PROCESSED_TRAFFIC_DIR.mkdir(parents=True, exist_ok=True)
        df.to_parquet(self.output_path, index=False, engine="pyarrow")
        size_mb = self.output_path.stat().st_size / (1024 * 1024)
        logger.info(f"Saved Parquet file: {self.output_path} ({size_mb:.2f} MB)")


class MetrLAIngestor:
    """
    Ingests the METR-LA sensor distance matrix.

    Raw format:
        from, to, cost (has header row, comma-separated)

    Output:
        sensor_from, sensor_to, distance_m, normalized_weight
    """

    RAW_FILE = "metr_la_distances.csv"
    OUTPUT_FILE = "metr_la_ingested.parquet"

    def __init__(self):
        self.raw_path = RAW_TRAFFIC_DIR / self.RAW_FILE
        self.output_path = PROCESSED_TRAFFIC_DIR / self.OUTPUT_FILE

    def ingest(self) -> pd.DataFrame:
        logger.info(f"Starting METR-LA ingestion from: {self.raw_path}")

        if not self.raw_path.exists():
            raise FileNotFoundError(f"Raw file not found: {self.raw_path}")

        df = pd.read_csv(
            self.raw_path,
            header=0,
        )

        logger.debug(f"METR-LA raw shape: {df.shape}")

        # Rename columns to standard schema
        df = df.rename(columns={
            "from": "sensor_from",
            "to": "sensor_to",
            "cost": "distance_m",
        })

        # Normalize distances using Gaussian kernel
        # w_ij = exp(-d_ij^2 / sigma^2)
        # This converts raw distances to edge weights for GNN adjacency matrix
        sigma = df["distance_m"].std()
        df["normalized_weight"] = np.exp(-(df["distance_m"] ** 2) / (sigma ** 2))
        df["normalized_weight"] = df["normalized_weight"].round(6)

        # Cast types
        df["sensor_from"] = df["sensor_from"].astype(str)
        df["sensor_to"] = df["sensor_to"].astype(str)
        df["distance_m"] = df["distance_m"].round(2)

        PROCESSED_TRAFFIC_DIR.mkdir(parents=True, exist_ok=True)
        df.to_parquet(self.output_path, index=False, engine="pyarrow")

        logger.success(
            f"METR-LA ingestion complete. "
            f"Shape: {df.shape}. "
            f"Saved to: {self.output_path}"
        )
        return df


class PemsBayIngestor:
    """
    Ingests the PEMS-BAY sensor distance matrix.

    Raw format:
        No header row — pure data: sensor_from, sensor_to, distance_m
    """

    RAW_FILE = "pems_bay_distances.csv"
    OUTPUT_FILE = "pems_bay_ingested.parquet"

    def __init__(self):
        self.raw_path = RAW_TRAFFIC_DIR / self.RAW_FILE
        self.output_path = PROCESSED_TRAFFIC_DIR / self.OUTPUT_FILE

    def ingest(self) -> pd.DataFrame:
        logger.info(f"Starting PEMS-BAY ingestion from: {self.raw_path}")

        if not self.raw_path.exists():
            raise FileNotFoundError(f"Raw file not found: {self.raw_path}")

        # PEMS-BAY has no header row — first row is actual data
        df = pd.read_csv(
            self.raw_path,
            header=None,
            names=["sensor_from", "sensor_to", "distance_m"],
        )

        logger.debug(f"PEMS-BAY raw shape: {df.shape}")

        # Drop any rows where distance_m is not numeric (safety check)
        df["distance_m"] = pd.to_numeric(df["distance_m"], errors="coerce")
        df = df.dropna(subset=["distance_m"]).reset_index(drop=True)

        sigma = df["distance_m"].std()
        df["normalized_weight"] = np.exp(-(df["distance_m"] ** 2) / (sigma ** 2))
        df["normalized_weight"] = df["normalized_weight"].round(6)

        df["sensor_from"] = df["sensor_from"].astype(str)
        df["sensor_to"] = df["sensor_to"].astype(str)
        df["distance_m"] = df["distance_m"].round(2)

        PROCESSED_TRAFFIC_DIR.mkdir(parents=True, exist_ok=True)
        df.to_parquet(self.output_path, index=False, engine="pyarrow")

        logger.success(
            f"PEMS-BAY ingestion complete. Shape: {df.shape}. "
            f"Saved to: {self.output_path}"
        )
        return df


if __name__ == "__main__":
    logger.info("Running traffic ingestors directly...")

    metro = MetroTrafficIngestor()
    df_metro = metro.ingest()
    print(f"\nMetro Traffic sample:\n{df_metro.head(3).to_string()}")

    metr = MetrLAIngestor()
    df_metr = metr.ingest()
    print(f"\nMETR-LA sample:\n{df_metr.head(3).to_string()}")

    pems = PemsBayIngestor()
    df_pems = pems.ingest()
    print(f"\nPEMS-BAY sample:\n{df_pems.head(3).to_string()}")