import datetime as dt
from sqlalchemy import Boolean, DateTime, Float, Integer, func
from sqlalchemy.orm import Mapped, mapped_column
from db.database import Base



class LoadData(Base):
    __tablename__ = "load_data"
    datetime: Mapped[dt.datetime] = mapped_column(DateTime, primary_key=True)   # LoadData
    load: Mapped[float | None] = mapped_column(Float, nullable=True)
    imputed: Mapped[bool] = mapped_column(Boolean, default=False)


class WeatherData(Base):
    __tablename__ = "weather_data"
    datetime: Mapped[dt.datetime] = mapped_column(DateTime, primary_key=True)   # WeatherData
    temp: Mapped[float | None] = mapped_column(Float)
    feelslike: Mapped[float | None] = mapped_column(Float)
    dew: Mapped[float | None] = mapped_column(Float)
    humidity: Mapped[float | None] = mapped_column(Float)
    precip: Mapped[float | None] = mapped_column(Float)
    snow: Mapped[float | None] = mapped_column(Float)
    snowdepth: Mapped[float | None] = mapped_column(Float)
    windspeed: Mapped[float | None] = mapped_column(Float)
    winddir: Mapped[float | None] = mapped_column(Float)
    sealevelpressure: Mapped[float | None] = mapped_column(Float)
    cloudcover: Mapped[float | None] = mapped_column(Float)
    visibility: Mapped[float | None] = mapped_column(Float)
    cond_rain: Mapped[int | None] = mapped_column(Integer)
    cond_snow: Mapped[int | None] = mapped_column(Integer)


class Forecast(Base):
    """Više prognoza za isti sat je dozvoljeno; važi ona sa najnovijim created_at."""
    __tablename__ = "forecast"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    datetime: Mapped[dt.datetime] = mapped_column(DateTime, index=True)         # Forecast
    predicted_load: Mapped[float] = mapped_column(Float)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, server_default=func.now())