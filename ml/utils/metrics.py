"""
NeuroCity — ML Evaluation Metrics
====================================
Centralized metrics computation for all Phase 3 models.
Every model uses the same metrics so results are comparable.

Metrics computed:
    MAE  — Mean Absolute Error (average error in raw units)
    RMSE — Root Mean Squared Error (penalises large errors more)
    MAPE — Mean Absolute Percentage Error (scale-independent %)
    R²   — R-squared (fraction of variance explained, 1.0 = perfect)
    SMAPE — Symmetric MAPE (handles zero actual values safely)

Usage:
    from ml.utils.metrics import compute_regression_metrics
    metrics = compute_regression_metrics(y_true, y_pred, model_name="XGBoost")
"""
from typing import Dict, Optional
import numpy as np
import pandas as pd
from loguru import logger


def mean_absolute_error(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """MAE — average absolute difference between predicted and actual."""
    return float(np.mean(np.abs(y_true - y_pred)))


def root_mean_squared_error(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """RMSE — square root of average squared differences."""
    return float(np.sqrt(np.mean((y_true - y_pred) ** 2)))


def mean_absolute_percentage_error(
    y_true: np.ndarray, y_pred: np.ndarray, epsilon: float = 1e-10
) -> float:
    """
    MAPE — percentage error relative to actual.
    epsilon prevents division by zero when actual is zero.
    Returns value as percentage (e.g. 5.2 means 5.2%).
    """
    denominator = np.maximum(np.abs(y_true), epsilon)
    return float(np.mean(np.abs(y_true - y_pred) / denominator) * 100)


def symmetric_mape(
    y_true: np.ndarray, y_pred: np.ndarray, epsilon: float = 1e-10
) -> float:
    """
    SMAPE — symmetric version of MAPE.
    More robust when actual values are near zero.
    Returns value as percentage.
    """
    numerator = np.abs(y_true - y_pred)
    denominator = (np.abs(y_true) + np.abs(y_pred)) / 2
    denominator = np.maximum(denominator, epsilon)
    return float(np.mean(numerator / denominator) * 100)


def r_squared(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """
    R² coefficient of determination.
    1.0 = perfect prediction, 0.0 = predicts mean, negative = worse than mean.
    """
    ss_res = np.sum((y_true - y_pred) ** 2)
    ss_tot = np.sum((y_true - np.mean(y_true)) ** 2)
    if ss_tot == 0:
        return 1.0
    return float(1 - ss_res / ss_tot)


def compute_regression_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    model_name: str = "model",
    dataset_split: str = "test",
) -> Dict[str, float]:
    """
    Compute all regression metrics for a set of predictions.

    Args:
        y_true: Array of actual target values
        y_pred: Array of predicted target values
        model_name: Name of the model (for logging only)
        dataset_split: Which split this is: train / val / test

    Returns:
        Dict with keys: mae, rmse, mape, smape, r2
    """
    y_true = np.array(y_true, dtype=np.float64).flatten()
    y_pred = np.array(y_pred, dtype=np.float64).flatten()

    if len(y_true) != len(y_pred):
        raise ValueError(
            f"y_true length {len(y_true)} != y_pred length {len(y_pred)}"
        )

    metrics = {
        "mae": round(mean_absolute_error(y_true, y_pred), 4),
        "rmse": round(root_mean_squared_error(y_true, y_pred), 4),
        "mape": round(mean_absolute_percentage_error(y_true, y_pred), 4),
        "smape": round(symmetric_mape(y_true, y_pred), 4),
        "r2": round(r_squared(y_true, y_pred), 4),
        "n_samples": len(y_true),
    }

    logger.info(
        f"[{model_name}] {dataset_split} metrics — "
        f"MAE={metrics['mae']:.2f} | "
        f"RMSE={metrics['rmse']:.2f} | "
        f"MAPE={metrics['mape']:.2f}% | "
        f"R²={metrics['r2']:.4f} | "
        f"n={metrics['n_samples']:,}"
    )
    return metrics


def compare_models(results: Dict[str, Dict[str, float]]) -> pd.DataFrame:
    """
    Create a comparison table of multiple models.

    Args:
        results: Dict mapping model_name → metrics dict

    Returns:
        DataFrame sorted by MAE (ascending — lower is better)
    """
    rows = []
    for model_name, metrics in results.items():
        row = {"model": model_name}
        row.update(metrics)
        rows.append(row)

    df = pd.DataFrame(rows)
    df = df.sort_values("mae").reset_index(drop=True)
    df.index += 1  # rank starts at 1

    logger.info(f"\nModel Comparison Table:\n{df.to_string()}")
    return df


if __name__ == "__main__":
    # Quick self-test
    np.random.seed(42)
    y_true = np.random.uniform(500, 3000, size=1000)
    y_pred = y_true + np.random.normal(0, 150, size=1000)

    metrics = compute_regression_metrics(y_true, y_pred, model_name="TestModel")
    print("Self-test metrics:", metrics)
    assert metrics["r2"] > 0.9, "R² should be high for small noise"
    print("metrics.py self-test PASSED")