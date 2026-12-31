"""Univers initial et séries macroéconomiques."""

ASSETS = {
    "Actions US": {"ticker": "SPY", "type": "ETF actions", "sector": "Marché US"},
    "Nasdaq 100": {"ticker": "QQQ", "type": "ETF actions", "sector": "Grandes capitalisations US"},
    "Petites capitalisations US": {"ticker": "IWM", "type": "ETF actions", "sector": "Actions US"},
    "Actions Europe": {"ticker": "VGK", "type": "ETF actions", "sector": "Europe"},
    "Actions émergentes": {"ticker": "EEM", "type": "ETF actions", "sector": "Marchés émergents"},
    "Semi-conducteurs": {"ticker": "SMH", "type": "ETF actions", "sector": "Technologie"},
    "Défense": {"ticker": "ITA", "type": "ETF actions", "sector": "Industrie"},
    "Obligations US longues": {"ticker": "TLT", "type": "ETF obligataire", "sector": "Obligations"},
    "Obligations US intermédiaires": {"ticker": "IEF", "type": "ETF obligataire", "sector": "Obligations"},
    "Trésor US court terme": {"ticker": "SHY", "type": "ETF obligataire", "sector": "Obligations"},
    "Or": {"ticker": "GLD", "type": "ETF matières premières", "sector": "Métaux précieux"},
    "Argent": {"ticker": "SLV", "type": "ETF matières premières", "sector": "Métaux précieux"},
    "Palladium": {"ticker": "PALL", "type": "ETF matières premières", "sector": "Métaux précieux"},
    "Pétrole": {"ticker": "USO", "type": "ETF matières premières", "sector": "Énergie"},
    "Gaz naturel": {"ticker": "UNG", "type": "ETF matières premières", "sector": "Énergie"},
    "Dollar US": {"ticker": "UUP", "type": "ETF devises", "sector": "Devises"},
}
SECTORS = {
    "Technologie": "XLK", "Finance": "XLF", "Santé": "XLV",
    "Énergie": "XLE", "Industrie": "XLI", "Matériaux": "XLB",
    "Consommation discrétionnaire": "XLY",
}
CRYPTO_IDS = {"Bitcoin": "bitcoin", "Ethereum": "ethereum", "Solana": "solana"}
FRED_SERIES = {
    "Fed funds (%)": {"id": "FEDFUNDS", "unit": "%", "frequency": "mensuelle"},
    "CPI (inflation annuelle, %)": {"id": "CPIAUCSL", "unit": "% annuel calculé", "frequency": "mensuelle"},
    "Treasury 10 ans (%)": {"id": "DGS10", "unit": "%", "frequency": "quotidienne, jours ouvrés"},
    "Taux réel Treasury 10 ans (%)": {"id": "DFII10", "unit": "%", "frequency": "quotidienne, jours ouvrés"},
    "Écart crédit Baa–Treasury 10 ans (%)": {"id": "BAA10Y", "unit": "points de pourcentage", "frequency": "quotidienne, jours ouvrés"},
    "Dollar large (indice)": {"id": "DTWEXBGS", "unit": "indice", "frequency": "quotidienne, jours ouvrés"},
}
