import json

import pandas as pd

from db.database import SessionLocal
from repositories import load_repository
from services.forecast_service import run_forecast
from services.ga_service import GA_EPOCHS, SEEDS
from services.training_service import MODEL_DIR, mape, train_model

HOLDOUT = ["2019-07-15", "2020-01-13", "2021-08-24"]    # GA ih nikad ne vidi

top = json.loads((MODEL_DIR / "ga_best.json").read_text(encoding="utf-8"))[:3]
GA_CFG = [dict(c["hp"], epochs=GA_EPOCHS) for c in top]
BASE_CFG = [dict(h, epochs=60) for h in SEEDS]


def ensemble_mape(s, o, configs, prefix):
    paths = []
    for k, hp in enumerate(configs):
        p = MODEL_DIR / f"{prefix}_{k}.pt"
        train_model(s, "2018-01-01", o - pd.Timedelta(days=1), {**hp, "val_days": 0}, model_path=p)
        paths.append(p)
    pred, _ = run_forecast(s, o, 7, model_path=paths, save=False)
    actual = load_repository.get_range(s, pred.index.min(), pred.index.max())["load"].reindex(pred.index)
    ok = actual.notna()
    return mape(actual[ok], pred["predicted_load"][ok])


ga_res, base_res = [], []
with SessionLocal() as s:
    for origin in HOLDOUT:
        o = pd.Timestamp(origin)
        g = ensemble_mape(s, o, GA_CFG, "ev_ga")
        b = ensemble_mape(s, o, BASE_CFG, "ev_base")
        ga_res.append(g)
        base_res.append(b)
        print(f"{origin}: GA ansambl = {g:.2f}%  |  ručni MLP+GRU ansambl = {b:.2f}%")

print(f"\nProsjek: GA = {sum(ga_res) / 3:.2f}%  |  ručni = {sum(base_res) / 3:.2f}%")