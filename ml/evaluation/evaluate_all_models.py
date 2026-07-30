"""
NeuroCity — Phase 3 Model Comparison Report
=============================================
Loads all 4 trained models and compares them on the same test set.

Output:
    ml/evaluation/phase3_comparison_report.json
    ml/evaluation/phase3_model_comparison.png

Usage:
    cd "F:\Project 1"
    python ml/evaluation/evaluate_all_models.py
"""

import sys
import json
from pathlib import Path
from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml.config import LOG_FORMAT, EVALUATION_DIR, BASELINE_MODELS_DIR, ensure_directories
from ml.training.data_loader import load_data_for_trees, load_data_for_linear
from ml.utils.metrics import compute_regression_metrics, compare_models

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

logger.remove()
logger.add(sys.stdout, format=LOG_FORMAT, level="INFO", colorize=True)


def load_all_models():
    """Load all 4 trained models. Skip any that haven't been trained yet."""
    models = {}

    # Linear Regression
    try:
        from ml.models.baseline.linear_regression import LinearRegressionModel
        lr_model = LinearRegressionModel.load()
        models["linear_regression"] = lr_model
        logger.success("Linear Regression: loaded")
    except FileNotFoundError:
        logger.warning("Linear Regression: not trained yet — skipping")

    # Random Forest
    try:
        from ml.models.baseline.random_forest import RandomForestModel
        rf_model = RandomForestModel.load()
        models["random_forest"] = rf_model
        logger.success("Random Forest: loaded")
    except FileNotFoundError:
        logger.warning("Random Forest: not trained yet — skipping")

    # XGBoost
    try:
        from ml.models.baseline.xgboost_model import XGBoostModel
        xgb_model = XGBoostModel.load()
        models["xgboost"] = xgb_model
        logger.success("XGBoost: loaded")
    except FileNotFoundError:
        logger.warning("XGBoost: not trained yet — skipping")

    # LSTM
    try:
        import torch
        from ml.models.baseline.lstm_model import LSTMModel
        lstm_model = LSTMModel.load()
        models["lstm"] = lstm_model
        logger.success("LSTM: loaded")
    except FileNotFoundError:
        logger.warning("LSTM: not trained yet — skipping")

    return models


def run_comparison():
    """Load all models, evaluate on test set, produce comparison report."""
    logger.info("=" * 60)
    logger.info("PHASE 3 — MODEL COMPARISON REPORT")
    logger.info("=" * 60)

    ensure_directories()

    if not any(BASELINE_MODELS_DIR.glob("*.pkl")) and \
       not any(BASELINE_MODELS_DIR.glob("*.pt")):
        logger.error(
            "No trained models found. Train models first:\n"
            "  python ml/training/train_linear.py\n"
            "  python ml/training/train_random_forest.py\n"
            "  python ml/training/train_xgboost.py\n"
            "  python ml/training/train_lstm.py"
        )
        return

    models = load_all_models()

    if not models:
        logger.error("No models could be loaded. Train at least one model first.")
        return

    # Load test data — scaled (for linear/LSTM) and unscaled (for trees)
    logger.info("Loading test data...")

    # We use the unscaled version and load scaled separately
    # Tree models: unscaled
    X_train_u, X_val_u, X_test_u, y_train_u, y_val_u, y_test_u, meta_u = (
        load_data_for_trees()
    )
    # Linear/LSTM models: scaled
    X_train_s, X_val_s, X_test_s, y_train_s, y_val_s, y_test_s, meta_s = (
        load_data_for_linear()
    )

    all_results = {}

    for model_name, model in models.items():
        logger.info(f"Evaluating: {model_name}")

        # Choose correct scaling
        if model_name in ("linear_regression", "lstm"):
            X_test = X_test_s
            y_test = y_test_s
        else:
            X_test = X_test_u
            y_test = y_test_u

        try:
            if model_name == "lstm":
                test_metrics, y_pred, y_test_aligned = model.evaluate(X_test, y_test)
                all_results[model_name] = test_metrics
            else:
                test_metrics, y_pred = model.evaluate(X_test, y_test)
                all_results[model_name] = test_metrics
        except Exception as e:
            logger.error(f"Evaluation failed for {model_name}: {e}")
            continue

    # Comparison table
    logger.info("\n")
    comparison_df = compare_models(all_results)
    print("\n" + "=" * 60)
    print("PHASE 3 MODEL COMPARISON — TEST SET RESULTS")
    print("=" * 60)
    print(comparison_df.to_string())
    print("=" * 60)

    # Save comparison report JSON
    report = {
        "phase": "3_baseline",
        "target": "traffic_flow_vehicles_per_hour",
        "test_split": "last 15% of timeline",
        "models": all_results,
        "best_model_by_mae": min(all_results, key=lambda k: all_results[k].get("mae", float("inf"))),
        "comparison_table": comparison_df.to_dict(),
    }

    report_path = EVALUATION_DIR / "phase3_comparison_report.json"
    EVALUATION_DIR.mkdir(parents=True, exist_ok=True)
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2, default=str)
    logger.success(f"Comparison report saved: {report_path}")

    # Comparison bar chart
    _save_comparison_chart(all_results)

    logger.info("=" * 60)
    logger.success(f"Best model (lowest MAE): {report['best_model_by_mae']}")
    logger.info("=" * 60)


def _save_comparison_chart(results: dict):
    """Save a bar chart comparing MAE and R² across all models."""
    if not results:
        return

    model_names = list(results.keys())
    maes = [results[m].get("mae", 0) for m in model_names]
    r2s = [results[m].get("r2", 0) for m in model_names]

    fig, axes = plt.subplots(1, 2, figsize=(14, 5), dpi=120)

    # MAE comparison (lower is better)
    colors = ["#4C72B0", "#55A868", "#C44E52", "#8172B2"]
    bars1 = axes[0].bar(model_names, maes, color=colors[:len(model_names)], alpha=0.8)
    axes[0].set_ylabel("MAE (vehicles/hour)", fontsize=12)
    axes[0].set_title("Test MAE — Lower is Better", fontsize=13, fontweight="bold")
    axes[0].set_xlabel("Model", fontsize=11)
    for bar, val in zip(bars1, maes):
        axes[0].text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 1,
            f"{val:.1f}",
            ha="center", va="bottom", fontsize=10, fontweight="bold",
        )

    # R² comparison (higher is better)
    bars2 = axes[1].bar(model_names, r2s, color=colors[:len(model_names)], alpha=0.8)
    axes[1].set_ylabel("R² Score", fontsize=12)
    axes[1].set_title("Test R² — Higher is Better", fontsize=13, fontweight="bold")
    axes[1].set_xlabel("Model", fontsize=11)
    axes[1].set_ylim(0, 1.05)
    for bar, val in zip(bars2, r2s):
        axes[1].text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.01,
            f"{val:.3f}",
            ha="center", va="bottom", fontsize=10, fontweight="bold",
        )

    plt.suptitle("NeuroCity Phase 3 — Baseline Model Comparison", fontsize=14, fontweight="bold")
    plt.tight_layout()

    chart_path = EVALUATION_DIR / "phase3_model_comparison.png"
    fig.savefig(chart_path, bbox_inches="tight")
    plt.close(fig)
    logger.success(f"Comparison chart saved: {chart_path}")


if __name__ == "__main__":
    run_comparison()