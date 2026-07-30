"""
NeuroCity — Run All Cleaners
================================
Orchestrates all three data cleaners in sequence.

Usage:
    python ml/data/cleaning/run_cleaning.py
    python ml/data/cleaning/run_cleaning.py --dataset traffic
    python ml/data/cleaning/run_cleaning.py --dataset pollution
    python ml/data/cleaning/run_cleaning.py --dataset crowd
    python ml/data/cleaning/run_cleaning.py --dataset all
"""

import sys
import argparse
from pathlib import Path
from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml.config import LOG_FORMAT, ensure_directories
from ml.data.cleaning.traffic_cleaner import TrafficCleaner
from ml.data.cleaning.pollution_cleaner import PollutionCleaner
from ml.data.cleaning.crowd_cleaner import CrowdCleaner

logger.remove()
logger.add(sys.stdout, format=LOG_FORMAT, level="DEBUG", colorize=True)
logger.add(
    PROJECT_ROOT / "ml" / "data" / "cleaning.log",
    format=LOG_FORMAT,
    level="DEBUG",
    rotation="10 MB",
)


def main():
    parser = argparse.ArgumentParser(description="NeuroCity Data Cleaning")
    parser.add_argument(
        "--dataset",
        choices=["traffic", "pollution", "crowd", "all"],
        default="all",
    )
    args = parser.parse_args()

    logger.info("NeuroCity Cleaning Pipeline — Starting")
    ensure_directories()

    all_results = {}

    if args.dataset in ("traffic", "all"):
        try:
            cleaner = TrafficCleaner()
            df = cleaner.clean()
            all_results["traffic"] = {
                "status": "success",
                "shape": df.shape,
                "report": cleaner.cleaning_report,
            }
        except Exception as e:
            logger.error(f"Traffic cleaning failed: {e}")
            all_results["traffic"] = {"status": "failed", "error": str(e)}

    if args.dataset in ("pollution", "all"):
        try:
            cleaner = PollutionCleaner()
            df = cleaner.clean()
            all_results["pollution"] = {
                "status": "success",
                "shape": df.shape,
                "report": cleaner.cleaning_report,
            }
        except Exception as e:
            logger.error(f"Pollution cleaning failed: {e}")
            all_results["pollution"] = {"status": "failed", "error": str(e)}

    if args.dataset in ("crowd", "all"):
        try:
            cleaner = CrowdCleaner()
            df = cleaner.clean()
            all_results["crowd"] = {
                "status": "success",
                "shape": df.shape,
                "report": cleaner.cleaning_report,
            }
        except Exception as e:
            logger.error(f"Crowd cleaning failed: {e}")
            all_results["crowd"] = {"status": "failed", "error": str(e)}

    # Print summary
    logger.info("=" * 55)
    logger.info("CLEANING SUMMARY")
    logger.info("=" * 55)
    all_ok = True
    for name, result in all_results.items():
        if result["status"] == "success":
            report = result.get("report", {})
            logger.success(
                f"  {name:12s}: OK — shape {result['shape']} | "
                f"removed {report.get('removal_pct', 0)}%"
            )
        else:
            logger.error(f"  {name:12s}: FAILED — {result.get('error', '')}")
            all_ok = False

    if all_ok:
        logger.success("All datasets cleaned. Proceed to Step 1.7 (feature engineering).")
    else:
        logger.error("Some cleaners failed.")
        sys.exit(1)


if __name__ == "__main__":
    main()