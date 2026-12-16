import pandas as pd

from db.database import SessionLocal
from repositories import load_repository
from services.forecast_service import run_forecast
from services.ga_service import SEEDS
from services.model_service import GA_PRESET
from services.training_service import MODEL_DIR, mape, train_model

ORIGINS = ["2019-02-04", "2019-07-15", "2019-09-16", "2020-01-13",
           "2020-10-05", "2021-05-10", "2021-08-24"]
GRU_SEEDS = [42, 1, 2]
rows = []

with SessionLocal() as s:
    for origin in ORIGINS:
        o = pd.Timestamp(origin)
        end = o - pd.Timedelta(days=1)

        gru_paths = []
        for sd in GRU_SEEDS:
            p = MODEL_DIR / f"eval2_gru_{sd}.pt"
            train_model(s, "2018-01-01", end, {**SEEDS[1], "epochs": 60, "seed": sd, "val_days": 0}, model_path=p)
            gru_paths.append(p)
        ga_paths = []
        for k, hp in enumerate(GA_PRESET):
            p = MODEL_DIR / f"eval2_ga_{k}.pt"
            train_model(s, "2018-01-01", end, {**hp, "val_days": 0}, model_path=p)
            ga_paths.append(p)

        idx = pd.date_range(o, periods=168, freq="h")
        actual = load_repository.get_range(s, idx.min(), idx.max())["load"].reindex(idx).values

        def fc(p):
            return run_forecast(s, o, 7, model_path=p, save=False)[0]["predicted_load"].values

        p_gru1, p_gru3, p_ga = fc(gru_paths[0]), fc(gru_paths), fc(ga_paths)
        preds = {
            "GRU (1 seed)": p_gru1,
            "GRU x3 seed": p_gru3,
            "GA ansambl": p_ga,
            "GA + GRU x3 (50/50)": (p_ga + p_gru3) / 2,
        }
        row = {"origin": origin}
        for name, p in preds.items():
            ok = ~(pd.isna(actual) | pd.isna(p))
            row[name] = mape(actual[ok], p[ok])
        rows.append(row)
        print({k: (round(v, 2) if k != "origin" else v) for k, v in row.items()}, flush=True)

df = pd.DataFrame(rows).set_index("origin")
print("\nMAPE po datumima (%):")
print(df.round(2).to_string())
print("\nProsek (%):")
print(df.mean().round(2).to_string())
df.to_csv(MODEL_DIR / "evaluation2.csv")