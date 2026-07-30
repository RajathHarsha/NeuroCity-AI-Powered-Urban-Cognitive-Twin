"""
NeuroCity — XGBoost Model
============================
Baseline model 3 of 4.

Why XGBoost?
- Gradient boosting iteratively corrects residual errors
- State-of-the-art on most tabular regression benchmarks
- Built-in regularization (L1 + L2) prevents overfitting
- Early stopping on validation set prevents overtraining
- Fast training via histogram-based splits

Hyperparameters:
    n_estimators=1000:    Max trees (early stopping usually stops earlier)
    learning_rate=0.05:   Small LR with many trees gives best accuracy
    max_depth=6:          Shallower trees than RF — boosting compensates
    early_stopping=50:    Stop if no improvement after 50 rounds
    subsample=0.8:        Row subsampling — prevents overfitting
    colsample_bytree=0.8: Column subsampling

Input:  UNSCALED features (XGBoost handles scale internally)
Output: ml/models/baseline/xgboost_model.pkl
"""

import sys
import json
import joblib
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import xgboost as xgb
from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml.config import BASELINE_MODELS_DIR, LOG_FORMAT
from ml.utils.metrics import compute_regression_metrics

logger.remove()
logger.add(sys.stdout, format=LOG_FORMAT, level="DEBUG", colorize=True)

MODEL_NAME = "XGBoost"
MODEL_FILE = BASELINE_MODELS_DIR / "xgboost_model.pkl"
METRICS_FILE = BASELINE_MODELS_DIR / "xgboost_metrics.json"


class XGBoostModel:
    """XGBoost Regressor for NeuroCity traffic prediction."""

    def __init__(
        self,
        n_estimators: int = 1000,
        learning_rate: float = 0.05,
        max_depth: int = 6,
        subsample: float = 0.8,
        colsample_bytree: float = 0.8,
        reg_alpha: float = 0.1,
        reg_lambda: float = 1.0,
        early_stopping_rounds: int = 50,
        random_state: int = 42,
    ):
        self.n_estimators = n_estimators
        self.learning_rate = learning_rate
        self.max_depth = max_depth
        self.subsample = subsample
        self.colsample_bytree = colsample_bytree
        self.reg_alpha = reg_alpha
        self.reg_lambda = reg_lambda
        self.early_stopping_rounds = early_stopping_rounds
        self.random_state = random_state

        self.model = xgb.XGBRegressor(
            n_estimators=self.n_estimators,
            learning_rate=self.learning_rate,
            max_depth=self.max_depth,
            subsample=self.subsample,
            colsample_bytree=self.colsample_bytree,
            reg_alpha=self.reg_alpha,
            reg_lambda=self.reg_lambda,
            early_stopping_rounds=self.early_stopping_rounds,
            eval_metric="mae",
            tree_method="hist",        # fast histogram-based splits
            random_state=self.random_state,
            verbosity=1,
            n_jobs=-1,
        )

        self.is_fitted = False
        self.feature_columns: List[str] = []
        self.best_iteration: int = 0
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
    ) -> "XGBoostModel":
        """Train XGBoost with early stopping on validation MAE."""
        logger.info(
            f"Training {MODEL_NAME} — "
            f"max_estimators={self.n_estimators} | "
            f"lr={self.learning_rate} | "
            f"early_stop={self.early_stopping_rounds} | "
            f"n_train={X_train.shape[0]:,}"
        )
        logger.info("XGBoost will stop early when validation MAE stops improving...")

        if feature_columns:
            self.feature_columns = feature_columns

        # XGBoost uses eval_set for early stopping
        self.model.fit(
            X_train, y_train,
            eval_set=[(X_val, y_val)],
            verbose=100,   # print every 100 rounds
        )

        self.is_fitted = True
        self.best_iteration = self.model.best_iteration

        logger.info(f"XGBoost stopped at iteration {self.best_iteration}")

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
            f"Best iter={self.best_iteration} | "
            f"Val MAE={self.val_metrics['mae']:.2f} | "
            f"Val R²={self.val_metrics['r2']:.4f}"
        )
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        """Generate predictions."""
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
        """Return feature importances by gain."""
        if not self.is_fitted or not self.feature_columns:
            return {}
        importances = self.model.feature_importances_
        feature_imp = dict(zip(self.feature_columns, importances))
        return dict(
            sorted(feature_imp.items(), key=lambda x: x[1], reverse=True)
        )

    def save(self) -> Path:
        BASELINE_MODELS_DIR.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, MODEL_FILE)
        logger.success(f"Model saved: {MODEL_FILE}")
        return MODEL_FILE

    @classmethod
    def load(cls) -> "XGBoostModel":
        if not MODEL_FILE.exists():
            raise FileNotFoundError(f"No saved model at: {MODEL_FILE}")
        return joblib.load(MODEL_FILE)

    def save_metrics(self) -> Path:
        all_metrics = {
            "model_name": MODEL_NAME,
            "best_iteration": self.best_iteration,
            "hyperparameters": {
                "n_estimators": self.n_estimators,
                "learning_rate": self.learning_rate,
                "max_depth": self.max_depth,
                "subsample": self.subsample,
                "colsample_bytree": self.colsample_bytree,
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