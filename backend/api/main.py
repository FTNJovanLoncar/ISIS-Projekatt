import shutil
import tempfile
from datetime import date
from pathlib import Path

import pandas as pd
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from api.schemas import ForecastRequest, TrainRequest
from db.database import SessionLocal, init_db
from repositories import load_repository, weather_repository
from services import forecast_service, import_service, model_service

BASE = Path(__file__).resolve().parents[1]
LOAD_STAGE = BASE / "uploads" / "load_stage"
EXPORT_DIR = BASE / "exports"

init_db()
app = FastAPI(title="ISIS – prognoza potrošnje")
app.add_middleware(CORSMiddleware,
                   allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"])


def get_session():
    with SessionLocal() as s:
        yield s


def _save_uploads(files, dest: Path):
    dest.mkdir(parents=True, exist_ok=True)
    saved = []
    for f in files:
        name = Path(f.filename or "").name
        if not name.lower().endswith(".csv"):
            continue
        with open(dest / name, "wb") as out:
            shutil.copyfileobj(f.file, out)
        saved.append(dest / name)
    return saved


def _rows(df: pd.DataFrame):
    rows = []
    for t, r in df.iterrows():
        actual = r.get("actual_load")
        rows.append({
            "datetime": t.strftime("%Y-%m-%d %H:%M:%S"),
            "predicted": round(float(r["predicted_load"]), 3),
            "actual": None if actual is None or pd.isna(actual) else round(float(actual), 3),
        })
    return rows


# ------------------------------------------------------------------ uvoz
@app.post("/api/import/load/stage")
def stage_load(files: list[UploadFile] = File(...)):
    return {"staged": len(_save_uploads(files, LOAD_STAGE))}


@app.post("/api/import/load/commit")
def commit_load(session=Depends(get_session)):
    files = sorted(LOAD_STAGE.glob("*.csv"))
    if not files:
        raise HTTPException(400, "Nema izabranih fajlova.")
    try:
        return import_service.import_load(session, files)
    except (ValueError, KeyError) as e:
        raise HTTPException(400, f"Neispravan format fajla: {e}")
    finally:
        shutil.rmtree(LOAD_STAGE, ignore_errors=True)


@app.post("/api/import/weather")
def import_weather(files: list[UploadFile] = File(...), session=Depends(get_session)):
    tmp = Path(tempfile.mkdtemp())
    try:
        saved = _save_uploads(files, tmp)
        if not saved:
            raise HTTPException(400, "Nema izabranih CSV fajlova.")
        return import_service.import_weather(session, sorted(saved))
    except (ValueError, KeyError) as e:
        raise HTTPException(400, f"Neispravan format fajla: {e}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


@app.get("/api/data/range")
def data_range(session=Depends(get_session)):
    return {"load": load_repository.get_bounds(session),
            "weather": weather_repository.get_bounds(session)}


# ------------------------------------------------------------------ trening
@app.post("/api/train")
def train(req: TrainRequest, session=Depends(get_session)):
    if req.end_date < req.start_date:
        raise HTTPException(400, "Krajnji datum je prije početnog.")
    try:
        info = model_service.train_and_activate(
            session, req.start_date, req.end_date, req.hp.model_dump(), req.preset, req.val_days)
    except (ValueError, FileNotFoundError) as e:
        raise HTTPException(400, str(e))
    return {"message": "Trening uspješno izvršen", **info}


@app.get("/api/model/status")
def model_status():
    return model_service.active_model_info()


# ------------------------------------------------------------------ prognoza
@app.post("/api/forecast")
def forecast(req: ForecastRequest, session=Depends(get_session)):
    try:
        out, _ = forecast_service.run_forecast(session, req.start_date, req.days)
    except (ValueError, FileNotFoundError) as e:
        raise HTTPException(400, str(e))
    EXPORT_DIR.mkdir(exist_ok=True)
    fname = f"prognoza_{req.start_date:%Y%m%d}_{req.days}d.csv"
    forecast_service.export_forecast_csv(out, EXPORT_DIR / fname)
    return {"message": "Prognoza uspješno izvršena", "export_file": fname, "rows": _rows(out)}


@app.get("/api/forecast")
def get_forecast(start: date, end: date, session=Depends(get_session)):
    df = forecast_service.get_forecast(session, start, end)
    both = df.dropna()
    mape = None
    if len(both):
        mape = round(float((abs(both["actual_load"] - both["predicted_load"]) / both["actual_load"]).mean() * 100), 3)
    return {"rows": _rows(df), "mape": mape}


@app.get("/api/forecast/export")
def export_forecast(start: date, end: date, session=Depends(get_session)):
    df = forecast_service.get_forecast(session, start, end)
    if df.empty:
        raise HTTPException(404, "Nema prognoziranih podataka za izabrani opseg.")
    EXPORT_DIR.mkdir(exist_ok=True)
    fname = f"prognoza_{start:%Y%m%d}_{end:%Y%m%d}.csv"
    forecast_service.export_forecast_csv(df, EXPORT_DIR / fname)
    return FileResponse(EXPORT_DIR / fname, media_type="text/csv", filename=fname)


@app.get("/api/exports/{fname}")
def download_export(fname: str):
    path = EXPORT_DIR / Path(fname).name
    if not path.exists():
        raise HTTPException(404, "Fajl ne postoji.")
    return FileResponse(path, media_type="text/csv", filename=path.name)


@app.post("/api/forecast/fill-template")
def fill_template(file: UploadFile = File(...), filename: str = "forecast.csv",
                  session=Depends(get_session)):
    """Popunjava kolonu Load u forecast_template.csv najnovijom prognozom iz baze."""
    tmp = Path(tempfile.mkdtemp())
    src = tmp / "template.csv"
    with open(src, "wb") as o:
        shutil.copyfileobj(file.file, o)
    tpl = pd.read_csv(src, dtype=str)
    if "DateTime" not in tpl.columns:
        raise HTTPException(400, "Obrazac mora imati kolonu DateTime.")
    ts = pd.to_datetime(tpl["DateTime"], errors="coerce")
    if ts.isna().any():
        raise HTTPException(400, "Neprepoznat format vremena u obrascu.")
    fc = forecast_service.get_forecast(session, ts.min(), ts.max())
    if fc.empty or ts.map(fc["predicted_load"]).isna().any():
        raise HTTPException(400, "Prognoza ne pokriva sve sate obrasca. Prvo pokrenite prognozu.")
    name = Path(filename).name
    name = name if name.lower().endswith(".csv") else name + ".csv"
    out = tmp / name
    forecast_service.fill_template(fc[["predicted_load"]], src, out)
    return FileResponse(out, media_type="text/csv", filename=name,
                        background=BackgroundTask(shutil.rmtree, tmp, ignore_errors=True))