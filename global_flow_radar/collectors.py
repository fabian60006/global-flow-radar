"""Collecteurs réseau: valeurs brutes datées, timeouts, statuts explicites."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pandas as pd
import requests
import yfinance as yf

from global_flow_radar.analytics import source_meta

USER_AGENT = "GlobalFlowRadar/0.2 (market research dashboard)"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _empty_meta(source: str, status: str, detail: str, frequency: str = "inconnue") -> dict[str, Any]:
    return {"source": source, "status": status, "fetched_at": _now(), "frequency": frequency,
            "last_observation": None, "coverage": "aucune observation", "detail": detail}


def fetch_yahoo_market_data(
    tickers: list[str], period: str = "2y"
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    source = "Yahoo Finance via yfinance"
    if not tickers:
        empty = pd.DataFrame()
        return empty, empty, _empty_meta(source, "indisponible", "Aucun symbole demandé.", "quotidienne, jours de marché")
    try:
        raw = yf.download(tickers=tickers, period=period, interval="1d", auto_adjust=True,
                          progress=False, threads=False, group_by="column", timeout=20)
        if raw.empty:
            empty = pd.DataFrame()
            return empty, empty, _empty_meta(source, "indisponible", "Réponse vide.", "quotidienne, jours de marché")
        if isinstance(raw.columns, pd.MultiIndex):
            fields = raw.columns.get_level_values(0)
            field = "Close" if "Close" in fields else None
            prices = raw[field].copy() if field else pd.DataFrame()
            volume = raw["Volume"].copy() if "Volume" in fields else pd.DataFrame()
        else:
            field = "Close" if "Close" in raw.columns else None
            prices = raw[[field]].rename(columns={field: tickers[0]}) if field else pd.DataFrame()
            volume = raw[["Volume"]].rename(columns={"Volume": tickers[0]}) if "Volume" in raw.columns else pd.DataFrame()
        if isinstance(prices, pd.Series):
            prices = prices.to_frame()
        if isinstance(volume, pd.Series):
            volume = volume.to_frame()
        prices.index = pd.to_datetime(prices.index).tz_localize(None)
        prices = prices.apply(pd.to_numeric, errors="coerce").dropna(how="all").sort_index()
        if not volume.empty:
            volume.index = pd.to_datetime(volume.index).tz_localize(None)
            volume = volume.apply(pd.to_numeric, errors="coerce").dropna(how="all").sort_index()
        meta = source_meta(source, "quotidienne, jours de marché", prices,
                           detail="Cours ajustés. Accès yfinance non officiel; vérifier les conditions Yahoo Finance, notamment avant une diffusion publique ou commerciale.")
        meta["coverage"] = f"{int(prices.notna().any().sum())} symboles sur {len(tickers)} demandés"
        volume_count = int(volume.notna().any().sum()) if not volume.empty else 0
        meta["volume_coverage"] = f"{volume_count} symboles sur {len(tickers)} demandés"
        return prices, volume, meta
    except Exception as exc:
        empty = pd.DataFrame()
        return empty, empty, _empty_meta(source, "erreur", f"{type(exc).__name__}: {exc}", "quotidienne, jours de marché")


def fetch_yahoo_prices(tickers: list[str], period: str = "2y") -> tuple[pd.DataFrame, dict[str, Any]]:
    """Compatibility wrapper returning only adjusted close prices and metadata."""
    prices, _, meta = fetch_yahoo_market_data(tickers, period)
    return prices, meta


def fetch_coingecko_prices(api_key: str | None, coin_ids: dict[str, str], days: int = 365) -> tuple[pd.DataFrame, dict[str, Any]]:
    source = "CoinGecko Demo API"
    if not api_key:
        return pd.DataFrame(), _empty_meta(source, "non configuré", "Clé Demo absente. La section crypto est omise; aucune valeur de remplacement n'est inventée.", "historique agrégé en USD")
    columns = {}
    errors = []
    for name, coin_id in coin_ids.items():
        try:
            response = requests.get(
                f"https://api.coingecko.com/api/v3/coins/{coin_id}/market_chart",
                params={"vs_currency": "usd", "days": days},
                headers={"x-cg-demo-api-key": api_key, "User-Agent": USER_AGENT}, timeout=20,
            )
            response.raise_for_status()
            observations = response.json().get("prices", [])
            if not observations:
                errors.append(f"{name}: réponse sans prix")
                continue
            frame = pd.DataFrame(observations, columns=["timestamp", name])
            frame["date"] = pd.to_datetime(frame["timestamp"], unit="ms", utc=True).dt.tz_convert(None).dt.normalize()
            columns[name] = frame.groupby("date")[name].last()
        except requests.HTTPError as exc:
            code = exc.response.status_code if exc.response is not None else "inconnu"
            errors.append(f"{name}: HTTP {code}; détail masqué")
        except Exception as exc:
            errors.append(f"{name}: {type(exc).__name__}: {exc}")
    prices = pd.DataFrame(columns).sort_index() if columns else pd.DataFrame()
    status = "ok" if not errors else "partiel" if not prices.empty else "erreur"
    meta = source_meta(source, "quotidienne (historique agrégé en USD)", prices, status,
                       "; ".join(errors) if errors else "Prix agrégés, non équivalents à des flux de capitaux.")
    meta["coverage"] = f"{len(columns)} crypto-actifs sur {len(coin_ids)} demandés"
    return prices, meta


def fetch_fred_series(api_key: str | None, series_config: dict[str, dict[str, str]]) -> tuple[pd.DataFrame, dict[str, Any]]:
    source = "FRED API"
    if not api_key:
        return pd.DataFrame(), _empty_meta(source, "non configuré", "Clé FRED personnelle absente. Chaque utilisateur peut la saisir dans le champ masqué de l'application.", "fréquence par série")
    columns = {}
    errors = []
    for label, meta in series_config.items():
        try:
            response = requests.get(
                "https://api.stlouisfed.org/fred/series/observations",
                params={"series_id": meta["id"], "api_key": api_key, "file_type": "json", "sort_order": "asc", "limit": 1000},
                headers={"User-Agent": USER_AGENT}, timeout=20,
            )
            response.raise_for_status()
            payload = response.json()
            if payload.get("error_code"):
                raise ValueError(payload.get("error_message", "Erreur FRED"))
            frame = pd.DataFrame(payload.get("observations", []))
            if frame.empty:
                errors.append(f"{label}: aucune observation")
                continue
            frame["value"] = pd.to_numeric(frame["value"].replace(".", pd.NA), errors="coerce")
            series = pd.Series(frame["value"].to_numpy(), index=pd.to_datetime(frame["date"]), name=label).dropna()
            if meta["id"] == "CPIAUCSL":
                series = series.pct_change(12) * 100
                series.name = label
            columns[label] = series
        except requests.HTTPError as exc:
            code = exc.response.status_code if exc.response is not None else "inconnu"
            errors.append(f"{label}: HTTP {code}; détail masqué pour protéger la clé FRED")
        except Exception as exc:
            errors.append(f"{label}: {type(exc).__name__}: {exc}")
    frame = pd.concat(columns.values(), axis=1).sort_index() if columns else pd.DataFrame()
    status = "ok" if not errors else "partiel" if not frame.empty else "erreur"
    return frame, source_meta(source, "fréquence indiquée par série (quotidienne/mensuelle)", frame, status,
                              "; ".join(errors) if errors else "Date affichée = date d'observation; séries susceptibles de révisions.")


def fetch_cftc_cot(limit: int = 2000) -> tuple[pd.DataFrame, dict[str, Any]]:
    """CFTC PRE Socrata, disaggregated futures-only, positions Managed Money."""
    source = "CFTC Public Reporting API (PRE/Socrata)"
    try:
        response = requests.get(
            "https://publicreporting.cftc.gov/resource/72hh-3qpy.json",
            params={
                "$select": "report_date_as_yyyy_mm_dd,market_and_exchange_names,m_money_positions_long_all,m_money_positions_short_all",
                "$where": "report_date_as_yyyy_mm_dd IS NOT NULL",
                "$order": "report_date_as_yyyy_mm_dd DESC", "$limit": limit,
            }, headers={"User-Agent": USER_AGENT}, timeout=25,
        )
        response.raise_for_status()
        frame = pd.DataFrame(response.json())
        if frame.empty:
            return pd.DataFrame(), _empty_meta(source, "indisponible", "La réponse CFTC ne contient aucune ligne.", "hebdomadaire")
        frame = frame.rename(columns={"m_money_positions_long_all": "managed_money_long_contracts",
                                      "m_money_positions_short_all": "managed_money_short_contracts"})
        frame["report_date"] = pd.to_datetime(frame["report_date_as_yyyy_mm_dd"], errors="coerce")
        for column in ("managed_money_long_contracts", "managed_money_short_contracts"):
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
        frame["managed_money_net_contracts"] = frame["managed_money_long_contracts"] - frame["managed_money_short_contracts"]
        frame = frame.dropna(subset=["report_date", "managed_money_net_contracts"]).sort_values(["market_and_exchange_names", "report_date"])
        frame["weekly_change_net_contracts"] = frame.groupby("market_and_exchange_names")["managed_money_net_contracts"].diff()
        meta = source_meta(source, "hebdomadaire", frame.set_index("report_date"),
                           detail="Date de publication par ligne non fournie par cette réponse API; le rapport hebdomadaire est retardé par rapport aux positions déclarées.")
        meta["last_observation"] = str(frame["report_date"].max().date()) if not frame.empty else None
        meta["coverage"] = f"{frame['market_and_exchange_names'].nunique()} marchés dans {len(frame)} lignes récentes"
        return frame, meta
    except requests.HTTPError as exc:
        code = exc.response.status_code if exc.response is not None else "inconnu"
        return pd.DataFrame(), _empty_meta(source, "erreur", f"HTTP {code}; détail de requête masqué.", "hebdomadaire")
    except Exception as exc:
        return pd.DataFrame(), _empty_meta(source, "erreur", f"{type(exc).__name__}: {exc}", "hebdomadaire")
