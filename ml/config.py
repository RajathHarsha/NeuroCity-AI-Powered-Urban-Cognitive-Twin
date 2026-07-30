"""
NeuroCity — Central Configuration File for ML Module
All data paths, download URLs, and constants are defined here.
Import this module in every Phase 1 script.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# ─────────────────────────────────────────────────────────────
# Load environment variables from F:\Project 1\.env
# ─────────────────────────────────────────────────────────────
# Path(__file__) = F:\Project 1\ml\config.py
# .parent       = F:\Project 1\ml
# .parent.parent = F:\Project 1  (project root)
PROJECT_ROOT = Path(__file__).parent.parent
load_dotenv(PROJECT_ROOT / ".env")

# ─────────────────────────────────────────────────────────────
# Directory Paths
# ─────────────────────────────────────────────────────────────
ML_DIR = PROJECT_ROOT / "ml"

DATA_DIR = ML_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
EXTERNAL_DIR = DATA_DIR / "external"
SCHEMAS_DIR = DATA_DIR / "schemas"

# Raw sub-directories
RAW_TRAFFIC_DIR = RAW_DIR / "traffic"
RAW_POLLUTION_DIR = RAW_DIR / "pollution"
RAW_CROWD_DIR = RAW_DIR / "crowd"
RAW_SATELLITE_DIR = RAW_DIR / "satellite"
RAW_OSM_DIR = RAW_DIR / "osm"
RAW_SUMO_DIR = RAW_DIR / "sumo"

# Processed sub-directories
PROCESSED_TRAFFIC_DIR = PROCESSED_DIR / "traffic"
PROCESSED_POLLUTION_DIR = PROCESSED_DIR / "pollution"
PROCESSED_CROWD_DIR = PROCESSED_DIR / "crowd"
PROCESSED_FEATURES_DIR = PROCESSED_DIR / "features"
PROCESSED_GRAPHS_DIR = PROCESSED_DIR / "graphs"

# External sub-directories
SUMO_MAPS_DIR = EXTERNAL_DIR / "sumo_maps"
SHAPEFILES_DIR = EXTERNAL_DIR / "shapefiles"

# Model output directories (used in Phase 3+)
MODELS_DIR = ML_DIR / "models"
BASELINE_MODELS_DIR = MODELS_DIR / "baseline"
GNN_MODELS_DIR = MODELS_DIR / "gnn"
RL_MODELS_DIR = MODELS_DIR / "rl"
LLM_MODELS_DIR = MODELS_DIR / "llm"

# Training and evaluation output
TRAINING_DIR = ML_DIR / "training"
EVALUATION_DIR = ML_DIR / "evaluation"
INFERENCE_DIR = ML_DIR / "inference"

# Schema files
TRAFFIC_SCHEMA_PATH = SCHEMAS_DIR / "traffic_schema.json"
POLLUTION_SCHEMA_PATH = SCHEMAS_DIR / "pollution_schema.json"
CROWD_SCHEMA_PATH = SCHEMAS_DIR / "crowd_schema.json"

# ─────────────────────────────────────────────────────────────
# Dataset Download URLs
# ─────────────────────────────────────────────────────────────

# Metro Interstate Traffic Volume Dataset (UCI ML Repository)
# Contains: date_time, holiday, temp, rain_1h, snow_1h, clouds_all,
#           weather_main, weather_description, traffic_volume
# Time range: 2012–2018, hourly readings on Interstate 94, Minnesota
TRAFFIC_UCI_URL = (
    "https://archive.ics.uci.edu/ml/machine-learning-databases/"
    "00492/Metro_Interstate_Traffic_Volume.csv.gz"
)
TRAFFIC_UCI_FILENAME = "metro_interstate_traffic_volume.csv.gz"

# METR-LA Dataset (Los Angeles traffic sensors)
# Used in: DCRNN, Graph WaveNet, ASTGCN papers
# Contains: 207 sensor stations, 5-minute intervals, March–June 2012
# We download the processed adjacency matrix + speed readings
METR_LA_URL = (
    "https://raw.githubusercontent.com/liyaguang/DCRNN/"
    "master/data/sensor_graph/distances_la_2012.csv"
)
METR_LA_FILENAME = "metr_la_distances.csv"

# PEMS-BAY Dataset (Bay Area traffic sensors)
# Contains: 325 sensors, 6 months, 5-minute intervals
PEMS_BAY_URL = (
    "https://raw.githubusercontent.com/liyaguang/DCRNN/"
    "master/data/sensor_graph/distances_bay_2017.csv"
)
PEMS_BAY_FILENAME = "pems_bay_distances.csv"

# OpenAQ Air Quality Data (we use their public CSV exports)
# We use a pre-processed sample from a public GitHub repository
OPENAQ_URL = (
    "https://raw.githubusercontent.com/openaq/openaq-api/"
    "develop/docs/assets/sample_measurements.json"
)

# We generate synthetic crowd data in this phase
# Real crowd datasets (UCF-CC-50) require academic registration
# We will use real YOLO-detected counts in Phase 7
SYNTHETIC_CROWD_STATIONS = 50
SYNTHETIC_CROWD_DAYS = 365

# ─────────────────────────────────────────────────────────────
# Dataset Column Definitions
# (what columns we expect after downloading)
# ─────────────────────────────────────────────────────────────

TRAFFIC_UCI_COLUMNS = [
    "date_time",
    "holiday",
    "temp",
    "rain_1h",
    "snow_1h",
    "clouds_all",
    "weather_main",
    "weather_description",
    "traffic_volume",
]

TRAFFIC_PROCESSED_COLUMNS = [
    "timestamp",
    "station_id",
    "flow",
    "occupancy",
    "speed",
    "temperature",
    "holiday",
    "weather_main",
    "hour",
    "day_of_week",
    "month",
    "is_weekend",
    "is_rush_hour",
]

POLLUTION_PROCESSED_COLUMNS = [
    "timestamp",
    "location_id",
    "city",
    "country",
    "pm25",
    "pm10",
    "no2",
    "co",
    "o3",
    "aqi",
    "latitude",
    "longitude",
    "hour",
    "day_of_week",
    "month",
]

CROWD_PROCESSED_COLUMNS = [
    "timestamp",
    "zone_id",
    "density",
    "count",
    "zone_area_sqm",
    "source",
    "latitude",
    "longitude",
    "event_type",
    "hour",
    "day_of_week",
    "month",
    "is_weekend",
]

# ─────────────────────────────────────────────────────────────
# Preprocessing Constants
# ─────────────────────────────────────────────────────────────

# Traffic
TRAFFIC_SPEED_MIN = 0.0        # km/h — readings below this are invalid
TRAFFIC_SPEED_MAX = 200.0      # km/h — readings above this are invalid
TRAFFIC_FLOW_MIN = 0           # vehicles — must be non-negative
TRAFFIC_OCCUPANCY_MIN = 0.0    # fraction — 0 to 1
TRAFFIC_OCCUPANCY_MAX = 1.0

# Pollution
POLLUTION_PM25_MIN = 0.0
POLLUTION_PM25_MAX = 999.0     # extreme upper bound (hazardous = 250+)
POLLUTION_AQI_MIN = 0
POLLUTION_AQI_MAX = 500

# Crowd
CROWD_DENSITY_MIN = 0.0
CROWD_DENSITY_MAX = 10.0       # persons per square meter (crush = 6+)
CROWD_COUNT_MIN = 0
CROWD_COUNT_MAX = 100000

# Missing value thresholds
MAX_MISSING_RATIO = 0.30       # Drop column if more than 30% values missing
MAX_ROW_MISSING = 0.50         # Drop row if more than 50% columns missing

# ─────────────────────────────────────────────────────────────
# Rush Hour Definition
# ─────────────────────────────────────────────────────────────
MORNING_RUSH_START = 7    # 7:00 AM
MORNING_RUSH_END = 10     # 10:00 AM
EVENING_RUSH_START = 17   # 5:00 PM
EVENING_RUSH_END = 20     # 8:00 PM

# ─────────────────────────────────────────────────────────────
# AQI Breakpoints (EPA Standard)
# ─────────────────────────────────────────────────────────────
AQI_BREAKPOINTS = {
    "Good": (0, 50),
    "Moderate": (51, 100),
    "UnhealthyForSensitiveGroups": (101, 150),
    "Unhealthy": (151, 200),
    "VeryUnhealthy": (201, 300),
    "Hazardous": (301, 500),
}

# ─────────────────────────────────────────────────────────────
# Logging Configuration
# ─────────────────────────────────────────────────────────────
LOG_LEVEL = "DEBUG"
LOG_FORMAT = (
    "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
    "<level>{level: <8}</level> | "
    "<cyan>{name}</cyan>:<cyan>{line}</cyan> | "
    "<level>{message}</level>"
)

# ─────────────────────────────────────────────────────────────
# MLflow Configuration
# ─────────────────────────────────────────────────────────────
MLFLOW_TRACKING_URI = os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000")
MLFLOW_EXPERIMENT_NAME = os.getenv("MLFLOW_EXPERIMENT_NAME", "neurocity")

# ─────────────────────────────────────────────────────────────
# Utility: Ensure all directories exist
# Call this at the top of any script that writes files
# ─────────────────────────────────────────────────────────────
def ensure_directories() -> None:
    """Create all required directories if they do not already exist."""
    dirs = [
        RAW_TRAFFIC_DIR,
        RAW_POLLUTION_DIR,
        RAW_CROWD_DIR,
        RAW_SATELLITE_DIR,
        RAW_OSM_DIR,
        RAW_SUMO_DIR,
        PROCESSED_TRAFFIC_DIR,
        PROCESSED_POLLUTION_DIR,
        PROCESSED_CROWD_DIR,
        PROCESSED_FEATURES_DIR,
        PROCESSED_GRAPHS_DIR,
        SUMO_MAPS_DIR,
        SHAPEFILES_DIR,
        BASELINE_MODELS_DIR,
        GNN_MODELS_DIR,
        RL_MODELS_DIR,
        LLM_MODELS_DIR,
        TRAINING_DIR,
        EVALUATION_DIR,
        INFERENCE_DIR,
    ]
    for d in dirs:
        d.mkdir(parents=True, exist_ok=True)


if __name__ == "__main__":
    # Test: print all configured paths
    print("=" * 60)
    print("NeuroCity ML Configuration")
    print("=" * 60)
    print(f"PROJECT_ROOT : {PROJECT_ROOT}")
    print(f"DATA_DIR     : {DATA_DIR}")
    print(f"RAW_DIR      : {RAW_DIR}")
    print(f"PROCESSED_DIR: {PROCESSED_DIR}")
    print(f"MODELS_DIR   : {MODELS_DIR}")
    print()
    print("Ensuring all directories exist...")
    ensure_directories()
    print("All directories ready.")
    print()
    print("Checking .env connection:")
    print(f"MLFLOW_TRACKING_URI: {MLFLOW_TRACKING_URI}")