"""
NeuroCity — Train Linear Regression
====================================
Trains the Ridge Regression baseline model.

Usage:
    cd "F:\Project 1"
    python ml/training/train_linear.py

Output:
    ml/models/baseline/linear_regression_model.pkl
    ml/models/baseline/linear_regression_metrics.json
    ml/models/baseline/feature_scaler.pkl
    ml/evaluation/linear_regression_ridge_actual_vs_predicted.png
    ml/evaluation/linear_regression_ridge_residuals.png
    ml/evaluation/linear_regression_ridge_feature_importance.png
    ml/evaluation/linear_regression_ridge_over_time.png
"""
import sys
import json
from pathlib import Path
from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml.config import LOG_FORMAT, ensure_directories, BASELINE_MODELS_DIR
from ml.training.data_loader import load_data_for_linear
from ml.models.baseline.linear_regression import LinearRegressionModel
from ml.utils.plots import (
    save_actual_vs_predicted,
    save_residuals_plot,
    save_feature_importance_plot,
    save_predictions_over_time,
)
from ml.utils.mlflow_utils import (
    start_mlflow_run,
    log_metrics_to_mlflow,
    log_params_to_mlflow,
    check_mlflow_connection,
)

logger.remove()
logger.add(sys.stdout, format=LOG_FORMAT, level="INFO", colorize=True)


def train() -> None:
    """Main training function for Linear Regression baseline."""
    logger.info("=" * 60)
    logger.info("PHASE 3 — MODEL 1: Linear Regression (Ridge) Baseline")
    logger.info("=" * 60)

    ensure_directories()

    # ── 1. Load data ──────────────────────────────────────────
    logger.info("Step 1/5: Loading data...")
    X_train, X_val, X_test, y_train, y_val, y_test, meta = load_data_for_linear()

    logger.info(f"Features: {meta['n_features']} | Target: {meta['target_column']}")
    logger.info(f"Train samples: {meta['n_train']:,}")
    logger.info(f"Val samples: {meta['n_val']:,}")
    logger.info(f"Test samples: {meta['n_test']:,}")

    # ── 2. Train model ────────────────────────────────────────
    logger.info("Step 2/5: Training Ridge Regression...")
    model = LinearRegressionModel(alpha=1.0)
    model.fit(
        X_train, y_train,
        X_val, y_val,
        feature_columns=meta["feature_columns"],
    )

    # ── 3. Evaluate on test set ───────────────────────────────
    logger.info("Step 3/5: Evaluating on test set...")
    test_metrics, y_pred_test = model.evaluate(X_test, y_test)

    # ── 4. Generate plots ─────────────────────────────────────
    logger.info("Step 4/5: Generating evaluation plots...")
    ts_test = meta["timestamps_test"]

    save_actual_vs_predicted(y_test, y_pred_test, "Linear_Regression_Ridge")
    save_residuals_plot(y_test, y_pred_test, "Linear_Regression_Ridge")
    save_predictions_over_time(ts_test, y_test, y_pred_test, "Linear_Regression_Ridge")

    # Feature importance from absolute coefficient values
    top_coefs = model.get_top_coefficients(20)
    if top_coefs:
        import numpy as np
        feat_names = list(top_coefs.keys())
        feat_vals = [abs(v) for v in top_coefs.values()]
        save_feature_importance_plot(feat_names, feat_vals, "Linear_Regression_Ridge", top_n=20)

    # ── 5. Save model and metrics ─────────────────────────────
    logger.info("Step 5/5: Saving model and metrics...")
    model.save()
    model.save_metrics()

    # ── 6. Log to MLflow if available ────────────────────────
    mlflow_available = check_mlflow_connection()
    if mlflow_available:
        params = {
            "model_type": "Ridge Regression",
            "alpha": 1.0,
            "n_features": meta["n_features"],
            "n_train": meta["n_train"],
            "n_val": meta["n_val"],
            "n_test": meta["n_test"],
            "scale_features": True,
        }
        try:
            with start_mlflow_run(
                "linear_regression_ridge",
                tags={"model_type": "linear", "phase": "3_baseline"},
            ):
                log_params_to_mlflow(params)
                log_metrics_to_mlflow(
                    {f"train_{k}": v for k, v in model.train_metrics.items()}
                )
                log_metrics_to_mlflow(
                    {f"val_{k}": v for k, v in model.val_metrics.items()}
                )
                log_metrics_to_mlflow(
                    {f"test_{k}": v for k, v in test_metrics.items()}
                )
        except Exception as e:
            logger.warning(f"MLflow logging failed (non-critical): {e}")

    # ── Summary ───────────────────────────────────────────────
    logger.info("=" * 60)
    logger.info("LINEAR REGRESSION TRAINING COMPLETE")
    logger.info("=" * 60)
    logger.success(f"Train MAE : {model.train_metrics['mae']:.2f} vehicles/hr")
    logger.success(f"Val   MAE : {model.val_metrics['mae']:.2f} vehicles/hr")
    logger.success(f"Test  MAE : {test_metrics['mae']:.2f} vehicles/hr")
    logger.success(f"Test  RMSE: {test_metrics['rmse']:.2f}")
    logger.success(f"Test  MAPE: {test_metrics['mape']:.2f}%")
    logger.success(f"Test  R²  : {test_metrics['r2']:.4f}")
    logger.info("=" * 60)
    logger.info("Files saved:")
    logger.info(f"  Model: {BASELINE_MODELS_DIR / 'linear_regression_model.pkl'}")
    logger.info(f"  Metrics: {BASELINE_MODELS_DIR / 'linear_regression_metrics.json'}")
    logger.info("=" * 60)


if __name__ == "__main__":
    train()