from config import LOAD_DIR, WEATHER_DIR
from db.database import SessionLocal, init_db
from repositories import load_repository, weather_repository
from services.import_service import import_load, import_weather

init_db()
with SessionLocal() as session:
    ls = import_load(session, sorted(LOAD_DIR.rglob("*.csv")))
    print("Load upisano:", ls["rows_written"])
    ws = import_weather(session, sorted(WEATHER_DIR.glob("*.csv")))
    print("Weather upisano:", ws["rows_written"])

    load = load_repository.get_range(session)
    weather = weather_repository.get_range(session)
    print("\nProvera iz baze:")
    print("load:", load.shape, "| NaN load:", int(load["load"].isna().sum()))
    print("weather:", weather.shape, "| NaN:", int(weather.isna().sum().sum()))