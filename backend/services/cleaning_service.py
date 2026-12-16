"""Čišćenje i priprema podataka (servisni sloj)."""
import numpy as np
import pandas as pd

# ---------------- parametri (kasnije podesivi / opisani u izveštaju) ----------------
LOAD_TS_FORMAT = "%m/%d/%Y %H:%M:%S"
OUTLIER_REL_DEV = 0.30        # dozvoljeno odstupanje od lokalnog medijana
OUTLIER_WINDOW = 11           # ~55 min (11 uzoraka po 5 min)
MIN_SAMPLES_PER_HOUR = 3      # od maksimalno 12 merenja po satu
MAX_LINEAR_GAP_H = 6          # rupe do 6 h: linearna interpolacija
MAX_SEASONAL_GAP_H = 48       # rupe do 48 h: isti sat prethodne/naredne sedmice

WEATHER_DROP = ["precipprob", "preciptype", "solarradiation", "solarenergy",
                "severerisk", "windgust", "uvindex"]
WEATHER_LIMITS = {
    "temp": (-45, 50), "feelslike": (-55, 60), "dew": (-50, 35),
    "humidity": (0, 100), "precip": (0, 200), "snow": (0, 100),
    "snowdepth": (0, 500), "windspeed": (0, 200), "winddir": (0, 360),
    "sealevelpressure": (900, 1100), "cloudcover": (0, 100), "visibility": (0, 100),
}


# ---------------- pomocne funkcije ----------------
def _run_length(mask: pd.Series) -> pd.Series:
    """Za svaki True element vrati dužinu serije True vrednosti kojoj pripada."""
    grp = (mask != mask.shift()).cumsum()
    return mask.groupby(grp).transform("sum").where(mask, 0)


def _find_gaps(mask: pd.Series):
    grp = (mask != mask.shift()).cumsum()
    gaps = []
    for _, g in mask[mask].groupby(grp[mask]):
        gaps.append((g.index[0], g.index[-1], len(g)))
    return gaps


# ---------------- LOAD ----------------
def read_load_files(files) -> pd.DataFrame:
    frames = [pd.read_csv(f, encoding="utf-8-sig", dtype=str) for f in files]
    df = pd.concat(frames, ignore_index=True)
    df.columns = df.columns.str.strip()
    return df


def clean_load(raw: pd.DataFrame):
    """Sirovi 5-min podaci -> satna serija (kolone: load, imputed) + statistika."""
    stats = {"rows_raw": len(raw)}

    df = pd.DataFrame({
        "ts": pd.to_datetime(raw["Time Stamp"], format=LOAD_TS_FORMAT, errors="coerce"),
        "load": pd.to_numeric(raw["Load"], errors="coerce"),
    })
    stats["bad_timestamp"] = int(df["ts"].isna().sum())
    df = df.dropna(subset=["ts"])
    stats["missing_or_nonnumeric_load"] = int(df["load"].isna().sum())

    # duplikati
    stats["exact_duplicates"] = int(df.duplicated().sum())
    df = df.drop_duplicates()
    stats["same_ts_different_value"] = int(df["ts"].duplicated().sum())
    df = df.groupby("ts", as_index=False)["load"].mean()

    s = df.set_index("ts")["load"].sort_index()

    # nerealne vrednosti
    invalid = s <= 0
    stats["nonpositive_values"] = int(invalid.sum())
    s = s.mask(invalid)

    med = s.rolling(OUTLIER_WINDOW, center=True, min_periods=3).median()
    outlier = ((s - med).abs() / med) > OUTLIER_REL_DEV
    stats["outliers_removed"] = int(outlier.sum())
    s = s.mask(outlier)

    # satna agregacija
    res = s.resample("h")
    hourly = res.mean().where(res.count() >= MIN_SAMPLES_PER_HOUR)
    full = pd.date_range(hourly.index.min().normalize(),
                         hourly.index.max().normalize() + pd.Timedelta(hours=23),
                         freq="h")
    hourly = hourly.reindex(full)
    hourly.index.name = "datetime"

    # popunjavanje rupa
    missing = hourly.isna()
    stats["hours_expected"] = len(full)
    stats["hours_missing"] = int(missing.sum())
    run_len = _run_length(missing)

    filled = hourly.copy()
    short = missing & (run_len <= MAX_LINEAR_GAP_H)
    linear = hourly.interpolate(method="time", limit_area="inside")
    filled[short] = linear[short]

    mid = missing & (run_len > MAX_LINEAR_GAP_H) & (run_len <= MAX_SEASONAL_GAP_H)
    seasonal = pd.concat([hourly.shift(168), hourly.shift(-168)], axis=1).mean(axis=1)
    filled[mid] = seasonal[mid]

    imputed = missing & filled.notna()
    stats["hours_filled_linear"] = int(short.sum())
    stats["hours_filled_seasonal"] = int((mid & filled.notna()).sum())
    still = filled.isna()
    stats["hours_left_missing"] = int(still.sum())
    stats["unfilled_gaps"] = _find_gaps(still)

    return pd.DataFrame({"load": filled, "imputed": imputed}), stats


# ---------------- METEO ----------------
def read_weather_files(files) -> pd.DataFrame:
    frames = [pd.read_csv(f, encoding="utf-8-sig") for f in files]
    df = pd.concat(frames, ignore_index=True)
    df.columns = df.columns.str.strip()
    return df


def clean_weather(raw: pd.DataFrame):
    stats = {"rows_raw": len(raw)}
    df = raw.copy()
    df["datetime"] = pd.to_datetime(df["datetime"], errors="coerce")
    stats["bad_timestamp"] = int(df["datetime"].isna().sum())
    df = df.dropna(subset=["datetime"])
    stats["duplicate_timestamps"] = int(df["datetime"].duplicated().sum())
    df = df.drop_duplicates("datetime").sort_values("datetime").set_index("datetime")

    df = df.drop(columns=[c for c in WEATHER_DROP if c in df.columns])
    num_cols = [c for c in df.columns if c != "conditions"]
    for c in num_cols:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    stats["other_sparse_columns"] = [c for c in num_cols if df[c].isna().mean() > 0.5]

    # nerealne vrednosti
    out_of_range = {}
    for col, (lo, hi) in WEATHER_LIMITS.items():
        if col in df.columns:
            bad = (df[col] < lo) | (df[col] > hi)
            out_of_range[col] = int(bad.sum())
            df.loc[bad, col] = np.nan
    stats["out_of_range"] = out_of_range

    # pun satni raspon
    full = pd.date_range(df.index.min(), df.index.max(), freq="h")
    stats["hours_missing_rows"] = len(full) - len(df)
    df = df.reindex(full)
    df.index.name = "datetime"

    stats["nan_before_fill"] = {c: int(df[c].isna().sum()) for c in num_cols}
    slow = [c for c in ("sealevelpressure", "visibility") if c in num_cols]
    fast = [c for c in num_cols if c not in slow]
    df[fast] = df[fast].interpolate(method="time", limit=24, limit_direction="both")
    df[slow] = df[slow].interpolate(method="time", limit_direction="both")
    stats["nan_after_fill"] = {c: int(df[c].isna().sum()) for c in num_cols}

    # kategorija "conditions" -> dva indikatora
    cond = df["conditions"].ffill(limit=6).fillna("")
    df["cond_rain"] = cond.str.contains("Rain").astype(int)
    df["cond_snow"] = cond.str.contains("Snow").astype(int)
    df = df.drop(columns="conditions")

    return df, stats