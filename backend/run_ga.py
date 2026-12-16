from db.database import SessionLocal
from services.ga_service import run_ga

with SessionLocal() as session:
    best = run_ga(session, pop_size=8, generations=4)

print("\nTop 5 konfiguracija:")
for b in best:
    print(f"{b['fitness']:.2f}%  {b['hp']}")