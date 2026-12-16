from pathlib import Path

import numpy as np
import pandas as pd
import torch

from repositories import forecast_repository, load_repository, weather_repository
from models_ml.networks import build_model
from services.feature_service import build_features, build_sequence
from services.training_service import MODEL_DIR
from services.model_service import active_model_paths

MAX_DAYS = 7


def load_checkpoint(model_path=None):
    path = Path(model_path) if model_path else MODEL_DIR / "mlp_model.pt"
    if not path.exists():
        raise FileNotFoundError("Model nije treniran. Pokrenite trening prije prognoze.")
    ckpt = torch.load(path, map_location="cpu")
    model = build_model(len(ckpt["features"]), ckpt["hp"])
    model.load_state_dict(ckpt["state_dict"])
    model.eval()
    return model, ckpt


def run_forecast(session, start_date, days, model_path=None, save=True):
    """model_path može biti jedna putanja ili lista (ansambl = prosjek prognoza)."""
    days = int(days)
    if not 1 <= days <= MAX_DAYS:
        raise ValueError("Broj dana mora biti između 1 i 7.")

    start = pd.Timestamp(start_date).normalize()
    index = pd.date_range(start, periods=days * 24, freq="h")

    load = load_repository.get_range(
        session, start - pd.Timedelta(days=28), start - pd.Timedelta(hours=1))["load"]
    weather = weather_repository.get_range(session, start - pd.Timedelta(days=29), index[-1])

    missing_w = index.difference(weather.index)
    if len(missing_w):
        raise ValueError(f"Nedostaju meteo podaci u bazi za {len(missing_w)} sati "
                         f"(od {missing_w.min()}). Uvezite meteorološki CSV.")

    X = build_features(load, weather, index)
    seq = build_sequence(load, weather, index)
    n_filled = int(X.isna().sum().sum())
    n_filled += int(np.isnan(seq).sum())
    base = X["lag_mean"].values
    if np.isnan(base).any():
        raise ValueError("Nedostaje istorijska potrošnja (prethodne sedmice) za izabrani datum.")

    if isinstance(model_path, (list, tuple)):
        paths = list(model_path)
    elif model_path:
        paths = [model_path]
    else:
        paths = active_model_paths()        # aktivni model(i) iz poslednjeg treninga
    
    preds = []
    for p in paths:
        model, ckpt = load_checkpoint(p)
        feats = ckpt["features"]
        Xm = X[feats].fillna(pd.Series(ckpt["x_mean"], index=feats))
        sq = np.where(np.isnan(seq), np.array(ckpt["s_mean"]), seq)
        xs = ((Xm.values - np.array(ckpt["x_mean"])) / np.array(ckpt["x_std"])).astype(np.float32)
        ss = ((sq - np.array(ckpt["s_mean"])) / np.array(ckpt["s_std"])).astype(np.float32)
        with torch.no_grad():
            out = model(torch.from_numpy(xs), torch.from_numpy(ss)).numpy().ravel()
        preds.append((out * ckpt["y_std"] + ckpt["y_mean"]) * base)

    result = pd.DataFrame({"predicted_load": np.mean(preds, axis=0)}, index=index)
    result.index.name = "datetime"
    if save:
        forecast_repository.save_forecast(session, result)
    return result, n_filled


def get_forecast(session, start_date, end_date):
    """Poslednja prognoza po satu + ostvarena potrošnja (za tabelu/grafik/poređenje)."""
    s = pd.Timestamp(start_date).normalize()
    e = pd.Timestamp(end_date).normalize() + pd.Timedelta(hours=23)
    f = forecast_repository.get_latest(session, s, e)
    a = load_repository.get_range(session, s, e)["load"].rename("actual_load")
    return f.join(a, how="left")


def export_forecast_csv(df: pd.DataFrame, path):
    pd.DataFrame({
        "Datum i vrijeme": df.index.strftime("%Y-%m-%d %H:%M:%S"),
        "Prognozirano opterećenje": df["predicted_load"].round(3).values,
    }).to_csv(path, index=False, encoding="utf-8-sig")


def fill_template(df: pd.DataFrame, template_path, out_path):
    """Popunjava kolonu Load u forecast_template.csv (format se ne mijenja)."""
    tpl = pd.read_csv(template_path, dtype=str)
    ts = pd.to_datetime(tpl["DateTime"], errors="coerce")
    mapped = ts.map(df["predicted_load"])
    if mapped.isna().any():
        if len(tpl) != len(df):
            raise ValueError("Obrazac i prognoza se ne poklapaju po broju redova.")
        print("UPOZORENJE: vremena iz obrasca nisu prepoznata, popunjavam po redoslijedu.")
        mapped = pd.Series(df["predicted_load"].values, index=tpl.index)
    tpl["Load"] = mapped.round(3).values
    tpl.to_csv(out_path, index=False)