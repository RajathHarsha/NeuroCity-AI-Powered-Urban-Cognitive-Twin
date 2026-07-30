"""
NeuroCity — Run All Ingestors
================================
Orchestrates all three data ingestors in order.

Usage:
    python ml/data/ingestion/run_ingestion.py
    python ml/data/ingestion/run_ingestion.py --dataset traffic
    python ml/data/ingestion/run_ingestion.py --dataset pollution
    python ml/data/ingestion/run_ingestion.py --dataset crowd
    python ml/data/ingestion/run_ingestion.py --dataset all
"""

import sys
import argparse
from pathlib import Path
from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml.config import LOG_FORMAT, ensure_directories
from ml.data.ingestion.traffic_ingestor import (
    MetroTrafficIngestor,
    MetrLAIngestor,
    PemsBayIngestor,
)
from ml.data.ingestion.pollution_ingestor import PollutionIngestor
from ml.data.ingestion.crowd_ingestor import CrowdIngestor

logger.remove()
logger.add(sys.stdout, format=LOG_FORMAT, level="DEBUG", colorize=True)
logger.add(
    PROJECT_ROOT / "ml" / "data" / "ingestion.log",
    format=LOG_FORMAT,
    level="DEBUG",
    rotation="10 MB",
)


def run_traffic_ingestion() -> dict:
    results = {}
    try:
        metro = MetroTrafficIngestor()
        df = metro.ingest()
        results["metro_traffic"] = {"status": "success", "shape": df.shape}
    except Exception as e:
        logger.error(f"Metro traffic ingestion failed: {e}")
        results["metro_traffic"] = {"status": "failed", "error": str(e)}

    try:
        metr = MetrLAIngestor()
        df = metr.ingest()
        results["metr_la"] = {"status": "success", "shape": df.shape}
    except Exception as e:
        logger.error(f"METR-LA ingestion failed: {e}")
        results["metr_la"] = {"status": "failed", "error": str(e)}

    try:
        pems = PemsBayIngestor()
        df = pems.ingest()
        results["pems_bay"] = {"status": "success", "shape": df.shape}
    except Exception as e:
        logger.error(f"PEMS-BAY ingestion failed: {e}")
        results["pems_bay"] = {"status": "failed", "error": str(e)}

    return results


def run_pollution_ingestion() -> dict:
    results = {}
    try:
        ingestor = PollutionIngestor()
        df = ingestor.ingest()
        results["pollution"] = {"status": "success", "shape": df.shape}
    except Exception as e:
        logger.error(f"Pollution ingestion failed: {e}")
        results["pollution"] = {"status": "failed", "error": str(e)}
    return results


def run_crowd_ingestion() -> dict:
    results = {}
    try:
        ingestor = CrowdIngestor()
        df = ingestor.ingest()
        results["crowd"] = {"status": "success", "shape": df.shape}
    except Exception as e:
        logger.error(f"Crowd ingestion failed: {e}")
        results["crowd"] = {"status": "failed", "error": str(e)}
    return results


def print_summary(all_results: dict) -> None:
    logger.info("=" * 55)
    logger.info("INGESTION SUMMARY")
    logger.info("=" * 55)
    all_ok = True
    for name, result in all_results.items():
        if result["status"] == "success":
            logger.success(f"  {name:25s}: OK — shape {result['shape']}")
        else:
            logger.error(f"  {name:25s}: FAILED — {result.get('error', '')}")
            all_ok = False

    if all_ok:
        logger.success("All datasets ingested. Proceed to Step 1.6 (cleaning).")
    else:
        logger.error("Some ingestions failed. Fix errors and re-run.")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="NeuroCity Data Ingestion")
    parser.add_argument(
        "--dataset",
        choices=["traffic", "pollution", "crowd", "all"],
        default="all",
    )
    args = parser.parse_args()

    logger.info("NeuroCity Ingestion Pipeline — Starting")
    ensure_directories()

    all_results = {}

    if args.dataset in ("traffic", "all"):
        all_results.update(run_traffic_ingestion())

    if args.dataset in ("pollution", "all"):
        all_results.update(run_pollution_ingestion())

    if args.dataset in ("crowd", "all"):
        all_results.update(run_crowd_ingestion())

    print_summary(all_results)


if __name__ == "__main__":
    main()