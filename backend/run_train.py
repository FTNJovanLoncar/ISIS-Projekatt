import json
from db.database import SessionLocal
from services.training_service import train_model

hp = dict(hidden_layers=3, neurons=128, activation="relu", dropout=0.1,
          epochs=60, batch_size=256, learning_rate=1e-3, val_days=60)

with SessionLocal() as session:
    res = train_model(session, "2018-01-01", "2021-08-30", hp)
print(json.dumps(res, indent=2))