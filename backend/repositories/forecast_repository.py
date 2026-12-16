from datetime import datetime
import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from db.models import Forecast
from db.database import query_df


def save_forecast(session: Session, df: pd.DataFrame) -> datetime:
    """df: indeks = datetime, kolona 'predicted_load'."""
    created = datetime.now()
    rows = [{"datetime": t.to_pydatetime(), "predicted_load": float(v), "created_at": created}
            for t, v in df["predicted_load"].items()]
    session.bulk_insert_mappings(Forecast, rows)
    session.commit()
    return created


def get_latest(session: Session, start, end) -> pd.DataFrame:
    """Za svaki sat vraća poslednju izvršenu prognozu."""
    latest = (select(Forecast.datetime, func.max(Forecast.created_at).label("mc"))
              .where(Forecast.datetime.between(start, end))
              .group_by(Forecast.datetime).subquery())
    q = (select(Forecast.datetime, Forecast.predicted_load)
         .join(latest, (Forecast.datetime == latest.c.datetime) & (Forecast.created_at == latest.c.mc))
         .order_by(Forecast.datetime))
    return query_df(session, q)