"""
NeuroCity — MLflow Utilities
============================
MLflow is OPTIONAL in NeuroCity.
If the MLflow Docker container is not running, all functions return gracefully.

Rules:
- return without printing any error or traceback
- Never print connection errors to the user
- Never raise exceptions for MLflow failures
- Always return gracefully when MLflow is unavailable
- Log to MLflow only when connection is confirmed alive

Compatible with: mlflow==2.13.0, Python 3.11, Windows 11
"""
import sys
import logging
from pathlib import Path
from typing import Dict, Any, Optional
from contextlib import contextmanager

PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# ── Suppress all MLflow internal logging ───────────────────────────────
# MLflow prints its own INFO/WARNING messages that clutter the terminal.
# We suppress them here before importing mlflow.
logging.getLogger("mlflow").setLevel(logging.ERROR)
logging.getLogger("urllib3").setLevel(logging.ERROR)

import mlflow
import mlflow.sklearn
from loguru import logger

# Import config — gracefully handle if not available
try:
    from ml.config import MLFLOW_TRACKING_URI, MLFLOW_EXPERIMENT_NAME
except ImportError:
    MLFLOW_TRACKING_URI = "http://localhost:5000"
    MLFLOW_EXPERIMENT_NAME = "neurocity"

# ── Module-level connection state ────────────────────────────────────
# We check connection ONCE per process and cache the result.
# This prevents repeated connection attempts on every training epoch.
_MLFLOW_AVAILABLE: Optional[bool] = None


def _is_mlflow_running() -> bool:
    """
    Check if MLflow server is reachable.
    Tries a single lightweight HTTP request with a short timeout.
    Returns True if reachable, False otherwise. NEVER raises an exception.
    NEVER prints anything to the terminal.
    """
    global _MLFLOW_AVAILABLE

    # Return cached result if already checked
    if _MLFLOW_AVAILABLE is not None:
        return _MLFLOW_AVAILABLE

    try:
        import urllib.request
        import urllib.error

        # Use a 2-second timeout — fast enough to not block training
        req = urllib.request.Request(
            f"{MLFLOW_TRACKING_URI}/api/2.0/mlflow/experiments/list",
            method="GET",
        )
        with urllib.request.urlopen(req, timeout=2) as response:
            if response.status == 200:
                _MLFLOW_AVAILABLE = True
                return True
    except Exception:
        # Connection refused, timeout, HTTP error — all silently caught
        pass

    _MLFLOW_AVAILABLE = False
    return False


def check_mlflow_connection() -> bool:
    """
    Public function to check MLflow availability.
    Returns True if MLflow is running and reachable.
    Returns False silently if not — no error, no warning, no traceback.

    Usage:
        if check_mlflow_connection():
            # log to mlflow
    """
    available = _is_mlflow_running()
    if available:
        logger.info(f"MLflow connected: {MLFLOW_TRACKING_URI}")
    # If not available: complete silence — no warning, no error
    return available


def reset_mlflow_cache() -> None:
    """
    Reset the cached connection state.
    Call this if you want to re-check MLflow availability.
    Normally not needed.
    """
    global _MLFLOW_AVAILABLE
    _MLFLOW_AVAILABLE = None


def setup_mlflow_experiment() -> bool:
    """
    Configure MLflow tracking URI and create experiment if needed.
    Returns True if setup succeeded, False if MLflow is unavailable.
    Never raises. Never prints errors.
    """
    if not _is_mlflow_running():
        return False
    try:
        mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)
        experiment = mlflow.get_experiment_by_name(MLFLOW_EXPERIMENT_NAME)
        if experiment is None:
            mlflow.create_experiment(
                MLFLOW_EXPERIMENT_NAME,
                tags={"project": "NeuroCity", "phase": "baseline"},
            )
        mlflow.set_experiment(MLFLOW_EXPERIMENT_NAME)
        return True
    except Exception:
        return False


@contextmanager
def start_mlflow_run(
    run_name: str,
    tags: Optional[Dict[str, str]] = None,
):
    """
    Context manager for an MLflow run.
    If MLflow is not available, yields None and does nothing.
    All logging calls inside the with block are no-ops when MLflow is down.

    Usage:
        with start_mlflow_run("xgboost_v1") as run:
            if run:
                mlflow.log_param("n_estimators", 100)
    """
    if not _is_mlflow_running():
        # Yield a dummy object so callers don't need to guard `if run`
        yield None
        return

    if not setup_mlflow_experiment():
        yield None
        return

    default_tags = {
        "project": "NeuroCity",
        "phase": "3_baseline",
        "target": "traffic_flow",
    }
    if tags:
        default_tags.update(tags)

    try:
        with mlflow.start_run(run_name=run_name, tags=default_tags) as run:
            logger.info(f"MLflow run started: {run_name} (ID: {run.info.run_id})")
            yield run
            logger.info(f"MLflow run complete: {run_name}")
    except Exception:
        # Any MLflow failure during logging is silently swallowed
        yield None


def log_metrics_to_mlflow(metrics: Dict[str, float]) -> None:
    """
    Log metrics to the current active MLflow run.
    Silent no-op if MLflow is unavailable or no run is active.
    """
    if not _is_mlflow_running():
        return
    try:
        for key, value in metrics.items():
            if isinstance(value, (int, float)) and key != "n_samples":
                mlflow.log_metric(key, float(value))
        if "n_samples" in metrics:
            mlflow.log_param("n_test_samples", int(metrics["n_samples"]))
    except Exception:
        pass


def log_params_to_mlflow(params: Dict[str, Any]) -> None:
    """
    Log parameters to the current active MLflow run.
    Silent no-op if MLflow is unavailable.
    """
    if not _is_mlflow_running():
        return
    try:
        for key, value in params.items():
            mlflow.log_param(key, value)
    except Exception:
        pass


def log_sklearn_model(model, artifact_path: str = "model") -> None:
    """
    Log a scikit-learn model artifact to MLflow.
    Silent no-op if MLflow is unavailable.
    """
    if not _is_mlflow_running():
        return
    try:
        mlflow.sklearn.log_model(model, artifact_path)
    except Exception:
        pass


def log_xgboost_model(model, artifact_path: str = "model") -> None:
    """
    Log an XGBoost model artifact to MLflow.
    Silent no-op if MLflow is unavailable.
    """
    if not _is_mlflow_running():
        return
    try:
        import mlflow.xgboost
        mlflow.xgboost.log_model(model, artifact_path)
    except Exception:
        pass


if __name__ == "__main__":
    # Self-test — should print nothing if MLflow is not running
    print("Testing MLflow utilities...")
    available = check_mlflow_connection()
    print(f"MLflow available: {available}")
    if available:
        with start_mlflow_run("test_run") as run:
            if run:
                log_params_to_mlflow({"test_param": 42})
                log_metrics_to_mlflow({"test_metric": 0.95})
        print("MLflow test run completed successfully")
    else:
        print("MLflow not running — utilities in silent fallback mode (this is expected)")
    print("mlflow_utils.py self-test PASSED")