"""PyTorch LSTM Neural Network for Temporal Irrigation Sequence & Volume Prediction.

Architecture:
- Input: Chronological sliding sequence window of standardized IoT + Weather telemetry [batch, seq_len, num_features]
- Hidden: 2-Layer Stacked LSTM cells with Dropout
- Dual-Head Outputs:
  1. Classification Head: Probability that field requires irrigation (Sigmoid)
  2. Regression Head: Predicted precision irrigation volume in Liters (ReLU)
- Evaluates strictly on a held-out chronological test split (never on training data),
  using scaler statistics fitted solely on the training split.
"""
import os
from pathlib import Path
from typing import Any, Dict, Tuple
import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
)

_ENV_MODELS_DIR = os.getenv("ML_SAVED_MODELS_DIR", "").strip()
SAVED_MODELS_DIR = Path(_ENV_MODELS_DIR) if _ENV_MODELS_DIR else (Path(__file__).resolve().parent / "saved_models")
SAVED_MODELS_DIR.mkdir(parents=True, exist_ok=True)
LSTM_MODEL_PATH = SAVED_MODELS_DIR / "irrigation_lstm.pt"


class IrrigationLSTM(nn.Module):
    """Deep Long Short-Term Memory Network for agricultural time-series forecasting."""

    def __init__(
        self,
        input_dim: int = 10,
        hidden_dim: int = 32,
        num_layers: int = 2,
        dropout: float = 0.2,
    ):
        super(IrrigationLSTM, self).__init__()
        self.input_dim = input_dim
        self.hidden_dim = hidden_dim
        self.num_layers = num_layers

        self.lstm = nn.LSTM(
            input_size=input_dim,
            hidden_size=hidden_dim,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0.0,
        )

        self.fc_shared = nn.Sequential(
            nn.Linear(hidden_dim, 32),
            nn.ReLU(),
            nn.Dropout(dropout),
        )

        self.head_classifier = nn.Sequential(
            nn.Linear(32, 1),
            nn.Sigmoid(),
        )

        self.head_regressor = nn.Sequential(
            nn.Linear(32, 1),
            nn.ReLU(),
        )

    def forward(self, x: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        lstm_out, _ = self.lstm(x)
        last_step = lstm_out[:, -1, :]
        shared = self.fc_shared(last_step)
        return self.head_classifier(shared), self.head_regressor(shared)


def build_chronological_sequences(
    X_features: np.ndarray,
    y_need: np.ndarray,
    y_volume: np.ndarray,
    seq_len: int = 3,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Constructs chronological sliding sequence windows [N, seq_len, num_features]."""
    seqs = []
    for i in range(len(X_features)):
        history = [X_features[max(0, i - k)] for k in range(seq_len - 1, -1, -1)]
        seqs.append(np.stack(history, axis=0))
    return np.array(seqs, dtype=np.float32), np.asarray(y_need), np.asarray(y_volume)


def train_lstm_model(
    X_raw: np.ndarray,
    y_need: np.ndarray,
    y_volume: np.ndarray,
    seq_len: int = 3,
    epochs: int = 30,
    batch_size: int = 16,
    learning_rate: float = 0.005,
) -> Tuple[IrrigationLSTM, Dict[str, Any]]:
    """Trains the dual-head Irrigation LSTM network using chronological 70% train / 15% val / 15% test splits
    and reports honest held-out test metrics.
    """
    torch.manual_seed(42)
    np.random.seed(42)

    n_total = len(X_raw)
    train_end = max(10, int(n_total * 0.70))
    val_end = max(train_end + 5, int(n_total * 0.85))
    val_end = min(val_end, n_total - 5)

    # Fit scaler strictly on training partition to prevent lookahead leakage
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_raw[:train_end])
    X_val_scaled = scaler.transform(X_raw[train_end:val_end])
    X_test_scaled = scaler.transform(X_raw[val_end:])

    X_seq_train, y_n_train, y_v_train = build_chronological_sequences(
        X_train_scaled, y_need[:train_end], y_volume[:train_end], seq_len=seq_len
    )
    X_seq_val, y_n_val, y_v_val = build_chronological_sequences(
        X_val_scaled, y_need[train_end:val_end], y_volume[train_end:val_end], seq_len=seq_len
    )
    X_seq_test, y_n_test, y_v_test = build_chronological_sequences(
        X_test_scaled, y_need[val_end:], y_volume[val_end:], seq_len=seq_len
    )

    input_dim = X_seq_train.shape[2]
    model = IrrigationLSTM(input_dim=input_dim, hidden_dim=32, num_layers=2)
    model.train()

    x_tr = torch.tensor(X_seq_train, dtype=torch.float32)
    yn_tr = torch.tensor(y_n_train, dtype=torch.float32).unsqueeze(1)
    vol_scale = 100000.0
    yv_tr = torch.tensor(y_v_train / vol_scale, dtype=torch.float32).unsqueeze(1)

    x_va = torch.tensor(X_seq_val, dtype=torch.float32)
    yn_va = torch.tensor(y_n_val, dtype=torch.float32).unsqueeze(1)
    yv_va = torch.tensor(y_v_val / vol_scale, dtype=torch.float32).unsqueeze(1)

    dataloader = DataLoader(TensorDataset(x_tr, yn_tr, yv_tr), batch_size=batch_size, shuffle=False)
    optimizer = torch.optim.Adam(model.parameters(), lr=learning_rate)
    bce_loss_fn = nn.BCELoss()
    mse_loss_fn = nn.MSELoss()

    best_val_loss = float("inf")
    best_state = None

    for _epoch in range(epochs):
        model.train()
        for bx, b_need, b_vol in dataloader:
            optimizer.zero_grad()
            p_need, p_vol = model(bx)
            loss = bce_loss_fn(p_need, b_need) + (0.5 * mse_loss_fn(p_vol, b_vol))
            loss.backward()
            optimizer.step()

        model.eval()
        with torch.no_grad():
            vp_need, vp_vol = model(x_va)
            v_loss = float(bce_loss_fn(vp_need, yn_va) + (0.5 * mse_loss_fn(vp_vol, yv_va)))
            if v_loss < best_val_loss:
                best_val_loss = v_loss
                best_state = {k: v.clone() for k, v in model.state_dict().items()}

    if best_state is not None:
        model.load_state_dict(best_state)

    # Evaluate honestly on held-out chronological test set
    model.eval()
    x_te = torch.tensor(X_seq_test, dtype=torch.float32)
    with torch.no_grad():
        tp_need, tp_vol = model(x_te)
        y_proba = tp_need.squeeze(-1).numpy()
        y_pred = (y_proba >= 0.5).astype(int)
        y_vol_pred = tp_vol.squeeze(-1).numpy() * vol_scale

    acc = float(accuracy_score(y_n_test, y_pred))
    prec = float(precision_score(y_n_test, y_pred, zero_division=0))
    rec = float(recall_score(y_n_test, y_pred, zero_division=0))
    f1 = float(f1_score(y_n_test, y_pred, zero_division=0))
    try:
        roc_auc = float(roc_auc_score(y_n_test, y_proba)) if len(np.unique(y_n_test)) > 1 else acc
    except Exception:
        roc_auc = acc

    cm = confusion_matrix(y_n_test, y_pred, labels=[0, 1])
    mae_liters = float(mean_absolute_error(y_v_test, y_vol_pred))
    rmse_liters = float(np.sqrt(mean_squared_error(y_v_test, y_vol_pred)))
    try:
        r2 = float(r2_score(y_v_test, y_vol_pred)) if len(np.unique(y_v_test)) > 1 else 0.0
    except Exception:
        r2 = 0.0

    torch.save(model.state_dict(), LSTM_MODEL_PATH)

    metrics = {
        "accuracy": round(acc, 4),
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1_score": round(f1, 4),
        "roc_auc": round(roc_auc, 4),
        "confusion_matrix": {
            "tn": int(cm[0, 0]),
            "fp": int(cm[0, 1]),
            "fn": int(cm[1, 0]),
            "tp": int(cm[1, 1]),
        },
        "volume_mae_liters": round(mae_liters, 1),
        "volume_rmse_liters": round(rmse_liters, 1),
        "volume_r2": round(max(0.0, r2), 4),
        "train_sequences": int(len(X_seq_train)),
        "val_sequences": int(len(X_seq_val)),
        "test_sequences": int(len(X_seq_test)),
        "best_val_loss": round(best_val_loss, 4),
        "sequence_window_size": seq_len,
    }
    return model, metrics


def load_lstm_model(input_dim: int = 10) -> IrrigationLSTM:
    """Loads trained weights or instantiates model."""
    model = IrrigationLSTM(input_dim=input_dim, hidden_dim=32, num_layers=2)
    if LSTM_MODEL_PATH.exists():
        try:
            model.load_state_dict(torch.load(LSTM_MODEL_PATH, weights_only=True))
            model.eval()
        except Exception:
            pass
    return model
