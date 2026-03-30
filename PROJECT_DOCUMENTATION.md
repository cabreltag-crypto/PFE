# Documentation Projet - Chatbot Crypto + ML

Ce document decrit ce qui a ete mis en place dans le projet, et comment cela fonctionne.
Il est destine a servir de reference technique, notamment pour la partie machine learning
et le calcul des indicateurs.

---

## 1. Vue d'ensemble

Le projet est un site Django qui combine :
- Un chatbot finance/crypto avec historique des conversations.
- Un module de prediction LSTM pour estimer l'evolution future des prix.
- Des outils d'ingestion CryptoCompare et d'export de datasets.

Les composants sont separes pour garder une architecture claire :
- `chatbot/views.py` : vues principales (chat + prediction).
- `chatbot/utils.py` : helpers conversation + titre.
- `chatbot/prediction/lstm_predictor.py` : logique ML de prediction.
- `machine_learning/lstm_modele/` : artefacts du modele entraine.

---

## 2. Chatbot (Gemini)

### 2.1 Fonctionnement
- Les messages utilisateur sont sauvegardes en base (table `Message`).
- La conversation active est geree par session et par utilisateur.
- Le bot utilise Gemini (LangChain + `ChatGoogleGenerativeAI`).
- Un prompt systeme fixe le cadre : finance/crypto, reponses en francais.
- L'historique recent (6 messages) est envoye au modele pour garder le contexte.

### 2.2 Titres automatiques
Fichier : `chatbot/utils.py`
- La fonction `generate_conversation_title` genere un titre court avec Gemini.
- Si Gemini echoue, un fallback local genere un titre a partir de mots-cles.
- Si l'utilisateur renomme la conversation, le titre est marque comme "fixe".

---

## 3. Prediction ML (LSTM)

### 3.1 Organisation
Fichiers principaux :
- `chatbot/prediction/lstm_predictor.py`
- `machine_learning/lstm_modele/` (artefacts du modele)

L'objectif est d'eviter de surcharger `views.py` :
la logique ML est isolee dans un module dedie.

### 3.2 Artefacts ML utilises
Le modele charge ces fichiers :
- `machine_learning/lstm_modele/lstm_final.keras` : modele LSTM entraine.
- `machine_learning/lstm_modele/label_encoder.pkl` : mapping des symboles crypto.
- `machine_learning/lstm_modele/scalers_par_crypto.pkl` : scalers par crypto.
- `machine_learning/lstm_modele/metadata.json` : liste des features et horizons.

Le `metadata.json` contient :
- `features` : liste des variables exactes attendues par le modele.
- `horizons` : jours de prediction (ex: 1, 7, 14, 30).
- `seq_len` : longueur de sequence LSTM (ex: 60).
- `cryptos_list` : cryptos autorisees pour la prediction.

### 3.3 Pipeline de prediction
Fichier : `chatbot/prediction/lstm_predictor.py`

1. Chargement des artefacts (modele + encoders + metadata).
2. Recuperation des donnees OHLCV via CryptoCompare (endpoint `histoday`).
3. Calcul des indicateurs techniques (features).
4. Normalisation des features avec le scaler de la crypto.
5. Construction de la sequence LSTM (forme [1, seq_len, n_features]).
6. Prediction des rendements sur plusieurs horizons.
7. Conversion en prix futurs + intervalle de confiance simple.
8. Construction de la reponse pour affichage.

---

## 4. Calcul des indicateurs techniques

Les features sont calculees a partir des donnees OHLCV.
La bibliotheque `ta` est utilisee pour garantir des indicateurs coherents.

### 4.1 Liste des indicateurs (extrait de `metadata.json`)
Exemples :
- RSI 14
- MACD (ligne, signal, histogramme)
- Bandes de Bollinger (upper, lower, width, pct, signal)
- EMA 9 / EMA 21 + cross
- SMA 7 / 20 / 50
- ATR 14 et ATR %
- VWAP 14 + signal
- log_return, return_1d, return_7d
- momentum_14
- volatil_hist
- volume_MA20, volume_ratio
- signal_composite

### 4.2 Regles des signaux
Les signaux sont construits pour alimenter le modele :
- `RSI_signal` :
  - RSI < 30 -> 1 (achat)
  - RSI > 70 -> -1 (vente)
  - sinon -> 0
- `VWAP_signal` :
  - close > VWAP -> 1
  - sinon -> -1
- `MACD_cross` :
  - MACD_line > MACD_signal -> 1
  - sinon -> -1
- `BB_signal` :
  - close < BB_lower -> 1
  - close > BB_upper -> -1
  - sinon -> 0
- `EMA_cross` :
  - EMA_9 > EMA_21 -> 1
  - sinon -> -1

Le `signal_composite` est la somme de plusieurs signaux
pour donner un indicateur global de tendance.

---

## 5. Page Prediction (UI)

Template : `chatbot/templates/chatbot/prediction_crypto.html`

Fonctions :
- Liste deroulante avec uniquement les cryptos presentes dans `metadata.json`.
- Choix de la date cible et de l'historique utilise.
- Affichage des predictions multi-horizons.
- Indicateurs techniques affiches en table.
- Graphe historique + horizons de prediction (Chart.js).

---

## 6. Configuration

Dans `PFE/settings.py` :
- `GOOGLE_API_KEY` : cle Gemini.
- `GEMINI_MODEL` : modele utilise (ex: `gemini-2.5-flash`).
- `CRYPTOCOMPARE_API_KEY` : cle CryptoCompare.

---

## 7. Conseils pour le debug

- Si Gemini renvoie une erreur 404 :
  verifier `GEMINI_MODEL` et essayer un autre modele.
- Si une prediction echoue sur "features manquantes" :
  verifier que les features calculees correspondent a `metadata.json`.
- Si l'API CryptoCompare est rate-limit :
  reduire la frequence ou limiter les calls.

---

## 8. Emplacements clefs

- `chatbot/views.py` : endpoints et orchestration.
- `chatbot/utils.py` : titres et conversations.
- `chatbot/prediction/lstm_predictor.py` : pipeline ML.
- `machine_learning/lstm_modele/` : artefacts du modele.
- `chatbot/templates/chatbot/prediction_crypto.html` : interface prediction.

---

## 9. Schema de flux (texte)

### 9.1 Flux chatbot (Gemini)
1. Utilisateur envoie un message.
2. Message sauvegarde en base (Message).
3. Historique recent + prompt systeme prepares.
4. Appel Gemini (LangChain).
5. Reponse sauvegardee en base.
6. Reponse renvoyee au front.

### 9.2 Flux prediction LSTM
1. Utilisateur choisit une crypto + date cible.
2. Vue Django charge la liste des cryptos (metadata.json).
3. Chargement du modele + encoders + scalers.
4. Requete CryptoCompare pour OHLCV.
5. Calcul des indicateurs techniques (features).
6. Normalisation + creation de sequence LSTM.
7. Prediction multi-horizons.
8. Construction des prix futurs + IC.
9. Affichage des resultats (table + graphe).

---

## 10. Schema de flux (diagramme texte)

Chatbot :
```
User -> Django view -> DB (Message)
                -> Gemini (LLM) -> Response
                -> DB (Message) -> Frontend
```

Prediction LSTM :
```
User -> /prediction/ -> Django view
     -> load metadata (cryptos_list)
     -> load model + scalers
     -> CryptoCompare (OHLCV)
     -> Features (TA)
     -> LSTM -> Predictions
     -> Frontend (table + chart)
```
