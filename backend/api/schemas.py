from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class Hyperparams(BaseModel):
    model_type: Literal["mlp", "gru"] = "mlp"
    hidden_layers: int = Field(3, ge=1, le=8)
    neurons: int = Field(128, ge=4, le=1024)
    activation: Literal["relu", "tanh", "elu", "gelu"] = "relu"
    dropout: float = Field(0.1, ge=0, lt=1)
    epochs: int = Field(60, ge=1, le=1000)
    batch_size: int = Field(256, ge=8, le=4096)
    learning_rate: float = Field(1e-3, gt=0, le=1)
    loss: Literal["l1", "mse", "huber"] = "l1"
    gru_hidden: int = Field(32, ge=4, le=256)


class TrainRequest(BaseModel):
    start_date: date
    end_date: date
    preset: Literal["custom", "ga_ensemble", "hybrid"] = "custom"
    hp: Hyperparams = Hyperparams()
    val_days: int = Field(0, ge=0, le=365)


class ForecastRequest(BaseModel):
    start_date: date
    days: int = Field(..., ge=1, le=7)       # najviše 7 dana