"""Calculs descriptifs, avec historique as-of sans observations futures."""
from __future__ import annotations

import numpy as np
import pandas as pd

HORIZONS = {"5 séances": 5, "20 séances": 20, "60 séances": 60}


def returns_table(prices: pd.DataFrame, horizons: dict[str, int] = HORIZONS) -> pd.DataFrame:
    """Variation en % de clôture à clôture, sur les observations valides propres à chaque actif."""
    if prices.empty:
        return pd.DataFrame()
    results = {}
    for label, n in horizons.items():
        values = {}
        for name in prices.columns:
            series = pd.to_numeric(prices[name], errors="coerce").dropna()
            values[name] = (series.iloc[-1] / series.iloc[-n - 1] - 1) * 100 if len(series) > n else np.nan
        results[label] = pd.Series(values, dtype=float)
    return pd.DataFrame(results).T


def momentum_scores(prices: pd.DataFrame, horizons: dict[str, int] = HORIZONS) -> pd.Series:
    """Score percentile transversal descriptif; NaN si la coupe n'est pas calculable."""
    returns = returns_table(prices, horizons)
    if returns.empty:
        return pd.Series(dtype=float, name="score_dynamique")
    zrows = []
    for _, row in returns.iterrows():
        valid = row.dropna()
        if len(valid) < 2 or valid.std(ddof=0) == 0:
            zrows.append(pd.Series(np.nan, index=returns.columns))
        else:
            zrows.append((row - valid.mean()) / valid.std(ddof=0))
    raw = pd.DataFrame(zrows, index=returns.index).mean(axis=0, skipna=True)
    valid = raw.dropna()
    score = pd.Series(np.nan, index=returns.columns, dtype=float, name="score_dynamique")
    if not valid.empty:
        score.loc[valid.index] = valid.rank(pct=True, method="average") * 100
    return score


def score_history(prices: pd.DataFrame, horizons: dict[str, int] = HORIZONS, step: int = 5) -> pd.DataFrame:
    """Recalcule des coupes périodiques avec seulement prices[:date+1]."""
    if prices.empty or step < 1:
        return pd.DataFrame(columns=["date", "asset", "score_dynamique"])
    start = max(horizons.values()) + 1
    frames = []
    for end in range(start, len(prices), step):
        known = prices.iloc[: end + 1].copy()
        scores = momentum_scores(known, horizons)
        part = scores.rename_axis("asset").reset_index()
        part["date"] = known.index[-1]
        frames.append(part[["date", "asset", "score_dynamique"]])
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=["date", "asset", "score_dynamique"])


def significant_changes(history: pd.DataFrame, threshold: float = 20) -> pd.DataFrame:
    columns = ["date", "asset", "score_precedent", "score", "variation"]
    if history.empty:
        return pd.DataFrame(columns=columns)
    frame = history.sort_values(["asset", "date"]).copy()
    frame["score_precedent"] = frame.groupby("asset")["score_dynamique"].shift()
    frame["variation"] = frame["score_dynamique"] - frame["score_precedent"]
    return frame.loc[frame["variation"].abs() >= threshold, ["date", "asset", "score_precedent", "score_dynamique", "variation"]].rename(columns={"score_dynamique": "score"})


def source_meta(source: str, frequency: str, frame: pd.DataFrame, status: str = "ok", detail: str = "") -> dict:
    latest = None if frame.empty or frame.dropna(how="all").empty else str(frame.dropna(how="all").index.max().date())
    coverage = "aucune observation" if frame.empty else f"{int(frame.notna().sum().sum())} cellules; {frame.shape[1]} colonnes"
    actual_status = "indisponible" if frame.empty and status == "ok" else status
    return {"source": source, "status": actual_status, "fetched_at": pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds"), "frequency": frequency, "last_observation": latest, "coverage": coverage, "detail": detail}
