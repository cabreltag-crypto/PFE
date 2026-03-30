# Datasets crypto

Ce dossier contient les exports de la base de donnees pour l'entrainement
des futurs modeles de prediction.

## Exports par defaut
Par defaut, seule la serie OHLCV est exportee.

```
python manage.py export_crypto_dataset
```

Fichiers generes :
- `datasets/crypto_history.csv`
- `datasets/crypto_history.parquet`

## Exports optionnels
```
python manage.py export_crypto_dataset --export-social --export-onchain --export-orderbook
```

Fichiers generes :
- `datasets/crypto_social_daily.csv` / `.parquet`
- `datasets/crypto_onchain_daily.csv` / `.parquet`
- `datasets/crypto_orderbook_snapshot.csv` / `.parquet`

## Format CSV (par defaut)
Colonnes:
- symbol
- name
- date
- open
- high
- low
- close
- volume_from
- volume_to
- currency

Fichier genere par la commande d'export par defaut.
