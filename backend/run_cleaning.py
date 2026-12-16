import json
from pathlib import Path

from config import LOAD_DIR, WEATHER_DIR
from services.cleaning_service import (
    read_load_files, clean_load, read_weather_files, clean_weather,
)

load, load_stats = clean_load(read_load_files(sorted(LOAD_DIR.rglob("*.csv"))))
weather, weather_stats = clean_weather(read_weather_files(sorted(WEATHER_DIR.glob("*.csv"))))

out = Path("output")
out.mkdir(exist_ok=True)
load.to_csv(out / "load_hourly_clean.csv")
weather.to_csv(out / "weather_hourly_clean.csv")

stats = {"load": load_stats, "weather": weather_stats}
(out / "cleaning_stats.json").write_text(
    json.dumps(stats, indent=2, default=str), encoding="utf-8")
print(json.dumps(stats, indent=2, default=str))

joined = load.join(weather, how="inner")
print("\nLoad period:   ", load.index.min(), "->", load.index.max())
print("Weather period:", weather.index.min(), "->", weather.index.max())
print("Zajednicki sati:", len(joined), "| sa NaN:", int(joined.isna().any(axis=1).sum()))