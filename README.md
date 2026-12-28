# Global Flow Radar — MVP

Tableau de bord Streamlit en français pour examiner les rendements relatifs, des indicateurs macro et le positionnement CFTC. Ce projet n'est ni un service d'investissement ni une interface de courtage.

## Limites à connaître

- Le MVP ne calcule aucun flux net de capitaux. Rendements, volumes et variations de positions COT ne sont pas assimilés à des flux.
- Les scores 0–100 sont des rangs relatifs descriptifs sur l'univers disponible. Ce ne sont jamais des probabilités de rendement.
- Les données manquantes restent manquantes; aucun cours fictif ni valeur de remplacement n'est affiché.
- Les cours Yahoo proviennent d'un accès non officiel `yfinance`; leur disponibilité et leurs droits d'utilisation doivent être vérifiés. Consultez les [conditions Yahoo](https://legal.yahoo.com/us/en/yahoo/terms/otos/index.html) avant toute diffusion publique ou commerciale.
- COT est un positionnement en contrats, publié après la date de rapport. La réponse API utilisée expose la date du rapport mais pas la date de publication par ligne.
- FRED peut réviser les séries. La date de l'observation n'est pas forcément sa date de publication.

## Fichiers

- `app.py` : interface, états des sources et graphiques.
- `global_flow_radar/collectors.py` : appels API, délais d'attente et gestion d'erreurs.
- `global_flow_radar/analytics.py` : rendements, score relatif, historique as-of et changements.
- `global_flow_radar/config.py` : univers de départ et séries FRED.
- `tests/` : tests de calculs et de réponses d'API simulées.
- `CONDITIONS.md` : conditions d'utilisation affichées dans l'app.

## Sources gratuites et replis

| Source | Données | Accès et comportement si absent |
|---|---|---|
| Yahoo Finance via yfinance | Cours ajustés quotidiens d'ETF | Pas de clé. Accès non officiel pouvant échouer, être limité ou soumis à des conditions; l'app affiche l'erreur et ne substitue aucune donnée. |
| CoinGecko Demo | Prix historiques crypto agrégés en USD | Compte/clé Demo gratuits. Sans clé ou si l'API échoue, la crypto est indiquée comme non configurée/indisponible. Repli à 0 € : laisser cette source inactive; ne pas fabriquer les prix. |
| FRED | Fed funds, CPI, Treasury 10 ans, dollar | Compte et clé FRED. Chaque utilisateur doit employer sa propre clé selon les [règles officielles](https://fred.stlouisfed.org/docs/api/api_key.html). La clé se saisit dans un champ masqué, est envoyée à FRED par HTTPS et n'est pas écrite par le code dans les fichiers du projet. Sans clé, les indicateurs sont indisponibles. |
| CFTC PRE/Socrata | Managed Money long/short et position nette en contrats | Endpoint public utilisé sans clé. Données hebdomadaires retardées; date de publication par ligne non incluse par cette API. En cas d'erreur, état visible sans données inventées. |

Le cache est de 30 minutes pour les prix Yahoo, 1 heure pour CoinGecko et 6 heures pour FRED/CFTC. « Actualiser » vide le cache. Les appels HTTP ont un délai maximal.

## Installation locale (pas à pas)

1. Installe Python 3.11 ou 3.12 depuis [python.org/downloads](https://www.python.org/downloads/).
2. Ouvre Terminal (Mac/Linux) ou PowerShell (Windows), puis place-toi dans le dossier contenant `app.py`.
3. Crée un environnement isolé et installe les bibliothèques :

```bash
python -m venv .venv
# Mac/Linux
source .venv/bin/activate
# Windows PowerShell : .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

4. Facultatif, pour CoinGecko, crée `.streamlit/secrets.toml` (ce nom exact) :

```toml
COINGECKO_DEMO_API_KEY = "ta_cle_demo"
```

Ne publie jamais ce fichier. `.gitignore` l'exclut du dépôt. FRED ne se configure pas ici : chaque utilisateur saisit sa clé dans le champ masqué de l'application.

5. Démarre l'app :

```bash
streamlit run app.py
```

Le navigateur s'ouvre normalement sur `http://localhost:8501`.

## Obtenir les clés gratuites

- Crée une clé personnelle FRED via [l'API Key FRED](https://fred.stlouisfed.org/docs/api/api_key.html). La source ne s'interroge qu'après saisie de cette clé et acceptation des conditions dans la barre latérale.
- Crée une clé CoinGecko Demo dans le [portail officiel Demo](https://docs.coingecko.com/demo/reference/authentication). Stocke-la localement dans `.streamlit/secrets.toml`, puis dans les secrets de l'app Streamlit Cloud, jamais dans Python ou GitHub.
- CFTC ne demande pas de clé pour la requête publique configurée ici.

## Créer le dépôt GitHub

1. Connecte-toi sur [github.com](https://github.com/) puis choisis **New repository**.
2. Nom suggéré : `global-flow-radar`. **Public** rend le code visible à tous; vérifie la liste de fichiers avant de publier.
3. Dans le nouveau dépôt, choisis **Add file → Upload files**. Téléverse `app.py`, `requirements.txt`, `README.md`, `CONDITIONS.md`, `.gitignore`, puis les dossiers `.streamlit/`, `global_flow_radar/` et `tests/`.
4. Ne téléverse jamais `.streamlit/secrets.toml`, `.venv/`, ou un fichier contenant une clé.
5. Clique **Commit changes**.

## Déployer sur Streamlit Community Cloud

1. Ouvre [share.streamlit.io](https://share.streamlit.io/) et connecte-toi avec GitHub.
2. Clique **Create app**, sélectionne le dépôt, la branche `main` et le fichier `app.py`.
3. Dans **Advanced settings**, choisis Python 3.12. Dans **Secrets**, colle uniquement la clé CoinGecko si tu l'as :

```toml
COINGECKO_DEMO_API_KEY = "ta_cle_demo"
```

4. Clique **Deploy**. Streamlit installe `requirements.txt` et démarre `app.py`. Sa [documentation](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) décrit cet écran; ses [conseils sur les secrets](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management) disent de ne pas committer `secrets.toml`.
5. Dans l'application déployée, vérifie le panneau « Fraîcheur, couverture et erreurs de sources ». Une URL créée ne prouve pas à elle seule que les sources API répondent.

Le présent dossier n'est pas déclaré déployé. Il faudra observer l'URL de l'app après la publication pour le confirmer.

## Vérifier les observations

- Pour les prix, compare la date de dernière observation avec la dernière séance; Yahoo peut être en panne ou en retard.
- Dans l'accordéon de l'app, vérifie source, état, date de collecte, fréquence, dernière observation, couverture et détails d'erreur.
- Dans l'onglet macro, les unités et dates par série sont montrées; « à vérifier » signifie que l'observation dépasse le seuil de fraîcheur indicatif du MVP.
- Dans le COT, vérifie la date de rapport. La date de publication par ligne n'est pas fournie par la réponse demandée.
- « — », état indisponible ou NaN signifie donnée manquante, jamais zéro.

## Calculs et biais d'anticipation

Les horizons sont des séances observées et calculés comme `100 * (prix_t / prix_t-n - 1)`. Chaque série utilise ses propres observations non manquantes. Le score standardise les rendements disponibles par horizon dans la coupe transversale, en fait la moyenne, puis classe les actifs de 0 à 100. L'univers et les valeurs manquantes modifient donc les rangs.

L'historique reconstruit les scores à des points espacés de cinq observations. À chaque date, seules les lignes allant jusqu'à cette date entrent dans le calcul (`prices.iloc[:end + 1]`). L'historique n'est pas un journal persistant; les cours ajustés ou séries FRED révisés peuvent changer des points historiques.

## Tests locaux

```bash
python -m pytest -q
```

Les tests ne doivent pas dépendre de l'accès réseau : les appels collecteurs sont simulés pour les tests. Des vérifications réseau distinctes sont à exécuter quand le réseau et les clés valides sont disponibles.
