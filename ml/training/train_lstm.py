"""
NeuroCity — Train LSTM
========================
Usage:
    cd "F:\Project 1"
    python ml/training/train_lstm.py

Note: LSTM trains on CPU by default on Windows.
If you have CUDA GPU, it will use it automatically.
CPU training takes approximately 5-15 minutes.
"""

import sys
from pathlib import Path
from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml.config import LOG_FORMAT, ensure_directories
from ml.training.data_loader import load_data_for_linear  # scaled data for LSTM
from ml.models.baseline.lstm_model import LSTMModel
from ml.utils.plots import (
    save_actual_vs_predicted,
    save_residuals_plot,
    save_predictions_over_time,
)
from ml.utils.mlflow_utils import (
    start_mlflow_run,
    log_metrics_to_mlflow,
    log_params_to_mlflow,
    check_mlflow_connection,
)

import mlflow

logger.remove()
logger.add(sys.stdout, format=LOG_FORMAT, level="INFO", colorize=True)


def train() -> None:
    logger.info("=" * 60)
    logger.info("PHASE 3 — MODEL 4: LSTM Baseline")
    logger.info("=" * 60)

    ensure_directories()

    # 1. Load scaled data (LSTM requires scaling)
    logger.info("Step 1/5: Loading scaled data for LSTM...")
    X_train, X_val, X_test, y_train, y_val, y_test, meta = load_data_for_linear()

    n_features = X_train.shape[1]
    logger.info(f"Input features per timestep: {n_features}")
    logger.info("LSTM will use sequences of 24 hours to predict hour 25")

    # 2. Train
    logger.info("Step 2/5: Training LSTM (may take 5-15 min on CPU)...")
    model = LSTMModel(
        input_size=n_features,
        hidden_size=128,
        hidden_size_2=64,
        dropout=0.2,
        learning_rate=0.001,
        batch_size=256,
        max_epochs=50,
        patience=10,
        seq_length=24,
    )
    model.fit(
        X_train, y_train,
        X_val, y_val,
        feature_columns=meta["feature_columns"],
    )

    # 3. Evaluate
    logger.info("Step 3/5: Evaluating on test set...")
    test_metrics, y_pred_test, y_test_aligned = model.evaluate(X_test, y_test)

    # 4. Plots
    logger.info("Step 4/5: Generating evaluation plots...")
    import pandas as pd
    ts_test = meta["timestamps_test"]
    # Align timestamps with LSTM output (first seq_length rows dropped)
    ts_test_aligned = ts_test.iloc[24:] if hasattr(ts_test, "iloc") else ts_test[24:]

    save_actual_vs_predicted(y_test_aligned, y_pred_test, "LSTM")
    save_residuals_plot(y_test_aligned, y_pred_test, "LSTM")
    save_predictions_over_time(
        ts_test_aligned, y_test_aligned, y_pred_test, "LSTM"
    )

    # 5. Save
    logger.info("Step 5/5: Saving model and metrics...")
    model.save()
    model.save_metrics()

    # 6. MLflow
    mlflow_available = check_mlflow_connection()
    if mlflow_available:
        params = {
            "model_type": "LSTM",
            "seq_length": 24,
            "hidden_size": 128,
            "hidden_size_2": 64,
            "dropout": 0.2,
            "learning_rate": 0.001,
            "best_epoch": model.best_epoch,
            "n_features": meta["n_features"],
            "n_train": meta["n_train"],
        }
        try:
            with start_mlflow_run(
                "lstm_baseline",
                tags={"model_type": "deep_learning"},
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

    # Summary
    logger.info("=" * 60)
    logger.info("LSTM TRAINING COMPLETE")
    logger.info("=" * 60)
    logger.success(f"  Best Epoch : {model.best_epoch}")
    logger.success(f"  Train MAE  : {model.train_metrics['mae']:.2f}")
    logger.success(f"  Val   MAE  : {model.val_metrics['mae']:.2f}")
    logger.success(f"  Test  MAE  : {test_metrics['mae']:.2f}")
    logger.success(f"  Test  RMSE : {test_metrics['rmse']:.2f}")
    logger.success(f"  Test  MAPE : {test_metrics['mape']:.2f}%")
    logger.success(f"  Test  R²   : {test_metrics['r2']:.4f}")


if __name__ == "__main__":
    train()