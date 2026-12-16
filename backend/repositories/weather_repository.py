import pandas as pd
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session
from db.models import WeatherData
from db.database import query_df


def replace_range(session: Session, df: pd.DataFrame) -> int:
    session.execute(delete(WeatherData).where(
        WeatherData.datetime.between(df.index.min().to_pydatetime(), df.index.max().to_pydatetime())))
    d = df.reset_index()
    d = d.astype(object).where(d.notna(), None)
    session.bulk_insert_mappings(WeatherData, d.to_dict("records"))
    session.commit()
    return len(df)


def get_range(session: Session, start=None, end=None) -> pd.DataFrame:
    q = select(*WeatherData.__table__.columns)
    if start is not None:
        q = q.where(WeatherData.datetime >= start)
    if end is not None:
        q = q.where(WeatherData.datetime <= end)
    return query_df(session, q.order_by(WeatherData.datetime))

def get_bounds(session: Session):
    lo, hi = session.execute(select(func.min(WeatherData.datetime), func.max(WeatherData.datetime))).one()
    return {"min": lo, "max": hi}