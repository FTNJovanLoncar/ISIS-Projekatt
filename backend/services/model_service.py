import json
from datetime import datetime

from services.training_service import MODEL_DIR, train_model

ACTIVE_DIR = MODEL_DIR / "active"
ACTIVE_FILE = MODEL_DIR / "active_models.json"

# tri najbolje konfiguracije iz genetskog algoritma (ocijenjene sa 40 epoha)
GA_PRESET = [
    dict(model_type="mlp", hidden_layers=2, neurons=128, activation="elu", dropout=0.0,
         learning_rate=0.002, batch_size=512, loss="mse", epochs=40),
    dict(model_type="mlp", hidden_layers=4, neurons=128, activation="elu", dropout=0.2,
         learning_rate=0.002, batch_size=512, loss="huber", epochs=40),
    dict(model_type="mlp", hidden_layers=3, neurons=128, activation="elu", dropout=0.2,
         learning_rate=0.002, batch_size=512, loss="huber", epochs=40),
]

GRU_CONFIG = dict(model_type="gru", hidden_layers=2, neurons=128, activation="relu",
                  dropout=0.1, learning_rate=0.001, batch_size=256, loss="l1",
                  gru_hidden=32, epochs=60)

HYBRID_PRESET = [dict(c) for c in GA_PRESET] + [dict(GRU_CONFIG, seed=s) for s in (42, 1, 2)]
PRESETS = {"ga_ensemble": GA_PRESET, "hybrid": HYBRID_PRESET}


def active_model_paths():
    if not ACTIVE_FILE.exists():
        raise FileNotFoundError("Model nije treniran. Pokrenite trening prije prognoze.")
    info = json.loads(ACTIVE_FILE.read_text(encoding="utf-8"))
    paths = [MODEL_DIR / p for p in info["models"]]
    if any(not p.exists() for p in paths):
        raise FileNotFoundError("Fajl modela nedostaje. Ponovite trening.")
    return paths


def active_model_info():
    if not ACTIVE_FILE.exists():
        return {"trained": False}
    return {"trained": True, **json.loads(ACTIVE_FILE.read_text(encoding="utf-8"))}


def train_and_activate(session, start, end, hp=None, preset="custom", val_days=0):
    configs = [dict(c) for c in PRESETS[preset]] if preset in PRESETS else [dict(hp or {})]
    ACTIVE_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    results = []
    for k, cfg in enumerate(configs):
        path = ACTIVE_DIR / f"{stamp}_{k}.pt"
        res = train_model(session, start, end, {**cfg, "val_days": val_days}, model_path=path)
        res["hp"] = cfg
        results.append(res)

    info = {                                   # aktivira se tek kad su svi modeli uspješno trenirani
        "models": [f"active/{stamp}_{k}.pt" for k in range(len(configs))],
        "preset": preset,
        "start_date": str(start), "end_date": str(end),
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "results": [{k: v for k, v in r.items() if k != "model_path"} for r in results],
    }
    ACTIVE_FILE.write_text(json.dumps(info, indent=2, default=str), encoding="utf-8")
    return info