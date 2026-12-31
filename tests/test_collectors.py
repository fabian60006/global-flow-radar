import requests

from global_flow_radar.collectors import fetch_cftc_cot, fetch_coingecko_prices, fetch_fred_series, fetch_yahoo_market_data


def test_missing_keys_are_explicit_and_make_no_request(monkeypatch):
    def fail_if_called(*args, **kwargs):
        raise AssertionError("network must not be called without a key")
    monkeypatch.setattr("global_flow_radar.collectors.requests.get", fail_if_called)
    frame, meta = fetch_fred_series(None, {"example": {"id": "X", "unit": "x", "frequency": "monthly"}})
    assert frame.empty and meta["status"] == "non configuré"
    crypto, crypto_meta = fetch_coingecko_prices(None, {"Bitcoin": "bitcoin"})
    assert crypto.empty and crypto_meta["status"] == "non configuré"


def test_fred_http_error_does_not_expose_api_key(monkeypatch):
    class Response:
        status_code = 403
        def raise_for_status(self):
            exc = requests.HTTPError("forbidden https://example.test/?api_key=SECRET_VALUE")
            exc.response = self
            raise exc
    monkeypatch.setattr("global_flow_radar.collectors.requests.get", lambda *a, **k: Response())
    _, meta = fetch_fred_series("SECRET_VALUE", {"x": {"id": "X", "unit": "x", "frequency": "daily"}})
    assert meta["status"] == "erreur"
    assert "SECRET_VALUE" not in meta["detail"]
    assert "HTTP 403" in meta["detail"]


def test_cftc_public_schema_and_net_positions(monkeypatch):
    class Response:
        def raise_for_status(self):
            return None
        def json(self):
            return [
                {"report_date_as_yyyy_mm_dd": "2026-01-06T00:00:00.000", "market_and_exchange_names": "GOLD", "m_money_positions_long_all": "100", "m_money_positions_short_all": "40"},
                {"report_date_as_yyyy_mm_dd": "2026-01-13T00:00:00.000", "market_and_exchange_names": "GOLD", "m_money_positions_long_all": "120", "m_money_positions_short_all": "45"},
            ]
    monkeypatch.setattr("global_flow_radar.collectors.requests.get", lambda *a, **k: Response())
    frame, meta = fetch_cftc_cot(limit=2)
    assert meta["status"] == "ok"
    assert list(frame["managed_money_net_contracts"]) == [60, 75]
    assert frame.iloc[-1]["weekly_change_net_contracts"] == 15


def test_yahoo_collector_returns_adjusted_prices_and_separate_volumes(monkeypatch):
    import pandas as pd

    index = pd.date_range("2026-01-01", periods=2)
    columns = pd.MultiIndex.from_product([["Close", "Volume"], ["SPY", "QQQ"]])
    raw = pd.DataFrame([[100, 200, 1_000, 2_000], [101, 202, 1_100, 2_100]], index=index, columns=columns)
    monkeypatch.setattr("global_flow_radar.collectors.yf.download", lambda **kwargs: raw)
    prices, volumes, meta = fetch_yahoo_market_data(["SPY", "QQQ"])
    assert list(prices.columns) == ["SPY", "QQQ"]
    assert list(volumes.columns) == ["SPY", "QQQ"]
    assert prices.loc[index[-1], "QQQ"] == 202
    assert volumes.loc[index[-1], "SPY"] == 1_100
    assert meta["volume_coverage"] == "2 symboles sur 2 demandés"
