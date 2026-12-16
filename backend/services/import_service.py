from sqlalchemy.orm import Session
from repositories import load_repository, weather_repository
from services.cleaning_service import (
    clean_load, clean_weather, read_load_files, read_weather_files,
)


def import_load(session: Session, files) -> dict:
    hourly, stats = clean_load(read_load_files(files))
    stats["rows_written"] = load_repository.replace_range(session, hourly)
    return stats


def import_weather(session: Session, files) -> dict:
    hourly, stats = clean_weather(read_weather_files(files))
    stats["rows_written"] = weather_repository.replace_range(session, hourly)
    return stats