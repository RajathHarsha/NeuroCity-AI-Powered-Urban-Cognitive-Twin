"""
NeuroCity — Plotting Utilities
==============================
Generates evaluation plots for all Phase 3 models.
All plots saved to ml/evaluation/ as PNG.
Does NOT display plots interactively (uses matplotlib Agg backend).
Compatible with Windows headless environments.

Plots generated per model:
    1. Actual vs Predicted scatter plot
    2. Residuals distribution histogram
    3. Prediction error over time
    4. Feature importance bar chart (where applicable)
"""
import sys
from pathlib import Path
from typing import Optional, List

import numpy as np
import pandas as pd

# Use non-interactive backend FIRST before importing pyplot
import matplotlib
matplotlib.use("Agg")  # must be before any pyplot import

import matplotlib.pyplot as plt
import seaborn as sns
from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml.config import EVALUATION_DIR

# Style
sns.set_theme(style="whitegrid", palette="muted")
FIGURE_DPI = 120
FIGURE_SIZE = (10, 6)


def save_actual_vs_predicted(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    model_name: str,
    units: str = "vehicles/hour",
    max_points: int = 2000,
) -> Path:
    """
    Scatter plot of actual vs predicted values.
    Points should lie along the diagonal y=x for a good model.
    """
    y_true = np.array(y_true).flatten()
    y_pred = np.array(y_pred).flatten()

    # Subsample for large datasets
    if len(y_true) > max_points:
        idx = np.random.choice(len(y_true), max_points, replace=False)
        y_true = y_true[idx]
        y_pred = y_pred[idx]

    fig, ax = plt.subplots(figsize=FIGURE_SIZE, dpi=FIGURE_DPI)
    ax.scatter(y_true, y_pred, alpha=0.3, s=10, color="#4C72B0", label="Predictions")

    # Perfect prediction line
    min_val = min(y_true.min(), y_pred.min())
    max_val = max(y_true.max(), y_pred.max())
    ax.plot([min_val, max_val], [min_val, max_val], "r--", linewidth=2, label="Perfect")

    ax.set_xlabel(f"Actual ({units})", fontsize=12)
    ax.set_ylabel(f"Predicted ({units})", fontsize=12)
    ax.set_title(f"{model_name} — Actual vs Predicted", fontsize=14, fontweight="bold")
    ax.legend()

    output_path = EVALUATION_DIR / f"{model_name.lower().replace(' ', '_')}_actual_vs_predicted.png"
    EVALUATION_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, bbox_inches="tight")
    plt.close(fig)

    logger.info(f"Saved plot: {output_path}")
    return output_path


def save_residuals_plot(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    model_name: str,
) -> Path:
    """
    Histogram of residuals (actual - predicted).
    Should be approximately normal and centered at 0 for a good model.
    """
    y_true = np.array(y_true).flatten()
    y_pred = np.array(y_pred).flatten()
    residuals = y_true - y_pred

    fig, axes = plt.subplots(1, 2, figsize=(14, 5), dpi=FIGURE_DPI)

    # Histogram
    axes[0].hist(residuals, bins=50, color="#4C72B0", alpha=0.7, edgecolor="white")
    axes[0].axvline(0, color="red", linestyle="--", linewidth=2)
    axes[0].set_xlabel("Residual (Actual − Predicted)", fontsize=11)
    axes[0].set_ylabel("Count", fontsize=11)
    axes[0].set_title(f"{model_name} — Residuals Distribution", fontsize=12, fontweight="bold")

    # Q-Q style: residuals vs predicted
    axes[1].scatter(y_pred, residuals, alpha=0.3, s=8, color="#55A868")
    axes[1].axhline(0, color="red", linestyle="--", linewidth=2)
    axes[1].set_xlabel("Predicted Value", fontsize=11)
    axes[1].set_ylabel("Residual", fontsize=11)
    axes[1].set_title(f"{model_name} — Residuals vs Predicted", fontsize=12, fontweight="bold")

    plt.tight_layout()
    output_path = EVALUATION_DIR / f"{model_name.lower().replace(' ', '_')}_residuals.png"
    EVALUATION_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, bbox_inches="tight")
    plt.close(fig)

    logger.info(f"Saved plot: {output_path}")
    return output_path


def save_feature_importance_plot(
    feature_names: List[str],
    importances: np.ndarray,
    model_name: str,
    top_n: int = 20,
) -> Path:
    """
    Horizontal bar chart of top N feature importances.
    Used for Random Forest and XGBoost models.
    """
    importances = np.array(importances)

    # Sort by importance descending
    sorted_idx = np.argsort(importances)[::-1]
    top_idx = sorted_idx[:top_n]

    top_features = [feature_names[i] for i in top_idx]
    top_importances = importances[top_idx]

    # Reverse for horizontal bar (most important at top)
    top_features = top_features[::-1]
    top_importances = top_importances[::-1]

    fig, ax = plt.subplots(figsize=(10, max(6, top_n * 0.35)), dpi=FIGURE_DPI)
    bars = ax.barh(top_features, top_importances, color="#4C72B0", alpha=0.8)

    ax.set_xlabel("Feature Importance", fontsize=12)
    ax.set_title(
        f"{model_name} — Top {top_n} Feature Importances",
        fontsize=14,
        fontweight="bold",
    )

    # Add value labels
    for bar, val in zip(bars, top_importances):
        ax.text(
            bar.get_width() + 0.001,
            bar.get_y() + bar.get_height() / 2,
            f"{val:.4f}",
            va="center",
            fontsize=8,
        )

    plt.tight_layout()
    output_path = EVALUATION_DIR / f"{model_name.lower().replace(' ', '_')}_feature_importance.png"
    EVALUATION_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, bbox_inches="tight")
    plt.close(fig)

    logger.info(f"Saved plot: {output_path}")
    return output_path


def save_predictions_over_time(
    timestamps: pd.Series,
    y_true: np.ndarray,
    y_pred: np.ndarray,
    model_name: str,
    n_days: int = 7,
) -> Path:
    """
    Line plot of actual vs predicted values over a time window.
    Shows how well the model tracks temporal patterns.
    """
    y_true = np.array(y_true).flatten()
    y_pred = np.array(y_pred).flatten()

    n_points = min(n_days * 24, len(y_true))  # hourly data
    ts_slice = timestamps.iloc[:n_points] if hasattr(timestamps, "iloc") else timestamps[:n_points]
    yt_slice = y_true[:n_points]
    yp_slice = y_pred[:n_points]

    fig, ax = plt.subplots(figsize=(16, 5), dpi=FIGURE_DPI)
    ax.plot(ts_slice, yt_slice, label="Actual", color="#4C72B0", linewidth=1.5, alpha=0.9)
    ax.plot(ts_slice, yp_slice, label="Predicted", color="#C44E52", linewidth=1.5, alpha=0.8, linestyle="--")

    ax.set_xlabel("Timestamp", fontsize=11)
    ax.set_ylabel("Traffic Flow (vehicles/hour)", fontsize=11)
    ax.set_title(
        f"{model_name} — Predictions Over Time (first {n_days} days)",
        fontsize=13,
        fontweight="bold",
    )
    ax.legend()

    plt.xticks(rotation=30)
    plt.tight_layout()

    output_path = EVALUATION_DIR / f"{model_name.lower().replace(' ', '_')}_over_time.png"
    EVALUATION_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, bbox_inches="tight")
    plt.close(fig)

    logger.info(f"Saved plot: {output_path}")
    return output_path


if __name__ == "__main__":
    # Self-test
    np.random.seed(42)
    n = 500
    y_true = np.random.uniform(500, 3000, n)
    y_pred = y_true + np.random.normal(0, 200, n)
    ts = pd.date_range("2022-01-01", periods=n, freq="h")

    save_actual_vs_predicted(y_true, y_pred, "TestModel")
    save_residuals_plot(y_true, y_pred, "TestModel")

    features = [f"feature_{i}" for i in range(30)]
    importances = np.random.dirichlet(np.ones(30))
    save_feature_importance_plot(features, importances, "TestModel")

    save_predictions_over_time(ts, y_true, y_pred, "TestModel")

    print("plots.py self-test PASSED — check ml/evaluation/ for output files")