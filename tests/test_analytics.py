import numpy as np
import pandas as pd

from global_flow_radar.analytics import market_dynamics_components, momentum_scores, returns_table, score_history, significant_changes, source_meta


def test_returns_use_n_observed_rows_and_keep_missing_missing():
    p = pd.DataFrame({"A": [100, 101, 102, 103, 104, 105], "B": [10, 11, 12, 13, np.nan, np.nan]})
    got = returns_table(p, {"1 séance": 1, "5 séances": 5})
    assert np.isclose(got.loc["1 séance", "A"], (105 / 104 - 1) * 100)
    assert np.isclose(got.loc["1 séance", "B"], (13 / 12 - 1) * 100)
    assert pd.isna(got.loc["5 séances", "B"])


def test_momentum_scores_are_relative_ranks_not_probabilities():
    idx = pd.date_range("2025-01-01", periods=70)
    p = pd.DataFrame({"hausse": np.arange(100, 170), "stable": np.repeat(100.0, 70), "baisse": np.arange(170, 100, -1)}, index=idx)
    score = momentum_scores(p)
    assert score["hausse"] > score["stable"] > score["baisse"]
    assert score.dropna().between(0, 100).all()
    only_one = momentum_scores(p[["hausse"]])
    assert pd.isna(only_one["hausse"])


def test_composite_score_uses_documented_components_and_requires_volume():
    idx = pd.date_range("2025-01-01", periods=100)
    prices = pd.DataFrame({
        "SPY": np.linspace(100, 120, 100),
        "A": np.linspace(100, 145, 100),
        "B": np.linspace(100, 90, 100),
    }, index=idx)
    volumes = pd.DataFrame({
        "SPY": np.repeat(1_000_000, 100),
        "A": np.r_[np.repeat(1_000_000, 80), np.repeat(1_500_000, 20)],
        "B": np.r_[np.repeat(1_000_000, 80), np.repeat(1_500_000, 20)],
    }, index=idx)
    parts = market_dynamics_components(prices, volumes, benchmark="SPY")
    assert parts["score_dynamique"].notna().all()
    assert parts.loc["A", "score_dynamique"] > parts.loc["B", "score_dynamique"]
    assert parts["score_dynamique"].dropna().between(0, 100).all()
    no_volumes = market_dynamics_components(prices, benchmark="SPY")
    assert no_volumes["score_dynamique"].isna().all()


def test_historical_scores_do_not_read_future_rows():
    idx = pd.date_range("2024-01-01", periods=130)
    prices = pd.DataFrame({
        "SPY": np.linspace(100, 118, 130),
        "A": np.linspace(80, 120, 130),
        "B": np.linspace(120, 85, 130),
    }, index=idx)
    volumes = pd.DataFrame({
        "SPY": np.repeat(1_000_000, 130),
        "A": np.linspace(500_000, 900_000, 130),
        "B": np.linspace(900_000, 500_000, 130),
    }, index=idx)
    altered = prices.copy()
    altered.iloc[100:, :] = altered.iloc[100:, :] * 10_000
    altered_volumes = volumes.copy()
    altered_volumes.iloc[100:, :] = altered_volumes.iloc[100:, :] * 10_000
    original_history = score_history(prices, step=5, volumes=volumes, benchmark="SPY")
    changed_history = score_history(altered, step=5, volumes=altered_volumes, benchmark="SPY")
    earlier = original_history[original_history["date"] < idx[100]].reset_index(drop=True)
    changed_earlier = changed_history[changed_history["date"] < idx[100]].reset_index(drop=True)
    pd.testing.assert_frame_equal(earlier, changed_earlier)
    assert original_history["date"].max() < idx[-1]


def test_significant_changes_and_missing_source_status():
    history = pd.DataFrame({"date": pd.to_datetime(["2025-01-01", "2025-01-08"]), "asset": ["A", "A"], "score_dynamique": [10.0, 45.0]})
    changes = significant_changes(history, threshold=20)
    assert len(changes) == 1 and changes.iloc[0]["variation"] == 35
    meta = source_meta("test", "daily", pd.DataFrame(), status="error", detail="offline")
    assert meta["status"] == "error"
