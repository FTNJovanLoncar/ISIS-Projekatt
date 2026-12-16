import pandas as pd
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session
from db.models import LoadData
from db.database import query_df



def _records(df: pd.DataFrame):
    df = df.reset_index()
    df = df.astype(object).where(df.notna(), None)
    return df.to_dict("records")


def replace_range(session: Session, df: pd.DataFrame) -> int:
    """Briše postojeće redove u opsegu df-a i upisuje nove (idempotentan uvoz)."""
    session.execute(delete(LoadData).where(
        LoadData.datetime.between(df.index.min().to_pydatetime(), df.index.max().to_pydatetime())))
    session.bulk_insert_mappings(LoadData, _records(df))
    session.commit()
    return len(df)


def get_range(session: Session, start=None, end=None) -> pd.DataFrame:
    q = select(LoadData.datetime, LoadData.load, LoadData.imputed)
    if start is not None:
        q = q.where(LoadData.datetime >= start)
    if end is not None:
        q = q.where(LoadData.datetime <= end)
    return query_df(session, q.order_by(LoadData.datetime))

def get_bounds(session: Session):
    lo, hi = session.execute(select(func.min(LoadData.datetime), func.max(LoadData.datetime))
                             .where(LoadData.load.isnot(None))).one()
    return {"min": lo, "max": hi}