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


def _cross_sectional_percentile(values: pd.Series) -> pd.Series:
    """Rang descriptif 0–100, jamais une probabilité."""
    result = pd.Series(np.nan, index=values.index, dtype=float)
    valid = values.dropna()
    if len(valid) >= 2:
        result.loc[valid.index] = valid.rank(pct=True, method="average") * 100
    return result


def market_dynamics_components(
    prices: pd.DataFrame,
    volumes: pd.DataFrame | None = None,
    benchmark: str = "SPY",
    horizons: dict[str, int] = HORIZONS,
) -> pd.DataFrame:
    """Descriptive 40/35/25 blend of relative strength, momentum and volume confirmation.

    Each component is a cross-sectional percentile in the currently available universe.
    A composite is left missing unless all three components are observed.
    """
    columns = ["force_relative", "momentum", "confirmation_volume", "score_dynamique"]
    if prices.empty or benchmark not in prices.columns:
        return pd.DataFrame(index=prices.columns, columns=columns, dtype=float)

    returns = returns_table(prices, horizons)
    if returns.empty or benchmark not in returns.columns:
        return pd.DataFrame(index=prices.columns, columns=columns, dtype=float)

    # Relative strength is the mean excess return against SPY across observed horizons.
    excess = returns.subtract(returns[benchmark], axis=0)
    relative_raw = excess.mean(axis=0, skipna=True)
    # Momentum rewards assets that performed well across the same measured horizons.
    momentum_raw = returns.mean(axis=0, skipna=True)

    volume_raw = pd.Series(np.nan, index=prices.columns, dtype=float)
    if volumes is not None and not volumes.empty:
        for asset in prices.columns:
            if asset not in volumes:
                continue
            observed = pd.to_numeric(volumes[asset], errors="coerce").dropna()
            if len(observed) < 40:
                continue
            prior = observed.iloc[-40:-20].mean()
            recent = observed.iloc[-20:].mean()
            ret20 = returns.loc["20 séances", asset] if "20 séances" in returns.index else np.nan
            if pd.notna(prior) and prior > 0 and pd.notna(recent) and pd.notna(ret20):
                # Activity expansion amplifies the signed 20-session price move;
                # falling volume reduces its magnitude without reversing its sign.
                volume_raw.loc[asset] = ret20 * (recent / prior)

    relative_rank = _cross_sectional_percentile(relative_raw)
    momentum_rank = _cross_sectional_percentile(momentum_raw)
    volume_rank = _cross_sectional_percentile(volume_raw)
    result = pd.DataFrame({
        "force_relative": relative_rank,
        "momentum": momentum_rank,
        "confirmation_volume": volume_rank,
    })
    complete = result.notna().all(axis=1)
    result["score_dynamique"] = np.nan
    result.loc[complete, "score_dynamique"] = (
        0.40 * result.loc[complete, "force_relative"]
        + 0.35 * result.loc[complete, "momentum"]
        + 0.25 * result.loc[complete, "confirmation_volume"]
    )
    return result


def score_history(
    prices: pd.DataFrame,
    horizons: dict[str, int] = HORIZONS,
    step: int = 5,
    volumes: pd.DataFrame | None = None,
    benchmark: str = "SPY",
) -> pd.DataFrame:
    """Recalcule des coupes périodiques avec seulement prices/volumes[:date+1]."""
    if prices.empty or step < 1:
        return pd.DataFrame(columns=["date", "asset", "score_dynamique"])
    start = max(horizons.values()) + 1
    frames = []
    for end in range(start, len(prices), step):
        known = prices.iloc[: end + 1].copy()
        known_volumes = volumes.reindex(known.index).copy() if volumes is not None else None
        scores = market_dynamics_components(known, known_volumes, benchmark, horizons)["score_dynamique"]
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
