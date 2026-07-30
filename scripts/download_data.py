"""
NeuroCity — Dataset Download Script
====================================
Downloads all Phase 1 datasets from their official sources.

Datasets downloaded:
1. Metro Interstate Traffic Volume (UCI ML Repository)
2. METR-LA sensor distances (DCRNN GitHub)
3. PEMS-BAY sensor distances (DCRNN GitHub)
4. Synthetic pollution data (generated from realistic distributions)
5. Synthetic crowd data (generated from realistic distributions)

Usage (from project root with venv activated):
    python scripts/download_data.py
    python scripts/download_data.py --dataset traffic
    python scripts/download_data.py --dataset pollution
    python scripts/download_data.py --dataset all
"""

import sys
import os
import gzip
import shutil
import hashlib
import argparse
import time
from pathlib import Path

import requests
from tqdm import tqdm
from loguru import logger
import numpy as np
import pandas as pd

# Add project root to path so we can import ml.config
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml.config import (
    RAW_TRAFFIC_DIR,
    RAW_POLLUTION_DIR,
    RAW_CROWD_DIR,
    TRAFFIC_UCI_URL,
    TRAFFIC_UCI_FILENAME,
    METR_LA_URL,
    METR_LA_FILENAME,
    PEMS_BAY_URL,
    PEMS_BAY_FILENAME,
    SYNTHETIC_CROWD_STATIONS,
    SYNTHETIC_CROWD_DAYS,
    LOG_FORMAT,
    ensure_directories,
)

# ─────────────────────────────────────────────────────────────
# Configure logger
# ─────────────────────────────────────────────────────────────
logger.remove()
logger.add(sys.stdout, format=LOG_FORMAT, level="DEBUG", colorize=True)
logger.add(
    PROJECT_ROOT / "ml" / "data" / "download.log",
    format=LOG_FORMAT,
    level="DEBUG",
    rotation="10 MB",
)


# ─────────────────────────────────────────────────────────────
# Helper: Download a single file with progress bar
# ─────────────────────────────────────────────────────────────
def download_file(url: str, dest_path: Path, max_retries: int = 3) -> bool:
    """
    Download a file from URL to dest_path with progress bar.

    Args:
        url: The URL to download from.
        dest_path: The local path to save the file.
        max_retries: Number of retry attempts on failure.

    Returns:
        True if download succeeded, False otherwise.
    """
    dest_path.parent.mkdir(parents=True, exist_ok=True)

    for attempt in range(1, max_retries + 1):
        try:
            logger.info(f"Downloading (attempt {attempt}/{max_retries}): {url}")
            logger.info(f"Saving to: {dest_path}")

            response = requests.get(url, stream=True, timeout=60)
            response.raise_for_status()

            total_size = int(response.headers.get("content-length", 0))
            block_size = 8192  # 8 KB chunks

            with (
                open(dest_path, "wb") as f,
                tqdm(
                    desc=dest_path.name,
                    total=total_size,
                    unit="iB",
                    unit_scale=True,
                    unit_divisor=1024,
                ) as progress_bar,
            ):
                for chunk in response.iter_content(block_size):
                    size = f.write(chunk)
                    progress_bar.update(size)

            logger.success(f"Downloaded: {dest_path.name} ({dest_path.stat().st_size / 1024:.1f} KB)")
            return True

        except requests.exceptions.Timeout:
            logger.warning(f"Timeout on attempt {attempt}. Retrying...")
            time.sleep(2 ** attempt)  # exponential backoff

        except requests.exceptions.ConnectionError as e:
            logger.warning(f"Connection error on attempt {attempt}: {e}")
            time.sleep(2 ** attempt)

        except requests.exceptions.HTTPError as e:
            logger.error(f"HTTP error {e.response.status_code}: {e}")
            return False

        except Exception as e:
            logger.error(f"Unexpected error: {e}")
            return False

    logger.error(f"Failed to download after {max_retries} attempts: {url}")
    return False


# ─────────────────────────────────────────────────────────────
# Helper: Decompress .gz file
# ─────────────────────────────────────────────────────────────
def decompress_gz(gz_path: Path, output_path: Path) -> bool:
    """
    Decompress a .gz file to output_path.

    Args:
        gz_path: Path to the .gz compressed file.
        output_path: Path for the decompressed output file.

    Returns:
        True if decompression succeeded.
    """
    try:
        logger.info(f"Decompressing: {gz_path.name}")
        with gzip.open(gz_path, "rb") as f_in:
            with open(output_path, "wb") as f_out:
                shutil.copyfileobj(f_in, f_out)
        logger.success(f"Decompressed to: {output_path.name}")
        return True
    except Exception as e:
        logger.error(f"Decompression failed: {e}")
        return False


# ─────────────────────────────────────────────────────────────
# Dataset 1: Metro Interstate Traffic Volume (UCI)
# ─────────────────────────────────────────────────────────────
def download_traffic_uci() -> bool:
    """
    Download the Metro Interstate Traffic Volume dataset from UCI ML Repository.

    Dataset details:
    - Source: UCI Machine Learning Repository
    - Records: ~48,204 hourly readings
    - Columns: date_time, holiday, temp, rain_1h, snow_1h, clouds_all,
                weather_main, weather_description, traffic_volume
    - Location: Interstate 94, Minneapolis–Saint Paul, Minnesota, USA
    - Time range: October 2012 – September 2018
    """
    logger.info("=" * 50)
    logger.info("DATASET 1: Metro Interstate Traffic Volume (UCI)")
    logger.info("=" * 50)

    gz_path = RAW_TRAFFIC_DIR / TRAFFIC_UCI_FILENAME
    csv_path = RAW_TRAFFIC_DIR / "metro_interstate_traffic_volume.csv"

    # Skip if already downloaded and decompressed
    if csv_path.exists() and csv_path.stat().st_size > 1000:
        logger.info(f"Already exists: {csv_path.name} — skipping download")
        return True

    # Download the compressed file
    success = download_file(TRAFFIC_UCI_URL, gz_path)
    if not success:
        logger.error("Traffic UCI download failed")
        return False

    # Decompress
    success = decompress_gz(gz_path, csv_path)
    if not success:
        return False

    # Quick validation — open and check shape
    try:
        df = pd.read_csv(csv_path)
        logger.info(f"Traffic UCI — Shape: {df.shape}")
        logger.info(f"Traffic UCI — Columns: {list(df.columns)}")
        logger.info(f"Traffic UCI — Date range: {df['date_time'].iloc[0]} to {df['date_time'].iloc[-1]}")
        logger.success("Traffic UCI dataset ready")
        return True
    except Exception as e:
        logger.error(f"Validation failed: {e}")
        return False


# ─────────────────────────────────────────────────────────────
# Dataset 2: METR-LA Sensor Distance Matrix (DCRNN)
# ─────────────────────────────────────────────────────────────
def download_metr_la() -> bool:
    """
    Download the METR-LA sensor distance matrix from DCRNN repository.

    Dataset details:
    - Source: DCRNN paper (Diffusion Convolutional Recurrent Neural Network)
    - Content: Pairwise road network distances between 207 traffic sensors
    - Used in Phase 6 to build the adjacency matrix for Graph Attention Network
    - Columns: from, to, distance (in meters)
    """
    logger.info("=" * 50)
    logger.info("DATASET 2: METR-LA Sensor Distances (DCRNN)")
    logger.info("=" * 50)

    dest_path = RAW_TRAFFIC_DIR / METR_LA_FILENAME

    if dest_path.exists() and dest_path.stat().st_size > 100:
        logger.info(f"Already exists: {dest_path.name} — skipping download")
        return True

    success = download_file(METR_LA_URL, dest_path)
    if not success:
        logger.error("METR-LA download failed")
        return False

    try:
        df = pd.read_csv(dest_path, header=None, names=["from", "to", "distance"])
        logger.info(f"METR-LA — Shape: {df.shape}")
        logger.info(f"METR-LA — Sample:\n{df.head(3).to_string()}")
        logger.success("METR-LA dataset ready")
        return True
    except Exception as e:
        logger.error(f"Validation failed: {e}")
        return False


# ─────────────────────────────────────────────────────────────
# Dataset 3: PEMS-BAY Sensor Distance Matrix (DCRNN)
# ─────────────────────────────────────────────────────────────
def download_pems_bay() -> bool:
    """
    Download the PEMS-BAY sensor distance matrix from DCRNN repository.

    Dataset details:
    - Source: DCRNN paper
    - Content: Pairwise distances between 325 Bay Area traffic sensors
    - Used in Phase 6 alongside METR-LA for GNN training
    - Columns: from, to, distance (in meters)
    """
    logger.info("=" * 50)
    logger.info("DATASET 3: PEMS-BAY Sensor Distances (DCRNN)")
    logger.info("=" * 50)

    dest_path = RAW_TRAFFIC_DIR / PEMS_BAY_FILENAME

    if dest_path.exists() and dest_path.stat().st_size > 100:
        logger.info(f"Already exists: {dest_path.name} — skipping download")
        return True

    success = download_file(PEMS_BAY_URL, dest_path)
    if not success:
        logger.error("PEMS-BAY download failed")
        return False

    try:
        df = pd.read_csv(dest_path, header=None, names=["from", "to", "distance"])
        logger.info(f"PEMS-BAY — Shape: {df.shape}")
        logger.info(f"PEMS-BAY — Sample:\n{df.head(3).to_string()}")
        logger.success("PEMS-BAY dataset ready")
        return True
    except Exception as e:
        logger.error(f"Validation failed: {e}")
        return False


# ─────────────────────────────────────────────────────────────
# Dataset 4: Synthetic Pollution Data
# ─────────────────────────────────────────────────────────────
def generate_pollution_data() -> bool:
    """
    Generate realistic synthetic air quality data.

    Why synthetic?
    - OpenAQ requires API key registration
    - EPA AQS requires data agreement
    - For Phase 3 baseline models, synthetic data with realistic
      statistical properties is sufficient
    - Phase 7 can be connected to real APIs later

    The synthetic data follows:
    - PM2.5 follows a log-normal distribution (realistic for urban air quality)
    - Daily and seasonal cycles are embedded
    - Correlation with traffic volume is embedded
    - Random pollution events (spikes) are included
    """
    logger.info("=" * 50)
    logger.info("DATASET 4: Generating Synthetic Pollution Data")
    logger.info("=" * 50)

    output_path = RAW_POLLUTION_DIR / "synthetic_pollution.csv"

    if output_path.exists() and output_path.stat().st_size > 1000:
        logger.info(f"Already exists: {output_path.name} — skipping generation")
        return True

    np.random.seed(42)  # reproducibility

    # City zones we are simulating
    zones = [
        {"zone_id": f"ZONE_{i:02d}", "lat": 19.0760 + i * 0.01, "lon": 72.8777 + i * 0.01}
        for i in range(20)
    ]

    # Generate hourly readings for 2 years
    start_date = pd.Timestamp("2022-01-01")
    end_date = pd.Timestamp("2023-12-31 23:00:00")
    timestamps = pd.date_range(start=start_date, end=end_date, freq="h")

    records = []

    for zone in zones:
        logger.debug(f"Generating pollution data for {zone['zone_id']}...")
        n = len(timestamps)

        # Hour of day effect: pollution peaks at rush hours (7-9am, 5-7pm)
        hour_effect = np.array([
            1.5 if (7 <= ts.hour <= 9 or 17 <= ts.hour <= 19) else
            0.7 if (0 <= ts.hour <= 5) else 1.0
            for ts in timestamps
        ])

        # Day of week effect: lower on weekends
        dow_effect = np.array([
            0.75 if ts.dayofweek >= 5 else 1.0
            for ts in timestamps
        ])

        # Seasonal effect: higher in winter (months 11-2), lower in monsoon (6-9)
        season_effect = np.array([
            1.4 if ts.month in [11, 12, 1, 2] else
            0.6 if ts.month in [6, 7, 8, 9] else 1.0
            for ts in timestamps
        ])

        # Base PM2.5 (log-normal)
        base_pm25 = np.random.lognormal(mean=3.5, sigma=0.6, size=n)

        # Combine effects
        pm25 = base_pm25 * hour_effect * dow_effect * season_effect

        # Add random pollution spike events (industrial accidents, wildfires)
        spike_indices = np.random.choice(n, size=int(n * 0.01), replace=False)
        pm25[spike_indices] *= np.random.uniform(3, 8, size=len(spike_indices))

        # Clip to realistic range
        pm25 = np.clip(pm25, 0.5, 800.0)

        # Derive other pollutants from PM2.5 with correlated noise
        pm10 = pm25 * np.random.uniform(1.5, 2.5, size=n) + np.random.normal(0, 5, n)
        no2 = pm25 * 0.8 + np.random.normal(20, 10, n)
        co = pm25 * 0.5 + np.random.normal(500, 100, n)
        o3 = np.random.normal(50, 15, n) - pm25 * 0.1  # inverse correlation
        so2 = pm25 * 0.3 + np.random.normal(10, 5, n)

        # Clip negatives
        pm10 = np.clip(pm10, 0, 1500)
        no2 = np.clip(no2, 0, 500)
        co = np.clip(co, 0, 10000)
        o3 = np.clip(o3, 0, 300)
        so2 = np.clip(so2, 0, 400)

        # Compute AQI from PM2.5 (simplified EPA formula)
        aqi = np.clip((pm25 * 1.7).astype(int), 0, 500)

        zone_df = pd.DataFrame({
            "timestamp": timestamps,
            "location_id": zone["zone_id"],
            "city": "Mumbai",
            "country": "IN",
            "pm25": pm25.round(2),
            "pm10": pm10.round(2),
            "no2": no2.round(2),
            "co": co.round(2),
            "o3": o3.round(2),
            "so2": so2.round(2),
            "aqi": aqi,
            "latitude": zone["lat"],
            "longitude": zone["lon"],
        })

        records.append(zone_df)

    df = pd.concat(records, ignore_index=True)
    df = df.sort_values(["timestamp", "location_id"]).reset_index(drop=True)
    df.to_csv(output_path, index=False)

    logger.info(f"Pollution data — Shape: {df.shape}")
    logger.info(f"Pollution data — PM2.5 stats:\n{df['pm25'].describe().to_string()}")
    logger.success(f"Synthetic pollution data saved: {output_path}")
    return True


# ─────────────────────────────────────────────────────────────
# Dataset 5: Synthetic Crowd Data
# ─────────────────────────────────────────────────────────────
def generate_crowd_data() -> bool:
    """
    Generate realistic synthetic crowd density data.

    Why synthetic?
    - UCF-CC-50 and ShanghaiTech crowd datasets are image datasets
      used for computer vision (Phase 7), not tabular time series
    - For Phase 3 baseline models, we need tabular crowd counts
    - We embed realistic patterns: daily cycles, event spikes,
      zone-type differences (commercial vs residential)

    Zone types and their crowd patterns:
    - Commercial: peaks at lunch (12-1pm) and evening (6-8pm)
    - Transit hub: peaks at rush hours (7-9am, 5-7pm)
    - Residential: peaks at morning and evening
    - Market: peaks midday on weekdays
    """
    logger.info("=" * 50)
    logger.info("DATASET 5: Generating Synthetic Crowd Data")
    logger.info("=" * 50)

    output_path = RAW_CROWD_DIR / "synthetic_crowd.csv"

    if output_path.exists() and output_path.stat().st_size > 1000:
        logger.info(f"Already exists: {output_path.name} — skipping generation")
        return True

    np.random.seed(42)

    zone_types = [
        {"zone_id": "COMMERCIAL_01", "type": "commercial", "area": 50000, "lat": 19.0760, "lon": 72.8777},
        {"zone_id": "COMMERCIAL_02", "type": "commercial", "area": 45000, "lat": 19.0780, "lon": 72.8800},
        {"zone_id": "TRANSIT_01",    "type": "transit",    "area": 25000, "lat": 19.0740, "lon": 72.8750},
        {"zone_id": "TRANSIT_02",    "type": "transit",    "area": 30000, "lat": 19.0820, "lon": 72.8820},
        {"zone_id": "RESIDENTIAL_01","type": "residential","area": 100000,"lat": 19.0700, "lon": 72.8700},
        {"zone_id": "RESIDENTIAL_02","type": "residential","area": 80000, "lat": 19.0850, "lon": 72.8850},
        {"zone_id": "MARKET_01",     "type": "market",     "area": 20000, "lat": 19.0760, "lon": 72.8850},
        {"zone_id": "MARKET_02",     "type": "market",     "area": 15000, "lat": 19.0710, "lon": 72.8810},
        {"zone_id": "PARK_01",       "type": "park",       "area": 200000,"lat": 19.0680, "lon": 72.8680},
        {"zone_id": "HOSPITAL_01",   "type": "hospital",   "area": 35000, "lat": 19.0800, "lon": 72.8760},
    ]

    # Hourly density profiles per zone type (0-23 hours)
    # Values are multipliers on base density
    density_profiles = {
        "commercial":  [0.1, 0.05, 0.05, 0.05, 0.1, 0.2, 0.5, 0.8, 0.9, 0.95, 1.0, 0.9,
                        1.0, 0.95, 0.9, 0.85, 0.8, 0.9, 0.7, 0.5, 0.3, 0.2, 0.15, 0.1],
        "transit":     [0.1, 0.05, 0.05, 0.05, 0.15, 0.4, 0.8, 1.0, 0.9, 0.6, 0.5, 0.6,
                        0.7, 0.6, 0.5, 0.6, 0.8, 1.0, 0.9, 0.6, 0.4, 0.3, 0.2, 0.1],
        "residential": [0.5, 0.4, 0.3, 0.3, 0.3, 0.4, 0.6, 0.8, 0.7, 0.5, 0.4, 0.4,
                        0.5, 0.4, 0.4, 0.4, 0.5, 0.7, 0.8, 0.9, 0.8, 0.7, 0.6, 0.5],
        "market":      [0.05, 0.05, 0.05, 0.05, 0.05, 0.1, 0.3, 0.6, 0.8, 0.9, 1.0, 1.0,
                        0.9, 0.85, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1, 0.05, 0.05],
        "park":        [0.05, 0.05, 0.05, 0.05, 0.05, 0.1, 0.2, 0.4, 0.5, 0.6, 0.7, 0.75,
                        0.8, 0.7, 0.65, 0.6, 0.55, 0.5, 0.4, 0.3, 0.2, 0.15, 0.1, 0.05],
        "hospital":    [0.4, 0.35, 0.3, 0.3, 0.35, 0.4, 0.5, 0.7, 0.9, 1.0, 1.0, 0.95,
                        0.9, 0.85, 0.8, 0.75, 0.8, 0.85, 0.7, 0.6, 0.55, 0.5, 0.45, 0.4],
    }

    # Base crowd counts per zone type (persons)
    base_counts = {
        "commercial": 5000, "transit": 3000, "residential": 2000,
        "market": 4000, "park": 1000, "hospital": 2500,
    }

    start_date = pd.Timestamp("2022-01-01")
    end_date = pd.Timestamp("2023-12-31 23:00:00")
    timestamps = pd.date_range(start=start_date, end=end_date, freq="h")

    records = []

    for zone in zone_types:
        logger.debug(f"Generating crowd data for {zone['zone_id']}...")
        zone_type = zone["type"]
        profile = density_profiles[zone_type]
        base_count = base_counts[zone_type]
        area = zone["area"]

        n = len(timestamps)
        counts = []
        event_types = []

        for i, ts in enumerate(timestamps):
            hour_multiplier = profile[ts.hour]
            weekend_multiplier = 0.6 if ts.dayofweek >= 5 else 1.0
            if zone_type in ["park", "market"]:
                weekend_multiplier = 1.4 if ts.dayofweek >= 5 else 1.0

            # Random noise
            noise = np.random.normal(1.0, 0.1)

            count = base_count * hour_multiplier * weekend_multiplier * noise

            # Random events (festival, protest, sports)
            event_type = "normal"
            if np.random.random() < 0.005:  # 0.5% chance per hour
                event_multiplier = np.random.uniform(2, 5)
                count *= event_multiplier
                event_type = np.random.choice(["festival", "protest", "sports", "concert"])

            count = max(0, int(count))
            counts.append(count)
            event_types.append(event_type)

        counts_array = np.array(counts)
        density = counts_array / area  # persons per sqm
        density = np.clip(density, 0, 10)

        zone_df = pd.DataFrame({
            "timestamp": timestamps,
            "zone_id": zone["zone_id"],
            "density": density.round(4),
            "count": counts_array,
            "zone_area_sqm": area,
            "source": "simulation",
            "latitude": zone["lat"],
            "longitude": zone["lon"],
            "event_type": event_types,
        })

        records.append(zone_df)

    df = pd.concat(records, ignore_index=True)
    df = df.sort_values(["timestamp", "zone_id"]).reset_index(drop=True)
    df.to_csv(output_path, index=False)

    logger.info(f"Crowd data — Shape: {df.shape}")
    logger.info(f"Crowd data — Zones: {df['zone_id'].nunique()}")
    logger.info(f"Crowd data — Count stats:\n{df['count'].describe().to_string()}")
    logger.success(f"Synthetic crowd data saved: {output_path}")
    return True


# ─────────────────────────────────────────────────────────────
# Main: Run all downloads
# ─────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="NeuroCity Dataset Downloader")
    parser.add_argument(
        "--dataset",
        choices=["traffic", "pollution", "crowd", "all"],
        default="all",
        help="Which dataset to download (default: all)",
    )
    args = parser.parse_args()

    logger.info("NeuroCity Dataset Downloader — Starting")
    logger.info(f"Downloading: {args.dataset}")

    # Ensure all directories exist before writing anything
    ensure_directories()

    results = {}

    if args.dataset in ("traffic", "all"):
        results["traffic_uci"] = download_traffic_uci()
        results["metr_la"] = download_metr_la()
        results["pems_bay"] = download_pems_bay()

    if args.dataset in ("pollution", "all"):
        results["pollution"] = generate_pollution_data()

    if args.dataset in ("crowd", "all"):
        results["crowd"] = generate_crowd_data()

    # Summary
    logger.info("=" * 50)
    logger.info("DOWNLOAD SUMMARY")
    logger.info("=" * 50)
    all_success = True
    for name, success in results.items():
        status = "SUCCESS" if success else "FAILED"
        if not success:
            all_success = False
        logger.info(f"  {name:20s}: {status}")

    if all_success:
        logger.success("All datasets ready. Proceed to Step 1.5 (preprocessing).")
    else:
        logger.error("Some datasets failed. Check errors above and retry.")
        sys.exit(1)


if __name__ == "__main__":
    main()