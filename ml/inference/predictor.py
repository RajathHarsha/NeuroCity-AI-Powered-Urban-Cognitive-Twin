"""
NeuroCity — Phase 3 Inference Predictor
=========================================
Loads the best trained model (by test MAE from comparison report)
and exposes a simple predict() function.

This is the interface that FastAPI (Phase 4) will call.

Usage:
    from ml.inference.predictor import NeuroCityPredictor

    predictor = NeuroCityPredictor()
    result = predictor.predict(feature_dict)
    # result = {"predicted_flow": 1245.0, "model_used": "xgboost", "confidence": "high"}
"""

import sys
import json
import joblib
from pathlib import Path
from typing import Dict, Any, Optional, List

import numpy as np
from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml.config import BASELINE_MODELS_DIR, EVALUATION_DIR, LOG_FORMAT

logger.remove()
logger.add(sys.stdout, format=LOG_FORMAT, level="INFO", colorize=True)

SCALER_PATH = BASELINE_MODELS_DIR / "feature_scaler.pkl"
COMPARISON_REPORT_PATH = EVALUATION_DIR / "phase3_comparison_report.json"


class NeuroCityPredictor:
    """
    Production-ready inference class for traffic flow prediction.

    Automatically loads the best model based on the comparison report.
    Falls back to XGBoost if no report exists.

    Usage:
        predictor = NeuroCityPredictor()
        result = predictor.predict_from_dict({
            "hour_sin": 0.5, "hour_cos": 0.866,
            "flow_lag_1h": 1200, "is_rush_hour": 1, ...
        })
    """

    # Model load priority (tried in order if best model not found)
    MODEL_PRIORITY = ["xgboost", "random_forest", "linear_regression"]

    def __init__(self):
        self.model = None
        self.model_name: str = ""
        self.scaler = None
        self.feature_columns: List[str] = []
        self.needs_scaling: bool = False
        self._load_best_model()

    def _get_best_model_name(self) -> str:
        """Read comparison report to find best model by MAE."""
        if COMPARISON_REPORT_PATH.exists():
            with open(COMPARISON_REPORT_PATH) as f:
                report = json.load(f)
            best = report.get("best_model_by_mae", "xgboost")
            logger.info(f"Best model from comparison report: {best}")
            return best
        logger.warning("No comparison report found — defaulting to xgboost")
        return "xgboost"

    def _load_best_model(self) -> None:
        """Load the best model and its scaler."""
        best_name = self._get_best_model_name()

        # Try best model first, then fall back through priority list
        try_order = [best_name] + [
            m for m in self.MODEL_PRIORITY if m != best_name
        ]

        for model_name in try_order:
            model_file = BASELINE_MODELS_DIR / f"{model_name}_model.pkl"
            if model_file.exists():
                self.model = joblib.load(model_file)
                self.model_name = model_name
                self.needs_scaling = model_name in ("linear_regression",)

                # Load feature columns from loaded model
                if hasattr(self.model, "feature_columns"):
                    self.feature_columns = self.model.feature_columns

                logger.success(f"Predictor loaded model: {model_name}")
                break
        else:
            logger.error(
                "No trained models found. Train at least one model first:\n"
                "  python ml/training/train_xgboost.py"
            )
            return

        # Load scaler if model needs it
        if self.needs_scaling and SCALER_PATH.exists():
            self.scaler = joblib.load(SCALER_PATH)
            logger.info("Feature scaler loaded")

    def predict_from_array(self, X: np.ndarray) -> np.ndarray:
        """
        Make predictions from a numpy array.

        Args:
            X: Feature array of shape (n_samples, n_features)
               Must be in the same column order as training features

        Returns:
            Predicted flow values (vehicles/hour), non-negative
        """
        if self.model is None:
            raise RuntimeError("No model loaded.")

        if self.needs_scaling and self.scaler is not None:
            X = self.scaler.transform(X)

        predictions = self.model.predict(X)
        return np.clip(predictions, 0, None)

    def predict_from_dict(self, features: Dict[str, Any]) -> Dict[str, Any]:
        """
        Make a prediction from a feature dictionary.

        Args:
            features: Dict mapping feature_name → value
                      Missing features default to 0.0

        Returns:
            Dict with predicted_flow, model_used, confidence
        """
        if self.model is None:
            return {"error": "No model loaded", "predicted_flow": None}

        if not self.feature_columns:
            return {"error": "Feature columns not loaded", "predicted_flow": None}

        # Build feature vector in correct column order
        X = np.array(
            [features.get(col, 0.0) for col in self.feature_columns],
            dtype=np.float32,
        ).reshape(1, -1)

        predictions = self.predict_from_array(X)
        predicted_flow = float(predictions[0])

        # Simple confidence estimation based on value range
        if predicted_flow < 500:
            confidence = "low"
        elif predicted_flow < 3000:
            confidence = "high"
        else:
            confidence = "medium"

        return {
            "predicted_flow": round(predicted_flow, 2),
            "unit": "vehicles/hour",
            "model_used": self.model_name,
            "confidence": confidence,
            "feature_count": len(self.feature_columns),
        }

    @property
    def is_ready(self) -> bool:
        """True if a model is loaded and ready for inference."""
        return self.model is not None


if __name__ == "__main__":
    logger.info("Testing NeuroCityPredictor...")

    predictor = NeuroCityPredictor()

    if predictor.is_ready:
        # Test prediction with dummy features
        dummy_features = {col: 0.5 for col in predictor.feature_columns}
        dummy_features["hour_sin"] = 0.866   # ~10 AM
        dummy_features["flow_lag_1h"] = 1500.0
        dummy_features["flow_lag_24h"] = 1400.0
        dummy_features["is_rush_hour"] = 1.0

        result = predictor.predict_from_dict(dummy_features)
        print(f"\nTest prediction: {result}")
        assert result["predicted_flow"] is not None
        assert result["predicted_flow"] >= 0
        print("predictor.py test PASSED")
    else:
        print("No model loaded — train a model first")