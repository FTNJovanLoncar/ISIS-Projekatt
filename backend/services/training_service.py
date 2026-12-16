from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

from models_ml.networks import build_model
from repositories import load_repository, weather_repository
from services.feature_service import build_features, build_sequence

MODEL_DIR = Path(__file__).resolve().parents[1] / "saved_models"
LOSSES = {"mse": nn.MSELoss, "l1": nn.L1Loss, "huber": nn.SmoothL1Loss}

DEFAULT_HP = dict(model_type="mlp", hidden_layers=3, neurons=128, activation="relu",
                  dropout=0.1, gru_hidden=32, epochs=60, batch_size=256,
                  learning_rate=1e-3, val_days=60, seed=42, loss="l1")


def mape(y, p):
    y, p = np.asarray(y, dtype=float), np.asarray(p, dtype=float)
    return float(np.mean(np.abs(y - p) / y) * 100)


def train_model(session, start, end, hp=None, model_path=None) -> dict:
    hp = {**DEFAULT_HP, **(hp or {})}
    torch.manual_seed(int(hp["seed"]))
    np.random.seed(int(hp["seed"]))

    t0 = pd.Timestamp(start).normalize()
    t1 = pd.Timestamp(end).normalize() + pd.Timedelta(hours=23)
    load = load_repository.get_range(session, t0 - pd.Timedelta(days=28), t1)["load"]
    weather = weather_repository.get_range(session, t0 - pd.Timedelta(days=29), t1)

    index = pd.date_range(t0, t1, freq="h")
    X = build_features(load, weather, index)
    seq = build_sequence(load, weather, index)
    y = load.reindex(index)

    ok = X.notna().all(axis=1).values & y.notna().values & ~np.isnan(seq).any(axis=(1, 2))
    X, seq, y_act = X[ok], seq[ok], y.values[ok]
    base = X["lag_mean"].values            # nivo iz istorije
    yv = y_act / base                      # cilj: relativna potrošnja
    if len(X) < 500:
        raise ValueError("Premalo validnih uzoraka u izabranom opsegu.")

    val_days = int(hp["val_days"])
    if val_days > 0:
        cut = t1.normalize() - pd.Timedelta(days=val_days - 1)
        is_val = np.asarray(X.index >= cut)
    else:
        is_val = np.zeros(len(X), dtype=bool)
    tr = ~is_val

    feats = list(X.columns)
    x_mean = X.values[tr].mean(axis=0)
    x_std = X.values[tr].std(axis=0, ddof=1)
    x_std[x_std == 0] = 1.0
    s_mean = seq[tr].mean(axis=(0, 1))
    s_std = seq[tr].std(axis=(0, 1))
    s_std[s_std == 0] = 1.0
    y_mean, y_std = float(yv[tr].mean()), float(yv[tr].std())

    def tensors(mask):
        xs = ((X.values[mask] - x_mean) / x_std).astype(np.float32)
        ss = ((seq[mask] - s_mean) / s_std).astype(np.float32)
        ys = ((yv[mask] - y_mean) / y_std).astype(np.float32)
        return torch.from_numpy(xs), torch.from_numpy(ss), torch.from_numpy(ys).unsqueeze(1)

    xt, st, yt = tensors(tr)
    loader = DataLoader(TensorDataset(xt, st, yt), batch_size=int(hp["batch_size"]), shuffle=True)

    model = build_model(len(feats), hp)
    opt = torch.optim.Adam(model.parameters(), lr=float(hp["learning_rate"]))
    loss_fn = LOSSES[hp.get("loss", "l1")]()

    last_loss = None
    for _ in range(int(hp["epochs"])):
        model.train()
        total = 0.0
        for xb, sb, yb in loader:
            opt.zero_grad()
            loss = loss_fn(model(xb, sb), yb)
            loss.backward()
            opt.step()
            total += loss.item() * len(xb)
        last_loss = total / len(xt)

    result = {"model_type": hp["model_type"], "n_train": int(tr.sum()),
              "n_val": int(is_val.sum()), "final_train_loss": last_loss}
    if is_val.any():
        model.eval()
        xv, sv, _ = tensors(is_val)
        with torch.no_grad():
            pred = (model(xv, sv).numpy().ravel() * y_std + y_mean) * base[is_val]
        result["val_mape"] = mape(y_act[is_val], pred)
        result["naive_lag168_mape"] = mape(y_act[is_val], (X["lag_168"].values * base)[is_val])

    path = Path(model_path) if model_path else MODEL_DIR / f"{hp['model_type']}_model.pt"
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save({
        "state_dict": model.state_dict(), "hp": hp, "features": feats,
        "x_mean": x_mean.tolist(), "x_std": x_std.tolist(),
        "s_mean": s_mean.tolist(), "s_std": s_std.tolist(),
        "y_mean": y_mean, "y_std": y_std,
        "trained_on": [str(t0), str(t1)], "created_at": datetime.now().isoformat(),
    }, path)
    result["model_path"] = str(path)
    return result