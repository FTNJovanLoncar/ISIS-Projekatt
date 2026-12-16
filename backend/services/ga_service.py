import json
import random

import pandas as pd

from repositories import load_repository
from services.forecast_service import run_forecast
from services.training_service import MODEL_DIR, mape, train_model

GENES = {
    "model_type": ["mlp", "gru"],
    "hidden_layers": [1, 2, 3, 4],
    "neurons": [32, 64, 128, 256],
    "activation": ["relu", "elu", "gelu", "tanh"],
    "dropout": [0.0, 0.1, 0.2, 0.3],
    "learning_rate": [3e-4, 1e-3, 2e-3, 3e-3],
    "batch_size": [128, 256, 512],
    "loss": ["l1", "huber", "mse"],
    "gru_hidden": [16, 32, 64],
}
FIT_ORIGINS = ["2019-11-11", "2020-04-13", "2020-07-13", "2021-02-01"]
GA_EPOCHS = 40
TRAIN_START = "2018-01-01"

SEEDS = [   # ručno podešeni modeli ulaze u početnu populaciju
    {"model_type": "mlp", "hidden_layers": 3, "neurons": 128, "activation": "relu",
     "dropout": 0.1, "learning_rate": 1e-3, "batch_size": 256, "loss": "l1", "gru_hidden": 32},
    {"model_type": "gru", "hidden_layers": 2, "neurons": 128, "activation": "relu",
     "dropout": 0.1, "learning_rate": 1e-3, "batch_size": 256, "loss": "l1", "gru_hidden": 32},
]


def _normalize(ind):
    ind = dict(ind)
    if ind["model_type"] != "gru":
        ind["gru_hidden"] = 32          # neaktivan gen: fiksiran, da nema duplikata
    return ind


def _key(ind):
    return json.dumps(ind, sort_keys=True)


def _random(rng):
    return _normalize({g: rng.choice(v) for g, v in GENES.items()})


def _crossover(a, b, rng):
    return _normalize({g: rng.choice([a[g], b[g]]) for g in GENES})


def _mutate(ind, rng, p=0.25):
    return _normalize({g: (rng.choice(GENES[g]) if rng.random() < p else v) for g, v in ind.items()})


def _tournament(scored, rng, k=3):
    return min(rng.sample(scored, min(k, len(scored))), key=lambda t: t[0])[1]


def _fitness(session, ind, epochs, origins):
    hp = {**ind, "epochs": epochs, "val_days": 0}
    path = MODEL_DIR / "ga_tmp.pt"
    scores = []
    for origin in origins:
        o = pd.Timestamp(origin)
        train_model(session, TRAIN_START, o - pd.Timedelta(days=1), hp, model_path=path)
        pred, _ = run_forecast(session, o, 7, model_path=path, save=False)
        actual = load_repository.get_range(
            session, pred.index.min(), pred.index.max())["load"].reindex(pred.index)
        ok = actual.notna()
        scores.append(mape(actual[ok], pred["predicted_load"][ok]))
    return sum(scores) / len(scores)


def run_ga(session, pop_size=8, generations=4, epochs=GA_EPOCHS, origins=None, seed=0, progress=print):
    rng = random.Random(seed)
    origins = origins or FIT_ORIGINS
    cache = {}          # key -> (fitness, individual)
    history = []

    def evaluate(ind):
        k = _key(ind)
        if k not in cache:
            try:
                f = _fitness(session, ind, epochs, origins)
            except Exception as e:
                progress(f"   greška u evaluaciji: {e}")
                f = float("inf")
            cache[k] = (f, ind)
        return cache[k][0]

    population = (SEEDS + [_random(rng) for _ in range(pop_size)])[:pop_size]
    for gen in range(generations):
        scored = sorted(((evaluate(i), i) for i in population), key=lambda t: t[0])
        history.append([{"fitness": f, "hp": i} for f, i in scored])
        b = scored[0][1]
        progress(f"Generacija {gen + 1}/{generations}: najbolji MAPE = {scored[0][0]:.2f}% "
                 f"({b['model_type']}, {b['hidden_layers']}x{b['neurons']})")
        (MODEL_DIR / "ga_history.json").write_text(json.dumps(history, indent=2), encoding="utf-8")

        elite = [i for _, i in scored[:2]]
        children, tries = [], 0
        while len(children) < pop_size - len(elite) and tries < 300:
            tries += 1
            child = _mutate(_crossover(_tournament(scored, rng), _tournament(scored, rng), rng), rng)
            if _key(child) not in cache and child not in children:    # samo nove jedinke
                children.append(child)
        population = elite + children

    ranked = sorted(cache.values(), key=lambda t: t[0])
    best = [{"fitness": f, "hp": i} for f, i in ranked[:5] if f != float("inf")]
    (MODEL_DIR / "ga_best.json").write_text(json.dumps(best, indent=2), encoding="utf-8")
    return best