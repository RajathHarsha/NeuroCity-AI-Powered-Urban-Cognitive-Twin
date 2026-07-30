"""
NeuroCity — Linear Regression Model
====================================
Baseline model 1 of 4.

Why Linear Regression first?
    - Fastest to train (seconds)
    - Interpretable coefficients
    - Sets the minimum performance bar all other models must beat
    - Validates that features have predictive signal before investing in complex models

Model: sklearn Ridge Regression (L2 regularization)
Why Ridge instead of plain LinearRegression?
    - Traffic features have multicollinearity (lag_1h and lag_24h are correlated)
    - Ridge handles multicollinearity better than OLS
    - Alpha=1.0 is a safe default for this scale of data

Input: Scaled feature matrix from NeuroCityDataLoader (scale_features=True)
Output: Saved model at ml/models/baseline/linear_regression_model.pkl
"""
import sys
import json
import joblib
from pathlib import Path
from typing import Dict, Any, Tuple

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml.config import BASELINE_MODELS_DIR, LOG_FORMAT
from ml.utils.metrics import compute_regression_metrics

logger.remove()
logger.add(sys.stdout, format=LOG_FORMAT, level="DEBUG", colorize=True)

MODEL_NAME = "Linear Regression (Ridge)"
MODEL_FILE = BASELINE_MODELS_DIR / "linear_regression_model.pkl"
METRICS_FILE = BASELINE_MODELS_DIR / "linear_regression_metrics.json"


class LinearRegressionModel:
    """
    Ridge Regression wrapper for NeuroCity traffic flow prediction.
    """

    def __init__(self, alpha: float = 1.0):
        """
        Args:
            alpha: L2 regularization strength.
                Higher = more regularization = simpler model.
                1.0 is a standard default.
        """
        self.alpha = alpha
        self.model = Ridge(
            alpha=self.alpha,
            fit_intercept=True,
            max_iter=10000,
            random_state=42,
        )
        self.is_fitted = False
        self.feature_columns = []
        self.train_metrics = {}
        self.val_metrics = {}
        self.test_metrics = {}

    def fit(
        self,
        X_train: np.ndarray,
        y_train: np.ndarray,
        X_val: np.ndarray,
        y_val: np.ndarray,
        feature_columns: list = None,
    ) -> "LinearRegressionModel":
        """
        Train the Ridge Regression model.

        Args:
            X_train: Training feature matrix (already scaled)
            y_train: Training targets
            X_val: Validation features
            y_val: Validation targets
            feature_columns: Feature names for coefficient analysis

        Returns:
            self (for method chaining)
        """
        logger.info(
            f"Training {MODEL_NAME} — "
            f"n_train={X_train.shape[0]:,} | "
            f"n_features={X_train.shape[1]}"
        )

        if feature_columns:
            self.feature_columns = feature_columns

        # Train
        self.model.fit(X_train, y_train)
        self.is_fitted = True

        # Evaluate on training set
        y_pred_train = self.model.predict(X_train)
        self.train_metrics = compute_regression_metrics(
            y_train, y_pred_train, MODEL_NAME, "train"
        )

        # Evaluate on validation set
        y_pred_val = self.model.predict(X_val)
        self.val_metrics = compute_regression_metrics(
            y_val, y_pred_val, MODEL_NAME, "val"
        )

        logger.success(
            f"{MODEL_NAME} training complete — "
            f"Val MAE={self.val_metrics['mae']:.2f} | "
            f"Val R²={self.val_metrics['r2']:.4f}"
        )
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        """
        Generate predictions.

        Args:
            X: Feature matrix (must be scaled with same scaler as training)

        Returns:
            Predicted traffic flow values (clipped to non-negative)
        """
        if not self.is_fitted:
            raise RuntimeError("Model is not fitted. Call fit() first.")

        predictions = self.model.predict(X)
        # Traffic flow cannot be negative
        return np.clip(predictions, 0, None)

    def evaluate(self, X_test: np.ndarray, y_test: np.ndarray) -> Tuple[Dict, np.ndarray]:
        """
        Evaluate on test set and store metrics.

        Args:
            X_test: Test feature matrix
            y_test: Test targets

        Returns:
            Dict of test metrics, predictions array
        """
        y_pred = self.predict(X_test)
        self.test_metrics = compute_regression_metrics(
            y_test, y_pred, MODEL_NAME, "test"
        )
        return self.test_metrics, y_pred

    def get_top_coefficients(self, n: int = 15) -> Dict[str, float]:
        """
        Return the top N features by absolute coefficient value.
        Useful for understanding what drives traffic predictions.

        Args:
            n: Number of top features to return

        Returns:
            Dict of feature_name → coefficient value
        """
        if not self.is_fitted or not self.feature_columns:
            return {}

        coefs = self.model.coef_
        feature_coef = dict(zip(self.feature_columns, coefs))

        # Sort by absolute value
        sorted_coefs = sorted(
            feature_coef.items(),
            key=lambda x: abs(x[1]),
            reverse=True,
        )
        return dict(sorted_coefs[:n])

    def save(self) -> Path:
        """Save fitted model to disk."""
        if not self.is_fitted:
            raise RuntimeError("Cannot save unfitted model.")

        BASELINE_MODELS_DIR.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, MODEL_FILE)
        logger.success(f"Model saved: {MODEL_FILE}")
        return MODEL_FILE

    @classmethod
    def load(cls) -> "LinearRegressionModel":
        """Load a previously saved model from disk."""
        if not MODEL_FILE.exists():
            raise FileNotFoundError(
                f"No saved model found at: {MODEL_FILE}\n"
                "Run train_linear.py first."
            )
        model = joblib.load(MODEL_FILE)
        logger.info(f"Model loaded: {MODEL_FILE}")
        return model

    def save_metrics(self) -> Path:
        """Save all metrics to JSON for comparison."""
        all_metrics = {
            "model_name": MODEL_NAME,
            "alpha": self.alpha,
            "train": self.train_metrics,
            "val": self.val_metrics,
            "test": self.test_metrics,
            "top_coefficients": self.get_top_coefficients(15),
        }

        BASELINE_MODELS_DIR.mkdir(parents=True, exist_ok=True)
        with open(METRICS_FILE, "w") as f:
            json.dump(all_metrics, f, indent=2, default=str)

        logger.info(f"Metrics saved: {METRICS_FILE}")
        return METRICS_FILE