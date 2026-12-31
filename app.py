from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from global_flow_radar.analytics import HORIZONS, market_dynamics_components, returns_table, score_history, significant_changes
from global_flow_radar.collectors import fetch_cftc_cot, fetch_coingecko_prices, fetch_fred_series, fetch_yahoo_market_data
from global_flow_radar.config import ASSETS, CRYPTO_IDS, FRED_SERIES, SECTORS

st.set_page_config(page_title="Global Flow Radar", page_icon="🌐", layout="wide")
st.markdown("""<style>
.block-container {padding-top:1.2rem;max-width:1500px}
div[data-testid="stMetric"] {background:#f5f8ff;border:1px solid #e4eaf5;padding:12px 16px;border-radius:12px}
@media(max-width:700px){.block-container{padding:.8rem .65rem}h1{font-size:1.8rem!important}}
</style>""", unsafe_allow_html=True)

st.title("🌐 Global Flow Radar")
st.caption("Tableau de bord swing trading · momentum relatif, prix observés, macroéconomie et positionnement déclaré")
st.info("Ce produit utilise l’API FRED® sans être approuvé ni certifié par la Federal Reserve Bank of St. Louis. · This product uses the FRED® API but is not endorsed or certified by the Federal Reserve Bank of St. Louis.")

with st.sidebar:
    st.header("Réglages")
    period = st.selectbox("Historique de prix", ["1y", "2y", "5y"], index=1)
    fred_key = st.text_input("Votre clé API FRED personnelle (facultatif)", type="password", help="Chaque utilisateur FRED doit utiliser sa propre clé. Le champ est masqué et la clé n'est pas enregistrée dans le dépôt.")
    fred_consent = st.checkbox("J’accepte les conditions FRED si j’active cette source", value=False)
    with st.expander("Conditions et limites"):
        st.markdown("En utilisant cette application, vous acceptez les [conditions FRED](https://fred.stlouisfed.org/docs/api/terms_of_use.html) lorsque vous activez cette source. [Clé API personnelle](https://fred.stlouisfed.org/docs/api/api_key.html). Cette application n'est ni un conseil financier ni une interface de courtage.")
        st.caption("Votre clé FRED saisie ici est transmise à FRED via HTTPS et n'est pas écrite dans les fichiers du projet. Évite de la saisir sur un appareil partagé.")
        st.caption("Yahoo Finance via yfinance est un accès non officiel; vérifier les droits et conditions Yahoo. Cours et positions CFTC ne sont pas des flux nets.")
    refresh = st.button("Actualiser", type="primary", width="stretch")
    st.caption("Score de momentum = rang relatif historique descriptif, jamais une probabilité.")

try:
    cg_key = st.secrets.get("COINGECKO_DEMO_API_KEY", "")
except Exception:
    cg_key = ""
if refresh:
    st.cache_data.clear()


@st.cache_data(ttl=1800, show_spinner=False)
def load_yahoo(symbols: tuple[str, ...], selected_period: str):
    return fetch_yahoo_market_data(list(symbols), selected_period)


@st.cache_data(ttl=3600, show_spinner=False)
def load_crypto(key: str, coin_map: dict[str, str]):
    return fetch_coingecko_prices(key or None, coin_map)


@st.cache_data(ttl=21600, show_spinner=False)
def load_fred(key: str):
    return fetch_fred_series(key or None, FRED_SERIES)


@st.cache_data(ttl=21600, show_spinner=False)
def load_cot():
    return fetch_cftc_cot()


symbols = tuple(dict.fromkeys([item["ticker"] for item in ASSETS.values()] + list(SECTORS.values())))
with st.spinner("Récupération des sources configurées…"):
    prices, volumes, yahoo_meta = load_yahoo(symbols, period)
    crypto, crypto_meta = load_crypto(cg_key, CRYPTO_IDS)
    if fred_key and fred_consent:
        fred, fred_meta = load_fred(fred_key)
    elif fred_key:
        fred, fred_meta = pd.DataFrame(), {"source": "FRED API", "status": "consentement requis", "frequency": "par série", "last_observation": None, "coverage": "non interrogée", "detail": "Cochez l'acceptation des conditions avant tout appel à FRED."}
    else:
        fred, fred_meta = load_fred("")
    cot, cot_meta = load_cot()

labels = {item["ticker"]: name for name, item in ASSETS.items()} | {ticker: name for name, ticker in SECTORS.items()}
market = prices.rename(columns=labels).copy()
if not crypto.empty:
    market = market.join(crypto, how="outer") if not market.empty else crypto.copy()
volume_market = volumes.rename(columns=labels).reindex(market.index) if not volumes.empty else pd.DataFrame(index=market.index)
returns = returns_table(market)
score_parts = market_dynamics_components(market, volume_market, benchmark="Actions US")
scores = score_parts["score_dynamique"]
yahoo_last = prices.dropna(how="all").index[-1] if not prices.dropna(how="all").empty else None
try:
    yahoo_fetched = pd.to_datetime(yahoo_meta.get("fetched_at"), utc=True).tz_convert(datetime.now().astimezone().tzinfo).strftime("%d/%m %H:%M %Z")
except (TypeError, ValueError):
    yahoo_fetched = "Indisponible"

k1, k2, k3, k4 = st.columns(4)
k1.metric("Symboles Yahoo disponibles", f"{int(prices.loc[yahoo_last].notna().sum()) if yahoo_last is not None else 0} / {len(symbols)}")
k2.metric("Dernière observation Yahoo", yahoo_last.strftime("%d/%m/%Y") if yahoo_last is not None else "Indisponible")
k3.metric("Dernière collecte Yahoo", yahoo_fetched)
k4.metric("Univers crypto", f"{int(crypto.notna().any().sum()) if not crypto.empty else 0} / {len(CRYPTO_IDS)}")

st.markdown("**État des sources**")
source_cols = st.columns(4)
for col, meta in zip(source_cols, (yahoo_meta, crypto_meta, fred_meta, cot_meta)):
    observed = meta.get("last_observation") or "aucune observation"
    col.markdown(f"**{meta.get('source', 'Source')}**  \n{meta.get('status', 'inconnu')} · dernière observation : {observed}")

with st.expander("Fraîcheur, couverture et erreurs détaillées", expanded=True):
    for meta in (yahoo_meta, crypto_meta, fred_meta, cot_meta):
        observed = meta.get("last_observation")
        threshold = {"Yahoo Finance via yfinance": 5, "CoinGecko Demo API": 3, "CFTC Public Reporting API (PRE/Socrata)": 14}.get(meta.get("source"), None)
        state = meta.get("status")
        if observed and threshold and (pd.Timestamp.now().normalize() - pd.Timestamp(observed)).days > threshold:
            state = "périmé"
        st.markdown(f"**{meta.get('source')} · {state}**  \nCollecte : {meta.get('fetched_at', '—')} · Fréquence : {meta.get('frequency', '—')} · Dernière observation : {observed or '—'} · Couverture : {meta.get('coverage', '—')}  \n{meta.get('detail', '')}")
    now = pd.Timestamp.now().normalize()
    for name, meta, age in (("Yahoo Finance", yahoo_meta, 5), ("CoinGecko", crypto_meta, 3), ("CFTC", cot_meta, 14)):
        date = meta.get("last_observation")
        if date and (now - pd.Timestamp(date)).days > age:
            st.warning(f"{name} : dernière observation du {date}, possiblement périmée.")

st.info("**Score de flux nets de capitaux : indisponible.** Les sources gratuites de ce MVP fournissent des prix, des agrégats de marché ou des positions CFTC, pas une mesure consolidée des flux nets au comptant.")
if market.empty or returns.empty:
    st.error("Aucun historique de prix utilisable. Vérifiez la connexion, les symboles et l'état des sources. Aucune valeur fictive n'est affichée.")
else:
    overview, heatmap, asset_tab, macro_tab, history_tab = st.tabs(["Vue globale", "Carte thermique", "Actif détaillé", "Macro & CFTC", "Historique des scores"])
    with overview:
        st.subheader("Classement global")
        st.caption("Rendements de clôture à clôture sur 5, 20 et 60 séances observées. Un mouvement de prix n'identifie pas l'origine des acheteurs ou vendeurs.")
        ranking = returns.T.join(score_parts).rename_axis("Actif / secteur").reset_index().sort_values("score_dynamique", ascending=False, na_position="last")
        st.caption("Score dynamique descriptif = 40 % force relative contre SPY + 35 % momentum multi-horizon + 25 % confirmation par les volumes. Chaque composante est un rang transversal 0–100; aucun score n'est une probabilité. Si une composante manque, le score composite reste indisponible. Les pondérations sont des paramètres initiaux, pas des coefficients validés comme optimaux.")
        st.dataframe(ranking.style.format({"5 séances": "{:+.2f}%", "20 séances": "{:+.2f}%", "60 séances": "{:+.2f}%", "force_relative": "{:.0f}", "momentum": "{:.0f}", "confirmation_volume": "{:.0f}", "score_dynamique": "{:.0f}"}, na_rep="—"), width="stretch", hide_index=True,
                     column_config={"score_dynamique": st.column_config.ProgressColumn("Score dynamique · rang relatif", min_value=0, max_value=100, format="%d")})
        top = ranking.iloc[0]["Actif / secteur"] if not ranking.empty else "aucun"
        obs, interp, hypothesis = st.columns(3)
        obs.info(f"**Observation**\n\nMeilleur rang disponible : {top}.")
        interp.warning("**Interprétation**\n\nLe momentum résume la variation des prix passés; il ne constitue pas un flux observé.")
        hypothesis.markdown("**Hypothèse**\n\nUne force relative persistante peut justifier une analyse complémentaire. Elle ne prédit pas le rendement futur.")
    with heatmap:
        st.subheader("Performances et force relative")
        long = returns.T.rename_axis("Actif / secteur").reset_index().melt(id_vars="Actif / secteur", var_name="Horizon", value_name="Rendement (%)")
        fig = px.density_heatmap(long, x="Horizon", y="Actif / secteur", z="Rendement (%)", text_auto=".1f", color_continuous_scale="RdYlGn", title="Rendements observés")
        fig.update_layout(height=max(420, 28 * returns.shape[1]))
        st.plotly_chart(fig, width="stretch")
        strength = scores.rename_axis("Actif / secteur").reset_index()
        fig2 = px.bar(strength.sort_values("score_dynamique"), x="score_dynamique", y="Actif / secteur", orientation="h", range_x=[0, 100], color="score_dynamique", color_continuous_scale="Blues", title="Force relative · rang descriptif 0–100")
        st.plotly_chart(fig2, width="stretch")
    with asset_tab:
        chosen = st.selectbox("Actif ou secteur", list(market.columns))
        series = market[chosen].dropna()
        cols = st.columns(3)
        for col, horizon in zip(cols, HORIZONS):
            value = returns.loc[horizon, chosen]
            col.metric(horizon, f"{value:+.2f}%" if pd.notna(value) else "—")
        if len(series) > 1:
            chart = go.Figure(go.Scatter(x=series.index, y=series.values, mode="lines", name=chosen))
            chart.update_layout(title=f"Historique de prix observés — {chosen}", xaxis_title="Date d'observation", yaxis_title="Prix dans la devise native de la source", hovermode="x unified", height=440)
            st.plotly_chart(chart, width="stretch")
            st.caption(f"Dernier point de cette série : {series.index[-1].date()}. La devise peut différer selon l'actif.")
        else:
            st.warning("Historique insuffisant pour cet actif.")
    with macro_tab:
        st.subheader("FRED · macroéconomie")
        if fred.empty:
            st.info("Indicateurs non configurés. Saisissez votre clé FRED personnelle dans la barre latérale et acceptez les conditions pour les charger.")
        else:
            dates, units, freqs, freshness = [], [], [], []
            for col in fred.columns:
                observed = fred[col].last_valid_index()
                meta = next((v for v in FRED_SERIES.values() if v["id"] == col), None)
                if meta is None:
                    meta = next((v for label, v in FRED_SERIES.items() if label == col), {"unit": "voir source", "frequency": "mensuelle (calculée)"})
                dates.append(observed.date() if observed is not None else None)
                units.append(meta["unit"])
                freqs.append(meta["frequency"])
                threshold = 45 if "mensuelle" in meta["frequency"] else 7
                freshness.append("à vérifier" if observed is not None and (pd.Timestamp.now().normalize() - observed.normalize()).days > threshold else "disponible")
            table = pd.DataFrame({"Dernière valeur observée": [fred[c].dropna().iloc[-1] if fred[c].notna().any() else np.nan for c in fred.columns], "Unité": units, "Fréquence": freqs, "Date d'observation": dates, "Fraîcheur": freshness}, index=fred.columns)
            st.dataframe(table, width="stretch")
            st.plotly_chart(px.line(fred, title="Séries macro (unités hétérogènes, axes à interpréter séparément)"), width="stretch")
            st.caption("Les dates FRED sont les dates des observations, pas nécessairement les dates de publication; les séries peuvent être révisées.")
        st.subheader("CFTC · positionnement COT")
        if cot.empty:
            st.warning(f"CFTC indisponible : {cot_meta.get('detail', 'aucune observation')}.")
        else:
            selected_markets = st.multiselect("Marchés COT", sorted(cot["market_and_exchange_names"].dropna().unique()), default=sorted(cot["market_and_exchange_names"].dropna().unique())[:8])
            view = cot[cot["market_and_exchange_names"].isin(selected_markets)].sort_values("report_date", ascending=False)
            st.dataframe(view[["report_date", "market_and_exchange_names", "managed_money_long_contracts", "managed_money_short_contracts", "managed_money_net_contracts", "weekly_change_net_contracts"]].rename(columns={"report_date": "Date rapport", "market_and_exchange_names": "Marché", "managed_money_long_contracts": "Managed Money long (contrats)", "managed_money_short_contracts": "Managed Money short (contrats)", "managed_money_net_contracts": "Position nette (contrats)", "weekly_change_net_contracts": "Variation hebdomadaire (contrats)"}), width="stretch", hide_index=True)
            st.caption("La réponse API fournit la date du rapport, pas sa date de publication par ligne. Le COT est hebdomadaire et retardé. Les positions sont des contrats déclarés; elles ne mesurent pas des flux monétaires au comptant.")
    with history_tab:
        st.subheader("Évolution du score dynamique")
        history = score_history(market, volumes=volume_market, benchmark="Actions US")
        if history.empty:
            st.info("Historique insuffisant : au moins 62 observations sont requises pour démarrer la fenêtre 60 séances.")
        else:
            choice = st.multiselect("Actifs à afficher", list(market.columns), default=list(market.columns[:min(6, len(market.columns))]))
            st.plotly_chart(px.line(history[history["asset"].isin(choice)], x="date", y="score_dynamique", color="asset", title="Scores recalculés à chaque date avec les données disponibles jusqu'à cette date"), width="stretch")
            changes = significant_changes(history)
            if changes.empty:
                st.caption("Aucune variation de score d'au moins 20 points entre les instantanés hebdomadaires disponibles.")
            else:
                st.dataframe(changes.sort_values("date", ascending=False), width="stretch", hide_index=True)
            st.caption("L'historique est recalculé à l'exécution, pas archivé en continu. Des cours ajustés ou séries FRED révisées peuvent changer des valeurs passées.")

st.caption("Usage informatif, sans conseil financier ni exécution d'ordres. Une performance passée n'est pas une garantie de résultat futur.")
