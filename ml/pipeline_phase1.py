"""
NeuroCity — Phase 1 Master Pipeline
======================================
Runs all Phase 1 steps in order:
  1. Download data
  2. Ingest data
  3. Clean data
  4. Engineer features

Usage:
    python ml/pipeline_phase1.py
    python ml/pipeline_phase1.py --skip-download  (if already downloaded)
"""

import sys
import subprocess
import argparse
from pathlib import Path
from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml.config import LOG_FORMAT, ensure_directories

logger.remove()
logger.add(sys.stdout, format=LOG_FORMAT, level="INFO", colorize=True)


def run_step(description: str, script_path: str, args: list = None) -> bool:
    """Run a Python script as a subprocess and return success status."""
    cmd = [sys.executable, script_path]
    if args:
        cmd.extend(args)

    logger.info(f"Running: {description}")
    logger.info(f"Command: {' '.join(cmd)}")

    result = subprocess.run(cmd, cwd=str(PROJECT_ROOT))

    if result.returncode == 0:
        logger.success(f"PASSED: {description}")
        return True
    else:
        logger.error(f"FAILED: {description} (exit code {result.returncode})")
        return False


def main():
    parser = argparse.ArgumentParser(description="NeuroCity Phase 1 Pipeline")
    parser.add_argument(
        "--skip-download",
        action="store_true",
        help="Skip download step if datasets already exist",
    )
    args = parser.parse_args()

    logger.info("=" * 60)
    logger.info("NEUROCITY PHASE 1 — FULL DATA PIPELINE")
    logger.info("=" * 60)

    ensure_directories()

    steps = []

    if not args.skip_download:
        steps.append((
            "Step 1: Download Datasets",
            "scripts/download_data.py",
            ["--dataset", "all"],
        ))

    steps.extend([
        (
            "Step 2: Ingest Datasets",
            "ml/data/ingestion/run_ingestion.py",
            ["--dataset", "all"],
        ),
        (
            "Step 3: Clean Datasets",
            "ml/data/cleaning/run_cleaning.py",
            ["--dataset", "all"],
        ),
        (
            "Step 4: Engineer Features",
            "ml/data/features/run_features.py",
            [],
        ),
    ])

    results = {}
    for name, script, script_args in steps:
        success = run_step(name, script, script_args)
        results[name] = success
        if not success:
            logger.error(f"Pipeline stopped at: {name}")
            logger.error("Fix the error above and re-run.")
            sys.exit(1)

    # Final summary
    logger.info("=" * 60)
    logger.info("PHASE 1 PIPELINE — COMPLETE")
    logger.info("=" * 60)
    for name, success in results.items():
        status = "PASSED" if success else "FAILED"
        logger.success(f"  {status}: {name}")

    logger.success("Phase 1 complete. All datasets ready for Phase 2.")
    logger.info("Next step: Reply with CONTINUE PHASE 2")


if __name__ == "__main__":
    main()