import pandas as pd

from db.database import SessionLocal
from repositories import load_repository
from services.forecast_service import run_forecast
from services.ga_service import SEEDS
from services.model_service import GA_PRESET
from services.training_service import MODEL_DIR, mape, train_model

# nijedan od ovih datuma GA nije koristio u pretrazi; poslednji je najsličniji odbrani
ORIGINS = ["2019-02-04", "2019-07-15", "2019-09-16", "2020-01-13",
           "2020-10-05", "2021-05-10", "2021-08-24"]

MANUAL = {"MLP": dict(SEEDS[0], epochs=60), "GRU": dict(SEEDS[1], epochs=60)}
rows = []

with SessionLocal() as s:
    for origin in ORIGINS:
        o = pd.Timestamp(origin)
        end = o - pd.Timedelta(days=1)

        paths = {}
        for name, hp in MANUAL.items():
            paths[name] = MODEL_DIR / f"eval_{name}.pt"
            train_model(s, "2018-01-01", end, {**hp, "val_days": 0}, model_path=paths[name])
        ga_paths = []
        for k, hp in enumerate(GA_PRESET):
            p = MODEL_DIR / f"eval_ga_{k}.pt"
            train_model(s, "2018-01-01", end, {**hp, "val_days": 0}, model_path=p)
            ga_paths.append(p)

        idx = pd.date_range(o, periods=168, freq="h")
        load = load_repository.get_range(s, idx.min() - pd.Timedelta(hours=168), idx.max())["load"]
        actual = load.reindex(idx).values

        def forecast(p):
            return run_forecast(s, o, 7, model_path=p, save=False)[0]["predicted_load"].values

        preds = {
            "Naivna (lag-168)": load.reindex(idx - pd.Timedelta(hours=168)).values,
            "MLP": forecast(paths["MLP"]),
            "GRU": forecast(paths["GRU"]),
            "MLP+GRU": forecast([paths["MLP"], paths["GRU"]]),
            "GA ansambl": forecast(ga_paths),
        }

        row = {"origin": origin}
        for name, p in preds.items():
            ok = ~(pd.isna(actual) | pd.isna(p))
            row[name] = mape(actual[ok], p[ok])
        rows.append(row)
        print({k: (round(v, 2) if k != "origin" else v) for k, v in row.items()}, flush=True)

df = pd.DataFrame(rows).set_index("origin")
mean = df.mean()
summary = pd.DataFrame({"MAPE (%)": mean.round(2), "Tačnost (100 - MAPE) %": (100 - mean).round(2)})

print("\nMAPE po datumima (%):")
print(df.round(2).to_string())
print("\nProsek:")
print(summary.to_string())

df.to_csv(MODEL_DIR / "evaluation.csv")