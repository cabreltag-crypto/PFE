# Chatbot Crypto (Django + Ollama)

## Vue d'ensemble
Ce projet Django fournit un chatbot specialise finance/crypto qui utilise **Ollama (LLaMA 3)** pour generer les reponses.
Le chatbot conserve l'historique des conversations et permet de renommer ou supprimer les conversations.
Il inclut aussi un module d'ingestion CryptoCompare pour stocker les donnees en base et exporter un dataset.

---

## Fonctionnalites
- Chat en temps reel (messages utilisateur/bot)
- Historique des conversations
- Renommage manuel des conversations (titre exact choisi)
- Suppression de conversations
- Ingestion CryptoCompare (top 500, USD, historique >= 2 ans)
- Export dataset CSV + Parquet
- Page de prediction crypto (LSTM multi-horizons + indicateurs techniques)

---

## Prerequis
- Python 3.10+
- Django
- Ollama installe + modele LLaMA 3 telecharge

---

## Installation

```bash
pip install -r requirements.txt
```

```bash
python manage.py makemigrations chatbot
python manage.py migrate
```

---

## Lancer le projet

```bash
python manage.py runserver
```

---

## Ingestion CryptoCompare

Synchroniser les 500 cryptos principales (USD) avec historique >= 2 ans
et donnees sociales / on-chain / order book :

```bash
python manage.py sync_cryptodata
```

---

## Export dataset

Export CSV + Parquet (OHLCV) :

```bash
python manage.py export_crypto_dataset
```

Sorties :
- `datasets/crypto_history.csv`
- `datasets/crypto_history.parquet`

Exports optionnels (sur demande) :
```
python manage.py export_crypto_dataset --export-social --export-onchain --export-orderbook
```

--- 

## Prediction crypto (LSTM)

La page `/prediction/` permet de lancer une prediction par crypto avec un modele LSTM
entraine hors ligne. La logique se trouve dans `chatbot/prediction/lstm_predictor.py`
pour ne pas surcharger `views.py`.

Points cles :
- La liste deroulante affiche uniquement les cryptos presentes dans
  `machine_learning/lstm_modele/metadata.json`.
- Le modele et ses artefacts sont charges depuis :
  - `machine_learning/lstm_modele/lstm_final.keras`
  - `machine_learning/lstm_modele/label_encoder.pkl`
  - `machine_learning/lstm_modele/scalers_par_crypto.pkl`
  - `machine_learning/lstm_modele/metadata.json`
- Les features sont calculees a partir des donnees CryptoCompare (OHLCV)
  et doivent correspondre a la liste `features` dans `metadata.json`.
- La cle CryptoCompare est lue depuis `settings.py` via `CRYPTOCOMPARE_API_KEY`.

Prerequis :
- Installer la dependance `ta` :
  ```bash
  pip install ta
  ```

Exemples d'utilisation :
```
/prediction/?symbol=BTC&history_days=730
/prediction/?symbol=ETH&history_days=365&target_date=2026-03-20
```

--- 

## Notes
- Le titre est genere automatiquement a la premiere question.
- Si l'utilisateur renomme une conversation, le titre n'est plus regenere.
