import os
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
import pandas as pd

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///isis.db")
_connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, future=True, connect_args=_connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False)


class Base(DeclarativeBase):
    pass


def init_db():
    from db import models  # noqa: F401  (registruje tabele)
    Base.metadata.create_all(engine)

def query_df(session, query) -> pd.DataFrame:
    """Izvrši SQLAlchemy select i vrati DataFrame (indeks = datetime)."""
    result = session.execute(query)
    df = pd.DataFrame([tuple(r) for r in result.all()], columns=list(result.keys()))
    df["datetime"] = pd.to_datetime(df["datetime"])
    return df.set_index("datetime")