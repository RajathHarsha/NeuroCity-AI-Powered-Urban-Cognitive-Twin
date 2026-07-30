"""
NeuroCity — Phase 3 Master Pipeline
======================================
Trains all 4 baseline models in sequence and generates comparison report.

Usage:
    cd "F:\Project 1"
    python ml/pipeline_phase3.py

    # Skip specific models:
    python ml/pipeline_phase3.py --skip-lstm
    python ml/pipeline_phase3.py --only xgboost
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


def run_script(name: str, script_path: str) -> bool:
    """Run a Python script as subprocess. Returns True on success."""
    cmd = [sys.executable, script_path]
    logger.info(f"Running: {name}")
    logger.info(f"Command: {' '.join(cmd)}")

    result = subprocess.run(cmd, cwd=str(PROJECT_ROOT))

    if result.returncode == 0:
        logger.success(f"PASSED: {name}")
        return True
    else:
        logger.error(f"FAILED: {name} (exit code {result.returncode})")
        return False


def main():
    parser = argparse.ArgumentParser(description="NeuroCity Phase 3 Pipeline")
    parser.add_argument("--skip-linear", action="store_true")
    parser.add_argument("--skip-rf", action="store_true")
    parser.add_argument("--skip-xgboost", action="store_true")
    parser.add_argument("--skip-lstm", action="store_true")
    parser.add_argument("--only", type=str, choices=["linear", "rf", "xgboost", "lstm"],
                        help="Train only one model")
    args = parser.parse_args()

    logger.info("=" * 60)
    logger.info("NEUROCITY PHASE 3 — FULL BASELINE PIPELINE")
    logger.info("=" * 60)

    ensure_directories()

    steps = []

    if not args.only or args.only == "linear":
        if not args.skip_linear:
            steps.append(("Linear Regression", "ml/training/train_linear.py"))

    if not args.only or args.only == "rf":
        if not args.skip_rf:
            steps.append(("Random Forest", "ml/training/train_random_forest.py"))

    if not args.only or args.only == "xgboost":
        if not args.skip_xgboost:
            steps.append(("XGBoost", "ml/training/train_xgboost.py"))

    if not args.only or args.only == "lstm":
        if not args.skip_lstm:
            steps.append(("LSTM", "ml/training/train_lstm.py"))

    steps.append(("Model Comparison", "ml/evaluation/evaluate_all_models.py"))

    results = {}
    for name, script in steps:
        success = run_script(name, script)
        results[name] = success
        if not success and name != "Model Comparison":
            logger.warning(f"Continuing despite failure in: {name}")

    # Summary
    logger.info("=" * 60)
    logger.info("PHASE 3 PIPELINE COMPLETE")
    logger.info("=" * 60)
    for name, success in results.items():
        status = "PASSED" if success else "FAILED"
        logger.info(f"  {status}: {name}")

    passed = sum(results.values())
    total = len(results)
    logger.info(f"\n{passed}/{total} steps completed successfully")

    if passed == total:
        logger.success("All Phase 3 models trained. Proceed to Phase 4 (FastAPI Backend).")
    else:
        logger.warning("Some steps failed — check errors above before proceeding.")


if __name__ == "__main__":
    main()