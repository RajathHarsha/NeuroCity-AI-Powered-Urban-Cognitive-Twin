"""
NeuroCity — Random Forest Model
==================================
Baseline model 2 of 4.

Why Random Forest after Linear Regression?
    - Captures non-linear feature interactions
    - Provides feature importance scores (Gini impurity)
    - Robust to outliers and noisy features
    - No feature scaling required
    - Strong baseline for tabular time series

Hyperparameters:
    n_estimators=200: 200 trees — good balance of accuracy vs speed
    max_depth=20: Limit depth to prevent overfitting
    min_samples_leaf=5: At least 5 samples per leaf — regularization
    n_jobs=-1: Use all CPU cores

Input: UNSCALED features from NeuroCityDataLoader (scale_features=False)
Output: ml/models/baseline/random_forest_model.pkl
"""
import sys
import json
import joblib
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
from sklearn.ensemble import RandomForestRegressor
from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml.config import BASELINE_MODELS_DIR, LOG_FORMAT
from ml.utils.metrics import compute_regression_metrics

logger.remove()
logger.add(sys.stdout, format=LOG_FORMAT, level="DEBUG", colorize=True)

MODEL_NAME = "Random Forest"
MODEL_FILE = BASELINE_MODELS_DIR / "random_forest_model.pkl"
METRICS_FILE = BASELINE_MODELS_DIR / "random_forest_metrics.json"


class RandomForestModel:
    """
    Random Forest Regressor wrapper for NeuroCity traffic flow prediction.
    """

    def __init__(
        self,
        n_estimators: int = 200,
        max_depth: int = 20,
        min_samples_leaf: int = 5,
        max_features: float = 0.5,
        random_state: int = 42,
    ):
        self.n_estimators = n_estimators
        self.max_depth = max_depth
        self.min_samples_leaf = min_samples_leaf
        self.max_features = max_features
        self.random_state = random_state

        self.model = RandomForestRegressor(
            n_estimators=self.n_estimators,
            max_depth=self.max_depth,
            min_samples_leaf=self.min_samples_leaf,
            max_features=self.max_features,
            n_jobs=-1,
            random_state=self.random_state,
            verbose=0,
        )
        self.is_fitted = False
        self.feature_columns: List[str] = []
        self.train_metrics: Dict = {}
        self.val_metrics: Dict = {}
        self.test_metrics: Dict = {}

    def fit(
        self,
        X_train: np.ndarray,
        y_train: np.ndarray,
        X_val: np.ndarray,
        y_val: np.ndarray,
        feature_columns: Optional[List[str]] = None,
    ) -> "RandomForestModel":
        """Train the Random Forest model."""
        logger.info(
            f"Training {MODEL_NAME} — "
            f"n_estimators={self.n_estimators} | "
            f"max_depth={self.max_depth} | "
            f"n_train={X_train.shape[0]:,} | "
            f"n_features={X_train.shape[1]}"
        )
        logger.info("This may take 2–5 minutes depending on your CPU...")

        if feature_columns:
            self.feature_columns = feature_columns

        self.model.fit(X_train, y_train)
        self.is_fitted = True

        # Evaluate
        y_pred_train = self.predict(X_train)
        self.train_metrics = compute_regression_metrics(
            y_train, y_pred_train, MODEL_NAME, "train"
        )

        y_pred_val = self.predict(X_val)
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
        """Generate predictions (non-negative)."""
        if not self.is_fitted:
            raise RuntimeError("Model not fitted.")
        return np.clip(self.model.predict(X), 0, None)

    def evaluate(self, X_test: np.ndarray, y_test: np.ndarray):
        """Evaluate on test set."""
        y_pred = self.predict(X_test)
        self.test_metrics = compute_regression_metrics(
            y_test, y_pred, MODEL_NAME, "test"
        )
        return self.test_metrics, y_pred

    def get_feature_importances(self) -> Dict[str, float]:
        """Return feature importances sorted by importance descending."""
        if not self.is_fitted or not self.feature_columns:
            return {}

        importances = self.model.feature_importances_
        feature_imp = dict(zip(self.feature_columns, importances))
        return dict(
            sorted(feature_imp.items(), key=lambda x: x[1], reverse=True)
        )

    def save(self) -> Path:
        """Save model to disk."""
        BASELINE_MODELS_DIR.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, MODEL_FILE)
        logger.success(f"Model saved: {MODEL_FILE}")
        return MODEL_FILE

    @classmethod
    def load(cls) -> "RandomForestModel":
        """Load model from disk."""
        if not MODEL_FILE.exists():
            raise FileNotFoundError(f"No saved model at: {MODEL_FILE}")
        return joblib.load(MODEL_FILE)

    def save_metrics(self) -> Path:
        """Save all metrics and feature importances to JSON."""
        all_metrics = {
            "model_name": MODEL_NAME,
            "hyperparameters": {
                "n_estimators": self.n_estimators,
                "max_depth": self.max_depth,
                "min_samples_leaf": self.min_samples_leaf,
                "max_features": self.max_features,
            },
            "train": self.train_metrics,
            "val": self.val_metrics,
            "test": self.test_metrics,
            "feature_importances_top15": dict(
                list(self.get_feature_importances().items())[:15]
            ),
        }

        BASELINE_MODELS_DIR.mkdir(parents=True, exist_ok=True)
        with open(METRICS_FILE, "w") as f:
            json.dump(all_metrics, f, indent=2, default=str)

        logger.info(f"Metrics saved: {METRICS_FILE}")
        return METRICS_FILE