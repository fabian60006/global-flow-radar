"""Univers initial et séries macroéconomiques."""

ASSETS = {
    "Actions US": {"ticker": "SPY", "type": "ETF actions", "sector": "Marché US"},
    "Actions Europe": {"ticker": "VGK", "type": "ETF actions", "sector": "Europe"},
    "Actions émergentes": {"ticker": "EEM", "type": "ETF actions", "sector": "Marchés émergents"},
    "Obligations US longues": {"ticker": "TLT", "type": "ETF obligataire", "sector": "Obligations"},
    "Or": {"ticker": "GLD", "type": "ETF matières premières", "sector": "Métaux précieux"},
    "Pétrole": {"ticker": "USO", "type": "ETF matières premières", "sector": "Énergie"},
    "Dollar US": {"ticker": "UUP", "type": "ETF devises", "sector": "Devises"},
}
SECTORS = {
    "Technologie": "XLK", "Finance": "XLF", "Santé": "XLV",
    "Énergie": "XLE", "Industrie": "XLI", "Consommation discrétionnaire": "XLY",
}
CRYPTO_IDS = {"Bitcoin": "bitcoin", "Ethereum": "ethereum", "Solana": "solana"}
FRED_SERIES = {
    "Fed funds (%)": {"id": "FEDFUNDS", "unit": "%", "frequency": "mensuelle"},
    "CPI (inflation annuelle, %)": {"id": "CPIAUCSL", "unit": "% annuel calculé", "frequency": "mensuelle"},
    "Treasury 10 ans (%)": {"id": "DGS10", "unit": "%", "frequency": "quotidienne, jours ouvrés"},
    "Dollar large (indice)": {"id": "DTWEXBGS", "unit": "indice", "frequency": "quotidienne, jours ouvrés"},
}
