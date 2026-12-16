import numpy as np
import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar
import warnings

LAGS_H = [168, 336, 504, 672]          # 1, 2, 3, 4 nedelje unazad
WEATHER_FEATURES = ["temp", "humidity", "windspeed", "cloudcover",
                    "sealevelpressure", "precip", "snow", "visibility",
                    "cond_rain", "cond_snow"]


def build_features(load: pd.Series, weather: pd.DataFrame, index: pd.DatetimeIndex) -> pd.DataFrame:
    """Feature-i za sate u `index`. Koristi samo ono što je poznato u trenutku prognoze:
    kalendar, meteo (prognoza) i opterećenje sa pomakom >= 168 h."""
    X = pd.DataFrame(index=index)

    # --- kalendar ---
    h, dow, m = index.hour, index.dayofweek, index.month
    X["hour_sin"], X["hour_cos"] = np.sin(2 * np.pi * h / 24), np.cos(2 * np.pi * h / 24)
    X["dow_sin"], X["dow_cos"] = np.sin(2 * np.pi * dow / 7), np.cos(2 * np.pi * dow / 7)
    X["month_sin"], X["month_cos"] = np.sin(2 * np.pi * m / 12), np.cos(2 * np.pi * m / 12)
    X["is_weekend"] = (dow >= 5).astype(float)

    days = index.normalize()
    hol = USFederalHolidayCalendar().holidays(days.min() - pd.Timedelta(days=2),
                                              days.max() + pd.Timedelta(days=2))
    X["is_holiday"] = days.isin(hol).astype(float)
    X["day_before_holiday"] = (days + pd.Timedelta(days=1)).isin(hol).astype(float)
    X["day_after_holiday"] = (days - pd.Timedelta(days=1)).isin(hol).astype(float)

    # --- meteo ---
    w = weather.copy()
    w["temp_mean_24h"] = w["temp"].rolling(24, min_periods=12).mean()
    w["temp_day_mean"] = w["temp"].groupby(w.index.normalize()).transform("mean")
    for c in WEATHER_FEATURES + ["temp_mean_24h", "temp_day_mean"]:
        X[c] = w[c].reindex(index).values


    tl = np.column_stack([weather["temp"].reindex(index - pd.Timedelta(hours=l)).values
                          for l in LAGS_H])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        X["temp_lag_mean"] = np.nanmean(tl, axis=1)
    X["temp_delta"] = X["temp"] - X["temp_lag_mean"]
    

    # --- istorijsko opterecenje (pomak >= 168 h) ---
    lag_cols = []
    for lag in LAGS_H:
        col = f"lag_{lag}"
        X[col] = load.reindex(index - pd.Timedelta(hours=lag)).values
        lag_cols.append(col)
        raw = X[lag_cols].copy()
    X["lag_mean"] = raw.mean(axis=1)
    for c in lag_cols:                      # relativni oblik: bez apsolutnog nivoa
        X[c] = raw[c].fillna(X["lag_mean"]) / X["lag_mean"]
    return X

def build_sequence(load: pd.Series, weather: pd.DataFrame, index: pd.DatetimeIndex) -> np.ndarray:
    """(N, 4, 3): za svaki sat isti sat prije 4,3,2,1 nedelje -> [load, temp, praznik]."""
    days = index.normalize()
    hol = USFederalHolidayCalendar().holidays(days.min() - pd.Timedelta(days=40),
                                              days.max() + pd.Timedelta(days=2))
    steps = []
    for lag in sorted(LAGS_H, reverse=True):
        t = index - pd.Timedelta(hours=lag)
        steps.append(np.column_stack([
            load.reindex(t).values,
            weather["temp"].reindex(t).values,
            t.normalize().isin(hol).astype(float),
        ]))
    seq = np.stack(steps, axis=1).astype(float)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        row_mean = np.nanmean(seq, axis=1, keepdims=True)
    seq = np.where(np.isnan(seq), row_mean, seq)
    seq[:, :, 0] = seq[:, :, 0] / seq[:, :, 0].mean(axis=1, keepdims=True)   # load bez nivoa
    return seq