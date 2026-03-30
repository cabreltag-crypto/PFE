import json
import logging
from datetime import datetime, timedelta
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import requests


BASE_DIR = Path(__file__).resolve().parents[2]
MODEL_DIR = BASE_DIR / "machine_learning" / "lstm_modele"

LSTM_MODEL_PATH = MODEL_DIR / "lstm_final.keras"
LABEL_ENC_PATH = MODEL_DIR / "label_encoder.pkl"
SCALERS_PATH = MODEL_DIR / "scalers_par_crypto.pkl"
METADATA_PATH = MODEL_DIR / "metadata.json"

_model = None
_label_enc = None
_scalers = None
_metadata = None


def load_metadata() -> dict:
    return json.loads(METADATA_PATH.read_text(encoding="utf-8"))


def load_artifacts():
    global _model, _label_enc, _scalers, _metadata
    if _model is not None:
        return _model, _label_enc, _scalers, _metadata

    if not LSTM_MODEL_PATH.exists():
        raise FileNotFoundError(f"Modele LSTM introuvable: {LSTM_MODEL_PATH}")

    import tensorflow as tf

    _model = tf.keras.models.load_model(LSTM_MODEL_PATH)
    _label_enc = joblib.load(LABEL_ENC_PATH)
    _scalers = joblib.load(SCALERS_PATH)
    _metadata = load_metadata()

    logging.info(
        "Modele charge: %s features, %s cryptos",
        _metadata.get("n_features"),
        _metadata.get("n_cryptos"),
    )
    return _model, _label_enc, _scalers, _metadata


def fetch_ohlcv(symbol: str, currency: str, api_key: str, history_days: int) -> pd.DataFrame:
    url = "https://min-api.cryptocompare.com/data/v2/histoday"
    params = {
        "fsym": symbol,
        "tsym": currency,
        "limit": min(history_days, 2000),
    }
    headers = {"authorization": f"Apikey {api_key}"} if api_key else {}
    resp = requests.get(url, params=params, headers=headers, timeout=15)
    resp.raise_for_status()
    payload = resp.json()

    if payload.get("Response") != "Success":
        raise ValueError(f"CryptoCompare API error: {payload.get('Message')}")

    df = pd.DataFrame(payload["Data"]["Data"])
    df["date"] = pd.to_datetime(df["time"], unit="s")
    df = df.set_index("date")
    df = df.rename(columns={"volumefrom": "volume"})
    df = df[["open", "high", "low", "close", "volume"]]
    return df[df["close"] > 0].dropna()


def calculer_features(df: pd.DataFrame) -> pd.DataFrame:
    try:
        from ta.trend import MACD, EMAIndicator, SMAIndicator
        from ta.momentum import RSIIndicator
        from ta.volatility import BollingerBands, AverageTrueRange
        from ta.volume import VolumeWeightedAveragePrice
    except ImportError:
        raise ImportError("pip install ta — bibliotheque manquante")

    d = df.copy()

    for w in [7, 20, 50]:
        d[f"SMA_{w}"] = SMAIndicator(d["close"], window=w).sma_indicator()
    for w in [9, 21]:
        d[f"EMA_{w}"] = EMAIndicator(d["close"], window=w).ema_indicator()
    d["EMA_cross"] = np.where(d["EMA_9"] > d["EMA_21"], 1, -1)

    d["RSI_14"] = RSIIndicator(d["close"], window=14).rsi()
    d["RSI_signal"] = np.where(d["RSI_14"] < 30, 1, np.where(d["RSI_14"] > 70, -1, 0))

    macd = MACD(d["close"], window_slow=26, window_fast=12, window_sign=9)
    d["MACD_line"] = macd.macd()
    d["MACD_signal"] = macd.macd_signal()
    d["MACD_hist"] = macd.macd_diff()
    d["MACD_cross"] = np.where(d["MACD_line"] > d["MACD_signal"], 1, -1)

    bb = BollingerBands(d["close"], window=20, window_dev=2)
    d["BB_upper"] = bb.bollinger_hband()
    d["BB_lower"] = bb.bollinger_lband()
    d["BB_width"] = bb.bollinger_wband()
    d["BB_pct"] = bb.bollinger_pband()
    d["BB_signal"] = np.where(d["close"] < d["BB_lower"], 1, np.where(d["close"] > d["BB_upper"], -1, 0))

    d["ATR_14"] = AverageTrueRange(d["high"], d["low"], d["close"], window=14).average_true_range()
    d["ATR_pct"] = d["ATR_14"] / d["close"] * 100

    d["VWAP_14"] = VolumeWeightedAveragePrice(
        d["high"], d["low"], d["close"], d["volume"], window=14
    ).volume_weighted_average_price()
    d["VWAP_signal"] = np.where(d["close"] > d["VWAP_14"], 1, -1)
    d["volume_MA20"] = d["volume"].rolling(20).mean()
    d["volume_ratio"] = d["volume"] / d["volume_MA20"]

    d["return_1d"] = d["close"].pct_change(1)
    d["return_7d"] = d["close"].pct_change(7)
    d["log_return"] = np.log(d["close"] / d["close"].shift(1))
    d["volatil_hist"] = d["log_return"].rolling(14).std() * np.sqrt(365) * 100
    d["momentum_14"] = d["close"] / d["close"].shift(14) - 1
    d["range_norm"] = (d["high"] - d["low"]) / d["close"]

    rsi_sig = np.where(d["RSI_14"] < 30, 1, np.where(d["RSI_14"] > 70, -1, 0))
    macd_sig = np.where(d["MACD_line"] > d["MACD_hist"], 1, -1)
    bb_sig = np.where(
        d["close"] < d["BB_lower"], 1,
        np.where(d["close"] > d["BB_upper"], -1, 0)
    )
    vwap_sig = np.where(d["close"] > d["VWAP_14"], 1, -1)
    d["signal_composite"] = rsi_sig + macd_sig + bb_sig + vwap_sig + d["EMA_cross"].fillna(0)

    d.replace([np.inf, -np.inf], np.nan, inplace=True)
    return d.dropna()


def _label_signal(val: float) -> dict:
    if val >= 3:
        return {"label": "Fort signal achat", "color": "success"}
    if val >= 1:
        return {"label": "Signal achat modere", "color": "info"}
    if val == 0:
        return {"label": "Neutre", "color": "secondary"}
    if val >= -2:
        return {"label": "Signal vente modere", "color": "warning"}
    return {"label": "Fort signal vente", "color": "danger"}


def run_lstm_prediction(
    symbol: str,
    currency: str = "USD",
    api_key: str = "",
    history_days: int = 730,
    target_date: str | None = None,
) -> dict:
    model, le, scalers, meta = load_artifacts()

    features_modele = meta["features"]
    horizons = meta["horizons"]
    seq_len = meta["seq_len"]
    cryptos_connues = meta["cryptos_list"]

    df_raw = fetch_ohlcv(symbol, currency, api_key, history_days)
    if len(df_raw) < seq_len + 30:
        raise ValueError(
            f"Donnees insuffisantes: {len(df_raw)} jours (min: {seq_len + 30})"
        )

    df_feat = calculer_features(df_raw)
    manquantes = [f for f in features_modele if f not in df_feat.columns]
    if manquantes:
        raise ValueError(f"Features manquantes: {manquantes}")

    if symbol in scalers:
        try:
            X_norm = scalers[symbol].transform(df_feat[features_modele])
        except Exception:
            from sklearn.preprocessing import StandardScaler
            sc = StandardScaler()
            X_norm = sc.fit_transform(df_feat[features_modele])
    else:
        from sklearn.preprocessing import StandardScaler
        sc = StandardScaler()
        X_norm = sc.fit_transform(df_feat[features_modele])
        logging.warning("%s absent du modele — scaler a la volee", symbol)

    if symbol in cryptos_connues:
        sym_idx = int(le.transform([symbol])[0])
    else:
        sym_idx = 0
        logging.warning("%s inconnu du modele — fallback sym_idx=0", symbol)

    X_seq = X_norm[-seq_len:].reshape(1, seq_len, len(features_modele))
    X_sym = np.array([[sym_idx]])

    pred_rendements = model.predict([X_seq, X_sym], verbose=0)[0]

    prix_actuel = float(df_feat["close"].iloc[-1])
    date_derniere = df_feat.index[-1]
    vol_14 = float(df_feat["volatil_hist"].iloc[-1]) / 100

    predictions = []
    for i, h in enumerate(horizons):
        rdt = float(pred_rendements[i])
        prix_pred = prix_actuel * (1 + rdt)
        marge = prix_pred * vol_14 * np.sqrt(h / 365)
        predictions.append(
            {
                "horizon": h,
                "date": (date_derniere + timedelta(days=h)).strftime("%Y-%m-%d"),
                "prix": round(prix_pred, 6),
                "rendement_pct": round(rdt * 100, 2),
                "lower": round(prix_pred - marge, 6),
                "upper": round(prix_pred + marge, 6),
                "direction": "HAUSSE" if rdt > 0 else "BAISSE",
            }
        )

    target_prediction = None
    if target_date:
        try:
            dt_cible = datetime.strptime(target_date, "%Y-%m-%d")
            jours = (dt_cible - date_derniere.to_pydatetime()).days
            if jours <= 0:
                raise ValueError("La date cible doit etre dans le futur.")
            if jours > 365:
                raise ValueError("Horizon maximum: 365 jours.")
            rdt_c = float(np.interp(jours, horizons, pred_rendements))
            prix_c = prix_actuel * (1 + rdt_c)
            marge_c = prix_c * vol_14 * np.sqrt(jours / 365)
            target_prediction = {
                "date": target_date,
                "horizon_jours": jours,
                "prix": round(prix_c, 6),
                "rendement_pct": round(rdt_c * 100, 2),
                "lower": round(prix_c - marge_c, 6),
                "upper": round(prix_c + marge_c, 6),
                "direction": "HAUSSE" if rdt_c > 0 else "BAISSE",
            }
        except ValueError as e:
            target_prediction = {"error": str(e)}

    signal_val = float(df_feat["signal_composite"].iloc[-1])
    signal = {"valeur": signal_val, **_label_signal(signal_val)}

    hist_df = df_feat.tail(min(len(df_feat), history_days))

    return {
        "historical_dates": hist_df.index.strftime("%Y-%m-%d").tolist(),
        "historical_prices": [round(float(p), 6) for p in hist_df["close"].tolist()],
        "predictions": predictions,
        "target_prediction": target_prediction,
        "prix_actuel": round(prix_actuel, 6),
        "date_derniere": date_derniere.strftime("%Y-%m-%d"),
        "symbol": symbol,
        "currency": currency,
        "signal_actuel": signal,
        "indicateurs": {
            "RSI_14": round(float(df_feat["RSI_14"].iloc[-1]), 2),
            "MACD_hist": round(float(df_feat["MACD_hist"].iloc[-1]), 6),
            "BB_pct": round(float(df_feat["BB_pct"].iloc[-1]), 3),
            "ATR_pct": round(float(df_feat["ATR_pct"].iloc[-1]), 3),
            "volume_ratio": round(float(df_feat["volume_ratio"].iloc[-1]), 2),
            "momentum_14": round(float(df_feat["momentum_14"].iloc[-1]) * 100, 2),
            "signal_composite": round(signal_val, 1),
        },
        "modele_info": {
            "n_features": meta["n_features"],
            "n_cryptos": meta["n_cryptos"],
            "horizons": horizons,
            "seq_len": seq_len,
            "connu": symbol in cryptos_connues,
        },
    }
