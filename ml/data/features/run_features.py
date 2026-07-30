"""
NeuroCity — Run Feature Engineering
Usage: python ml/data/features/run_features.py
"""

import sys
from pathlib import Path
from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml.config import LOG_FORMAT, ensure_directories
from ml.data.features.feature_engineer import FeatureEngineer

logger.remove()
logger.add(sys.stdout, format=LOG_FORMAT, level="DEBUG", colorize=True)


def main():
    logger.info("NeuroCity Feature Engineering — Starting")
    ensure_directories()

    try:
        engineer = FeatureEngineer()
        df = engineer.build()

        logger.info("=" * 55)
        logger.info("FEATURE ENGINEERING SUMMARY")
        logger.info("=" * 55)
        logger.success(f"Shape          : {df.shape}")
        logger.success(f"Features       : {len(engineer.feature_columns)}")
        logger.success(f"Date range     : {df['timestamp'].min()} → {df['timestamp'].max()}")
        logger.success(f"Missing values : {df.isnull().sum().sum()}")
        logger.success("Proceed to Phase 3: ML Baseline Models")

    except FileNotFoundError as e:
        logger.error(f"File not found: {e}")
        logger.error("Make sure you ran:")
        logger.error("  1. python scripts/download_data.py --dataset all")
        logger.error("  2. python ml/data/ingestion/run_ingestion.py --dataset all")
        logger.error("  3. python ml/data/cleaning/run_cleaning.py --dataset all")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Feature engineering failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()