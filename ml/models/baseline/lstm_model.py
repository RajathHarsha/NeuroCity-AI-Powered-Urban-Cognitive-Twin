"""
NeuroCity — LSTM Model
========================
Baseline model 4 of 4.

Why LSTM after the tabular models?
- LSTM is a Recurrent Neural Network designed for sequences
- It maintains a hidden state that summarizes past observations
- Captures temporal patterns that tabular models treat as independent
- For example: 3 consecutive hours of rain → LSTM learns this pattern
- Sets the benchmark for Phase 6 GNN-Transformer models to beat

Architecture:
    Input  → LSTM(128) → Dropout(0.2) → LSTM(64) → Dropout(0.2)
           → Linear(32) → ReLU → Linear(1)

Sequence design:
    - Input window: 24 hours (look back 24 hourly readings)
    - Prediction horizon: 1 hour ahead
    - Each training sample = 24 hours of features → predict hour 25

Input:  Scaled features (LSTM requires scaling)
Output: ml/models/baseline/lstm_model.pt
"""

import sys
import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader
from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml.config import BASELINE_MODELS_DIR, LOG_FORMAT
from ml.utils.metrics import compute_regression_metrics

logger.remove()
logger.add(sys.stdout, format=LOG_FORMAT, level="DEBUG", colorize=True)

MODEL_NAME = "LSTM"
MODEL_FILE = BASELINE_MODELS_DIR / "lstm_model.pt"
METRICS_FILE = BASELINE_MODELS_DIR / "lstm_metrics.json"

# Sequence length: look back 24 hours
SEQUENCE_LENGTH = 24
BATCH_SIZE = 256
MAX_EPOCHS = 50
PATIENCE = 10         # early stopping patience
LEARNING_RATE = 0.001


# ── PyTorch Dataset ───────────────────────────────────────────────────────────
class TrafficSequenceDataset(Dataset):
    """
    Creates sequences of (seq_length, n_features) → target pairs.

    For index i, the sample is:
        X[i] = features[i : i + seq_length]   shape: (24, n_features)
        y[i] = flow[i + seq_length]            scalar: next hour's flow
    """

    def __init__(self, X: np.ndarray, y: np.ndarray, seq_length: int = SEQUENCE_LENGTH):
        self.X = torch.FloatTensor(X)
        self.y = torch.FloatTensor(y)
        self.seq_length = seq_length

    def __len__(self) -> int:
        return len(self.X) - self.seq_length

    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, torch.Tensor]:
        x_seq = self.X[idx : idx + self.seq_length]            # (seq_len, n_features)
        y_next = self.y[idx + self.seq_length]                  # scalar
        return x_seq, y_next.unsqueeze(0)                       # (1,) for MSELoss


# ── LSTM Architecture ─────────────────────────────────────────────────────────
class LSTMNetwork(nn.Module):
    """
    Two-layer LSTM with dropout, followed by two linear layers.

    Args:
        input_size:    Number of input features per timestep
        hidden_size:   LSTM hidden state size (first layer)
        hidden_size_2: LSTM hidden state size (second layer)
        num_layers:    Number of LSTM layers (stacked)
        dropout:       Dropout probability between layers
    """

    def __init__(
        self,
        input_size: int,
        hidden_size: int = 128,
        hidden_size_2: int = 64,
        dropout: float = 0.2,
    ):
        super(LSTMNetwork, self).__init__()

        self.lstm1 = nn.LSTM(
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=1,
            batch_first=True,
            dropout=0,
        )
        self.dropout1 = nn.Dropout(dropout)

        self.lstm2 = nn.LSTM(
            input_size=hidden_size,
            hidden_size=hidden_size_2,
            num_layers=1,
            batch_first=True,
            dropout=0,
        )
        self.dropout2 = nn.Dropout(dropout)

        self.fc1 = nn.Linear(hidden_size_2, 32)
        self.relu = nn.ReLU()
        self.fc2 = nn.Linear(32, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """
        Args:
            x: Input tensor of shape (batch, seq_len, n_features)

        Returns:
            Output tensor of shape (batch, 1)
        """
        # First LSTM layer — take all hidden states
        out1, _ = self.lstm1(x)                    # (batch, seq_len, hidden_size)
        out1 = self.dropout1(out1)

        # Second LSTM layer
        out2, _ = self.lstm2(out1)                 # (batch, seq_len, hidden_size_2)
        out2 = self.dropout2(out2)

        # Take only the LAST timestep's output
        last_hidden = out2[:, -1, :]               # (batch, hidden_size_2)

        # Fully connected layers
        out = self.fc1(last_hidden)                # (batch, 32)
        out = self.relu(out)
        out = self.fc2(out)                        # (batch, 1)

        return out


# ── LSTM Wrapper ──────────────────────────────────────────────────────────────
class LSTMModel:
    """Training and inference wrapper around LSTMNetwork."""

    def __init__(
        self,
        input_size: int = 1,            # will be set from data
        hidden_size: int = 128,
        hidden_size_2: int = 64,
        dropout: float = 0.2,
        learning_rate: float = LEARNING_RATE,
        batch_size: int = BATCH_SIZE,
        max_epochs: int = MAX_EPOCHS,
        patience: int = PATIENCE,
        seq_length: int = SEQUENCE_LENGTH,
    ):
        self.input_size = input_size
        self.hidden_size = hidden_size
        self.hidden_size_2 = hidden_size_2
        self.dropout = dropout
        self.learning_rate = learning_rate
        self.batch_size = batch_size
        self.max_epochs = max_epochs
        self.patience = patience
        self.seq_length = seq_length

        # Determine device
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        logger.info(f"LSTM using device: {self.device}")

        self.network: Optional[LSTMNetwork] = None
        self.is_fitted = False
        self.feature_columns: List[str] = []
        self.best_epoch = 0
        self.train_losses: List[float] = []
        self.val_losses: List[float] = []
        self.train_metrics: Dict = {}
        self.val_metrics: Dict = {}
        self.test_metrics: Dict = {}

    def _build_network(self, n_features: int) -> LSTMNetwork:
        """Create the LSTM network with correct input size."""
        self.input_size = n_features
        network = LSTMNetwork(
            input_size=n_features,
            hidden_size=self.hidden_size,
            hidden_size_2=self.hidden_size_2,
            dropout=self.dropout,
        ).to(self.device)
        total_params = sum(p.numel() for p in network.parameters())
        logger.info(f"LSTM network created — total parameters: {total_params:,}")
        return network

    def fit(
        self,
        X_train: np.ndarray,
        y_train: np.ndarray,
        X_val: np.ndarray,
        y_val: np.ndarray,
        feature_columns: Optional[List[str]] = None,
    ) -> "LSTMModel":
        """
        Train the LSTM with early stopping.

        Args:
            X_train: Scaled training features (n_samples, n_features)
            y_train: Training targets
            X_val:   Scaled validation features
            y_val:   Validation targets
        """
        if feature_columns:
            self.feature_columns = feature_columns

        n_features = X_train.shape[1]
        self.network = self._build_network(n_features)

        logger.info(
            f"Training {MODEL_NAME} — "
            f"seq_len={self.seq_length} | "
            f"hidden={self.hidden_size},{self.hidden_size_2} | "
            f"n_train={X_train.shape[0]:,} | "
            f"max_epochs={self.max_epochs}"
        )

        # Create datasets and dataloaders
        train_dataset = TrafficSequenceDataset(X_train, y_train, self.seq_length)
        val_dataset = TrafficSequenceDataset(X_val, y_val, self.seq_length)

        train_loader = DataLoader(
            train_dataset,
            batch_size=self.batch_size,
            shuffle=True,              # shuffle training sequences
            num_workers=0,             # Windows compatibility: 0 workers
            pin_memory=(self.device.type == "cuda"),
        )
        val_loader = DataLoader(
            val_dataset,
            batch_size=self.batch_size,
            shuffle=False,
            num_workers=0,
        )

        optimizer = torch.optim.Adam(
            self.network.parameters(),
            lr=self.learning_rate,
            weight_decay=1e-5,
        )
        # ── FIX: Removed verbose=True (not supported in PyTorch 2.0+) ──
        scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
            optimizer,
            mode="min",
            patience=5,
            factor=0.5,
        )
        criterion = nn.MSELoss()

        # Early stopping
        best_val_loss = float("inf")
        epochs_no_improve = 0
        best_state_dict = None

        for epoch in range(1, self.max_epochs + 1):
            # ── Training phase ───────────────────────────────
            self.network.train()
            train_loss_sum = 0.0
            n_train_batches = 0

            for X_batch, y_batch in train_loader:
                X_batch = X_batch.to(self.device)
                y_batch = y_batch.to(self.device)

                optimizer.zero_grad()
                y_hat = self.network(X_batch)
                loss = criterion(y_hat, y_batch)
                loss.backward()

                # Gradient clipping prevents exploding gradients in LSTM
                torch.nn.utils.clip_grad_norm_(
                    self.network.parameters(), max_norm=1.0
                )

                optimizer.step()
                train_loss_sum += loss.item()
                n_train_batches += 1

            avg_train_loss = train_loss_sum / max(n_train_batches, 1)
            self.train_losses.append(avg_train_loss)

            # ── Validation phase ─────────────────────────────
            self.network.eval()
            val_loss_sum = 0.0
            n_val_batches = 0

            with torch.no_grad():
                for X_batch, y_batch in val_loader:
                    X_batch = X_batch.to(self.device)
                    y_batch = y_batch.to(self.device)
                    y_hat = self.network(X_batch)
                    loss = criterion(y_hat, y_batch)
                    val_loss_sum += loss.item()
                    n_val_batches += 1

            avg_val_loss = val_loss_sum / max(n_val_batches, 1)
            self.val_losses.append(avg_val_loss)

            # ── FIX: Manual LR logging since verbose is removed ──
            old_lr = optimizer.param_groups[0]['lr']
            scheduler.step(avg_val_loss)
            new_lr = optimizer.param_groups[0]['lr']
            if new_lr != old_lr:
                logger.info(f"Learning rate reduced: {old_lr:.6f} → {new_lr:.6f}")

            logger.info(
                f"Epoch {epoch:3d}/{self.max_epochs} — "
                f"Train Loss: {avg_train_loss:.4f} | "
                f"Val Loss: {avg_val_loss:.4f}"
            )

            # ── Early stopping check ─────────────────────────
            if avg_val_loss < best_val_loss:
                best_val_loss = avg_val_loss
                epochs_no_improve = 0
                self.best_epoch = epoch
                best_state_dict = {
                    k: v.cpu().clone() for k, v in self.network.state_dict().items()
                }
            else:
                epochs_no_improve += 1
                if epochs_no_improve >= self.patience:
                    logger.info(
                        f"Early stopping at epoch {epoch} "
                        f"(best epoch: {self.best_epoch})"
                    )
                    break

        # Restore best weights
        if best_state_dict is not None:
            self.network.load_state_dict(best_state_dict)
            self.network = self.network.to(self.device)

        self.is_fitted = True

        # Compute final metrics using sequential prediction
        logger.info("Computing final metrics on training set...")
        y_pred_train = self._predict_from_dataset(X_train, y_train)
        # Align arrays (sequences lose first seq_length elements)
        y_train_aligned = y_train[self.seq_length:]
        self.train_metrics = compute_regression_metrics(
            y_train_aligned, y_pred_train, MODEL_NAME, "train"
        )

        y_pred_val = self._predict_from_dataset(X_val, y_val)
        y_val_aligned = y_val[self.seq_length:]
        self.val_metrics = compute_regression_metrics(
            y_val_aligned, y_pred_val, MODEL_NAME, "val"
        )

        logger.success(
            f"{MODEL_NAME} training complete — "
            f"Best epoch={self.best_epoch} | "
            f"Val MAE={self.val_metrics['mae']:.2f} | "
            f"Val R²={self.val_metrics['r2']:.4f}"
        )
        return self

    def _predict_from_dataset(
        self, X: np.ndarray, y: np.ndarray
    ) -> np.ndarray:
        """Run inference on full dataset using DataLoader."""
        dataset = TrafficSequenceDataset(X, y, self.seq_length)
        loader = DataLoader(dataset, batch_size=self.batch_size, shuffle=False, num_workers=0)

        self.network.eval()
        all_preds = []

        with torch.no_grad():
            for X_batch, _ in loader:
                X_batch = X_batch.to(self.device)
                preds = self.network(X_batch)
                all_preds.extend(preds.cpu().numpy().flatten().tolist())

        return np.clip(np.array(all_preds), 0, None)

    def predict(self, X: np.ndarray, y: np.ndarray) -> np.ndarray:
        """
        Public predict method.
        y is needed to build the sequence dataset (as dummy targets).
        """
        if not self.is_fitted:
            raise RuntimeError("Model not fitted.")
        return self._predict_from_dataset(X, y)

    def evaluate(
        self, X_test: np.ndarray, y_test: np.ndarray
    ) -> Tuple[Dict, np.ndarray]:
        """Evaluate on test set."""
        y_pred = self.predict(X_test, y_test)
        y_test_aligned = y_test[self.seq_length:]
        self.test_metrics = compute_regression_metrics(
            y_test_aligned, y_pred, MODEL_NAME, "test"
        )
        return self.test_metrics, y_pred, y_test_aligned

    def save(self) -> Path:
        """Save the full model object using torch.save."""
        if not self.is_fitted:
            raise RuntimeError("Cannot save unfitted model.")
        BASELINE_MODELS_DIR.mkdir(parents=True, exist_ok=True)
        torch.save(self, MODEL_FILE)
        logger.success(f"LSTM model saved: {MODEL_FILE}")
        return MODEL_FILE

    @classmethod
    def load(cls) -> "LSTMModel":
        if not MODEL_FILE.exists():
            raise FileNotFoundError(f"No saved LSTM model at: {MODEL_FILE}")
        # ── FIX: Added weights_only=False for PyTorch 2.0+ compatibility ──
        model = torch.load(MODEL_FILE, map_location="cpu", weights_only=False)
        logger.info(f"LSTM model loaded: {MODEL_FILE}")
        return model

    def save_metrics(self) -> Path:
        all_metrics = {
            "model_name": MODEL_NAME,
            "best_epoch": self.best_epoch,
            "seq_length": self.seq_length,
            "architecture": {
                "hidden_size": self.hidden_size,
                "hidden_size_2": self.hidden_size_2,
                "dropout": self.dropout,
            },
            "train": self.train_metrics,
            "val": self.val_metrics,
            "test": self.test_metrics,
            "train_loss_history": self.train_losses[-10:],
            "val_loss_history": self.val_losses[-10:],
        }
        BASELINE_MODELS_DIR.mkdir(parents=True, exist_ok=True)
        with open(METRICS_FILE, "w") as f:
            json.dump(all_metrics, f, indent=2, default=str)
        logger.info(f"Metrics saved: {METRICS_FILE}")
        return METRICS_FILE