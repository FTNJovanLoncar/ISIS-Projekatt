import pandas as pd

from db.database import SessionLocal
from repositories import load_repository
from services.forecast_service import run_forecast
from services.training_service import MODEL_DIR, mape, train_model

BASE = dict(hidden_layers=3, neurons=128, activation="relu", dropout=0.1,
            epochs=60, batch_size=256, learning_rate=1e-3, val_days=0)
CONFIGS = {
    "mlp": dict(BASE, model_type="mlp"),
    "gru": dict(BASE, model_type="gru", hidden_layers=2),
}
ORIGINS = ["2019-07-15", "2020-01-13", "2020-07-13", "2021-02-01", "2021-08-24"]
scores = {"mlp": [], "gru": [], "ensemble": []}

with SessionLocal() as s:
    for origin in ORIGINS:
        o = pd.Timestamp(origin)
        paths, preds = {}, {}
        for name, hp in CONFIGS.items():
            paths[name] = MODEL_DIR / f"bt_{name}.pt"
            train_model(s, "2018-01-01", o - pd.Timedelta(days=1), hp, model_path=paths[name])
            preds[name], _ = run_forecast(s, o, 7, model_path=paths[name], save=False)
        preds["ensemble"], _ = run_forecast(s, o, 7, model_path=list(paths.values()), save=False)

        idx = preds["ensemble"].index
        actual = load_repository.get_range(s, idx.min(), idx.max())["load"].reindex(idx)
        ok = actual.notna()
        line = []
        for name, p in preds.items():
            m = mape(actual[ok], p["predicted_load"][ok])
            b = ((p["predicted_load"] - actual) / actual * 100)[ok].mean()
            scores[name].append(m)
            line.append(f"{name}={m:.2f}% (bias {b:+.1f}%)")
        print(origin, " | ".join(line))

        daily = (abs(actual - preds["ensemble"]["predicted_load"]) / actual * 100)
        daily = daily.groupby(idx.date).mean()
        print("   greška po danima (ensemble):", " ".join(f"{v:.1f}" for v in daily.values))

print("\nProsjek:", {k: round(sum(v) / len(v), 2) for k, v in scores.items()})