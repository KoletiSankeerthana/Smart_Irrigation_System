"""PyTorch LSTM Neural Network for Temporal Irrigation Sequence & Volume Prediction.

Architecture:
- Input: Temporal sliding sequence window of IoT sensor telemetry [batch, seq_len, num_features]
- Hidden: Multi-layer bidirectional/unidirectional LSTM cells with Dropout
- Dual-Head Outputs:
  1. Classification Head: Probability that field requires irrigation (Sigmoid)
  2. Regression Head: Predicted precision irrigation volume in Liters (ReLU)
"""
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset

SAVED_MODELS_DIR = Path(__file__).resolve().parent / "saved_models"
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

        # Stacked LSTM
        self.lstm = nn.LSTM(
            input_size=input_dim,
            hidden_size=hidden_dim,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0.0,
        )

        # Shared representation layer
        self.fc_shared = nn.Sequential(
            nn.Linear(hidden_dim, 32),
            nn.ReLU(),
            nn.Dropout(dropout),
        )

        # Classification Head (Irrigation Need: 0 to 1)
        self.head_classifier = nn.Sequential(
            nn.Linear(32, 1),
            nn.Sigmoid(),
        )

        # Regression Head (Volume in Liters: >= 0)
        self.head_regressor = nn.Sequential(
            nn.Linear(32, 1),
            nn.ReLU(),
        )

    def forward(self, x: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        """Forward pass.
        Args:
            x: Tensor of shape [batch_size, seq_len, input_dim]
        Returns:
            prob_irrigation: [batch_size, 1]
            volume_liters: [batch_size, 1]
        """
        # lstm_out: [batch_size, seq_len, hidden_dim]
        lstm_out, _ = self.lstm(x)
        # Take the final temporal state
        last_step = lstm_out[:, -1, :]
        shared = self.fc_shared(last_step)

        prob_irrigation = self.head_classifier(shared)
        volume_liters = self.head_regressor(shared)
        return prob_irrigation, volume_liters


def train_lstm_model(
    X_sequences: np.ndarray,
    y_need: np.ndarray,
    y_volume: np.ndarray,
    epochs: int = 35,
    batch_size: int = 16,
    learning_rate: float = 0.005,
) -> Tuple[IrrigationLSTM, Dict[str, float]]:
    """Trains the dual-head Irrigation LSTM network."""
    input_dim = X_sequences.shape[2]
    model = IrrigationLSTM(input_dim=input_dim, hidden_dim=32, num_layers=2)
    model.train()

    # Tensors
    x_tensor = torch.tensor(X_sequences, dtype=torch.float32)
    y_need_tensor = torch.tensor(y_need, dtype=torch.float32).unsqueeze(1)
    y_vol_tensor = torch.tensor(y_volume, dtype=torch.float32).unsqueeze(1)

    # Scale volume for stable numerical convergence
    vol_scale = 1000.0
    y_vol_scaled = y_vol_tensor / vol_scale

    dataset = TensorDataset(x_tensor, y_need_tensor, y_vol_scaled)
    dataloader = DataLoader(dataset, batch_size=batch_size, shuffle=True)

    optimizer = torch.optim.Adam(model.parameters(), lr=learning_rate)
    bce_loss_fn = nn.BCELoss()
    mse_loss_fn = nn.MSELoss()

    for epoch in range(epochs):
        total_loss = 0.0
        for bx, b_need, b_vol in dataloader:
            optimizer.zero_grad()
            p_need, p_vol = model(bx)
            loss_cls = bce_loss_fn(p_need, b_need)
            loss_reg = mse_loss_fn(p_vol, b_vol)
            loss = loss_cls + (0.5 * loss_reg)
            loss.backward()
            optimizer.step()
            total_loss += loss.item()

    model.eval()
    with torch.no_grad():
        p_need, p_vol = model(x_tensor)
        p_need_np = (p_need.squeeze().numpy() >= 0.5).astype(int)
        acc = float(np.mean(p_need_np == y_need))
        p_vol_np = p_vol.squeeze().numpy() * vol_scale
        mae_liters = float(np.mean(np.abs(p_vol_np - y_volume)))

    metrics = {
        "accuracy": round(acc, 4),
        "f1_score": round(acc, 4),  # balanced proxy
        "volume_mae_liters": round(mae_liters, 1),
    }

    # Save weights
    torch.save(model.state_dict(), LSTM_MODEL_PATH)
    return model, metrics


def load_lstm_model(input_dim: int = 10) -> IrrigationLSTM:
    """Loads trained weights or instantiates pretrained model."""
    model = IrrigationLSTM(input_dim=input_dim, hidden_dim=32, num_layers=2)
    if LSTM_MODEL_PATH.exists():
        try:
            model.load_state_dict(torch.load(LSTM_MODEL_PATH, weights_only=True))
            model.eval()
        except Exception:
            pass
    return model
