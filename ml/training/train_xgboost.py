"""
NeuroCity — Train XGBoost
============================
Usage:
    cd "F:\Project 1"
    python ml/training/train_xgboost.py
"""

import sys
from pathlib import Path
from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml.config import LOG_FORMAT, ensure_directories
from ml.training.data_loader import load_data_for_trees
from ml.models.baseline.xgboost_model import XGBoostModel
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

import numpy as np
import mlflow
import mlflow.xgboost

logger.remove()
logger.add(sys.stdout, format=LOG_FORMAT, level="INFO", colorize=True)


def train() -> None:
    logger.info("=" * 60)
    logger.info("PHASE 3 — MODEL 3: XGBoost Baseline")
    logger.info("=" * 60)

    ensure_directories()

    # 1. Load
    logger.info("Step 1/5: Loading data...")
    X_train, X_val, X_test, y_train, y_val, y_test, meta = load_data_for_trees()

    # 2. Train
    logger.info("Step 2/5: Training XGBoost with early stopping...")
    model = XGBoostModel(
        n_estimators=1000,
        learning_rate=0.05,
        max_depth=6,
        subsample=0.8,
        colsample_bytree=0.8,
        early_stopping_rounds=50,
        random_state=42,
    )
    model.fit(
        X_train, y_train,
        X_val, y_val,
        feature_columns=meta["feature_columns"],
    )

    # 3. Evaluate
    logger.info("Step 3/5: Evaluating on test set...")
    test_metrics, y_pred_test = model.evaluate(X_test, y_test)

    # 4. Plots
    logger.info("Step 4/5: Generating evaluation plots...")
    ts_test = meta["timestamps_test"]
    save_actual_vs_predicted(y_test, y_pred_test, "XGBoost")
    save_residuals_plot(y_test, y_pred_test, "XGBoost")
    save_predictions_over_time(ts_test, y_test, y_pred_test, "XGBoost")

    feature_importances = model.get_feature_importances()
    if feature_importances:
        feat_names = list(feature_importances.keys())
        feat_vals = np.array(list(feature_importances.values()))
        save_feature_importance_plot(feat_names, feat_vals, "XGBoost", top_n=20)

    # 5. Save
    logger.info("Step 5/5: Saving model and metrics...")
    model.save()
    model.save_metrics()

    # 6. MLflow
    mlflow_available = check_mlflow_connection()
    if mlflow_available:
        params = {
            "model_type": "XGBoost",
            "n_estimators": 1000,
            "learning_rate": 0.05,
            "max_depth": 6,
            "best_iteration": model.best_iteration,
            "n_features": meta["n_features"],
            "n_train": meta["n_train"],
        }
        try:
            with start_mlflow_run(
                "xgboost",
                tags={"model_type": "gradient_boosting"},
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
                mlflow.xgboost.log_model(model.model, "xgboost_model")
        except Exception as e:
            logger.warning(f"MLflow logging failed (non-critical): {e}")

    # Summary
    logger.info("=" * 60)
    logger.info("XGBOOST TRAINING COMPLETE")
    logger.info("=" * 60)
    logger.success(f"  Best Iteration : {model.best_iteration}")
    logger.success(f"  Train MAE : {model.train_metrics['mae']:.2f}")
    logger.success(f"  Val   MAE : {model.val_metrics['mae']:.2f}")
    logger.success(f"  Test  MAE : {test_metrics['mae']:.2f}")
    logger.success(f"  Test  RMSE: {test_metrics['rmse']:.2f}")
    logger.success(f"  Test  MAPE: {test_metrics['mape']:.2f}%")
    logger.success(f"  Test  R²  : {test_metrics['r2']:.4f}")


if __name__ == "__main__":
    train()