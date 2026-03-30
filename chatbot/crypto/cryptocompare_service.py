from decimal import Decimal, InvalidOperation
import logging
from django.db import transaction
from django.utils import timezone

from .cryptocompare_loader import (
    fetch_coin_list,
    fetch_top_by_volume_paged,
    fetch_current_prices,
    fetch_historical_daily,
    fetch_social_histo_daily,
    fetch_social_latest,
    fetch_onchain_histo_daily,
    fetch_onchain_latest,
    fetch_orderbook_l1,
)
from ..models import (
    CryptoAsset,
    CryptoCurrentPrice,
    CryptoPriceHistory,
    CryptoSocialDaily,
    CryptoOnChainDaily,
    CryptoOrderBookSnapshot,
)


def sync_cryptocompare_top(
    api_key=None,
    top_n=500,
    tsym="USD",
    history_days=730,
    social_days=730,
    onchain_days=730,
    exchange="Binance",
    progress_callback=None,
):
    """
    Synchronise uniquement les cryptos importantes avec historique >= 6 mois.
    """
    try:
        coin_list = fetch_coin_list(api_key=api_key)
    except Exception as exc:
        logging.exception("Erreur fetch_coin_list", exc_info=exc)
        coin_list = {}

    try:
        top_assets = fetch_top_by_volume_paged(top_n=top_n, tsym=tsym, api_key=api_key)
    except Exception as exc:
        logging.exception("Erreur fetch_top_by_volume", exc_info=exc)
        top_assets = []

    logging.info("Coin list size: %s", len(coin_list))
    logging.info("Top assets size: %s", len(top_assets))
    if top_assets:
        logging.info("Top asset example: %s", top_assets[0])

    symbols = []
    for item in top_assets:
        info = item.get("CoinInfo") or {}
        sym = info.get("Name")
        if sym:
            symbols.append(sym)

    logging.info("Symbols extracted: %s", len(symbols))

    _sync_assets(coin_list, symbols, progress_callback=progress_callback)
    _sync_current_prices(symbols, tsym=tsym, api_key=api_key, progress_callback=progress_callback)
    _sync_history(
        symbols,
        tsym=tsym,
        api_key=api_key,
        history_days=history_days,
        progress_callback=progress_callback,
    )
    _sync_social(
        coin_list,
        symbols,
        api_key=api_key,
        days=social_days,
        progress_callback=progress_callback,
    )
    _sync_onchain(
        symbols,
        api_key=api_key,
        days=onchain_days,
        progress_callback=progress_callback,
    )
    _sync_orderbook(
        symbols,
        tsym=tsym,
        api_key=api_key,
        exchange=exchange,
        progress_callback=progress_callback,
    )


def _sync_assets(coin_list, symbols, progress_callback=None):
    total = len(symbols)
    for idx, sym in enumerate(symbols, start=1):
        try:
            data = coin_list.get(sym, {})
            CryptoAsset.objects.update_or_create(
                symbol=sym,
                defaults={
                    "name": data.get("CoinName", "") or data.get("FullName", "") or sym,
                    "description": data.get("Description", "") or "",
                },
            )
        except Exception as exc:
            logging.exception("Erreur sync asset %s", sym, exc_info=exc)
        _progress(progress_callback, "assets", idx, total)


def _sync_current_prices(symbols, tsym="USD", api_key=None, progress_callback=None):
    batch_size = 200
    total = len(symbols)
    for i in range(0, len(symbols), batch_size):
        batch = symbols[i : i + batch_size]
        try:
            prices = fetch_current_prices(batch, tsym=tsym, api_key=api_key)
            _save_current_prices(prices, tsym=tsym)
        except Exception as exc:
            logging.exception("Erreur sync current prices batch", exc_info=exc)
        _progress(progress_callback, "current_prices", min(i + batch_size, total), total)


@transaction.atomic
def _save_current_prices(prices, tsym="USD"):
    for sym, payload in prices.items():
        asset = CryptoAsset.objects.filter(symbol=sym).first()
        if not asset:
            continue
        CryptoCurrentPrice.objects.update_or_create(
            asset=asset,
            defaults={
                "currency": tsym,
                "price": _to_decimal(payload.get("price")),
                "source_timestamp": payload.get("last_update"),
                "source_name": payload.get("source", "CryptoCompare"),
            },
        )


def _sync_history(symbols, tsym="USD", api_key=None, history_days=180, progress_callback=None):
    total = len(symbols)
    for idx, sym in enumerate(symbols, start=1):
        asset = CryptoAsset.objects.filter(symbol=sym).first()
        if not asset:
            continue
        try:
            history = fetch_historical_daily(sym, tsym=tsym, limit=history_days, api_key=api_key)
            if not _is_history_complete(history, min_days=history_days):
                CryptoPriceHistory.objects.filter(asset=asset).delete()
                _progress(progress_callback, "history", idx, total)
                continue
            _save_history(asset, history, tsym=tsym)
        except Exception as exc:
            logging.exception("Erreur sync history %s", sym, exc_info=exc)
        _progress(progress_callback, "history", idx, total)


@transaction.atomic
def _save_history(asset, history_rows, tsym="USD"):
    for row in history_rows:
        if not row.get("date"):
            continue
        CryptoPriceHistory.objects.update_or_create(
            asset=asset,
            date=row["date"],
            currency=tsym,
            defaults={
                "open_price": _to_decimal(row.get("open")),
                "high_price": _to_decimal(row.get("high")),
                "low_price": _to_decimal(row.get("low")),
                "close_price": _to_decimal(row.get("close")),
                "volume_from": _to_decimal(row.get("volumefrom")),
                "volume_to": _to_decimal(row.get("volumeto")),
                "source_name": row.get("source", "CryptoCompare"),
            },
        )


def _sync_social(coin_list, symbols, api_key=None, days=730, progress_callback=None):
    total = len(symbols)
    for idx, sym in enumerate(symbols, start=1):
        data = coin_list.get(sym, {})
        coin_id = data.get("Id")
        if not coin_id:
            _progress(progress_callback, "social", idx, total)
            continue
        try:
            histo = fetch_social_histo_daily(coin_id, limit=days, api_key=api_key)
            _save_social_daily(sym, histo)
        except Exception:
            logging.exception("Erreur sync social %s", sym)
        _progress(progress_callback, "social", idx, total)


@transaction.atomic
def _save_social_daily(symbol, payload):
    asset = CryptoAsset.objects.filter(symbol=symbol).first()
    if not asset:
        return
    rows = payload.get("Data", []) if isinstance(payload, dict) else []
    for row in rows:
        date = _to_date(row.get("time"))
        if not date:
            continue
        CryptoSocialDaily.objects.update_or_create(
            asset=asset,
            date=date,
            defaults={
                "reddit_active_users": _to_int(row.get("reddit_active_users")),
                "reddit_posts": _to_int(row.get("reddit_posts_per_hour")),
                "reddit_comments": _to_int(row.get("reddit_comments_per_hour")),
                "twitter_followers": _to_int(row.get("twitter_followers")),
                "twitter_statuses": _to_int(row.get("twitter_statuses")),
                "github_stars": _to_int(row.get("github_stars")),
                "github_forks": _to_int(row.get("github_forks")),
                "github_commits": _to_int(row.get("github_commits")),
                "raw_json": row,
            },
        )


def _sync_onchain(symbols, api_key=None, days=730, progress_callback=None):
    total = len(symbols)
    for idx, sym in enumerate(symbols, start=1):
        try:
            histo = fetch_onchain_histo_daily(sym, limit=days, api_key=api_key)
            _save_onchain_daily(sym, histo)
        except Exception:
            logging.exception("Erreur sync onchain %s", sym)
        _progress(progress_callback, "onchain", idx, total)


@transaction.atomic
def _save_onchain_daily(symbol, payload):
    asset = CryptoAsset.objects.filter(symbol=symbol).first()
    if not asset:
        return
    rows = payload.get("Data", {}).get("Data", []) if isinstance(payload, dict) else []
    for row in rows:
        date = _to_date(row.get("time"))
        if not date:
            continue
        CryptoOnChainDaily.objects.update_or_create(
            asset=asset,
            date=date,
            defaults={
                "active_addresses": _to_float(row.get("active_addresses")),
                "tx_count": _to_float(row.get("transaction_count")),
                "tx_volume_usd": _to_float(row.get("transaction_volume_usd")),
                "hashrate": _to_float(row.get("hashrate")),
                "difficulty": _to_float(row.get("difficulty")),
                "raw_json": row,
            },
        )


def _sync_orderbook(symbols, tsym="USD", api_key=None, exchange="Binance", progress_callback=None):
    total = len(symbols)
    for idx, sym in enumerate(symbols, start=1):
        try:
            payload = fetch_orderbook_l1(sym, tsym=tsym, exchange=exchange, api_key=api_key)
            _save_orderbook(sym, payload, tsym=tsym, exchange=exchange)
        except Exception:
            logging.exception("Erreur sync orderbook %s", sym)
        _progress(progress_callback, "orderbook", idx, total)


@transaction.atomic
def _save_orderbook(symbol, payload, tsym="USD", exchange="Binance"):
    asset = CryptoAsset.objects.filter(symbol=symbol).first()
    if not asset:
        return
    data = payload.get("Data") if isinstance(payload, dict) else None
    if not data:
        return
    bid = _to_float(data.get("BID"))
    ask = _to_float(data.get("ASK"))
    spread = None
    if bid is not None and ask is not None:
        spread = ask - bid
    CryptoOrderBookSnapshot.objects.create(
        asset=asset,
        exchange=exchange,
        currency=tsym,
        bid=bid,
        ask=ask,
        spread=spread,
        raw_json=data,
    )


def _is_history_complete(history_rows, min_days=180):
    if not history_rows or len(history_rows) < min_days:
        return False
    # Vérifier les 6 derniers mois sans trous majeurs
    dates = [r.get("date") for r in history_rows if r.get("date")]
    if not dates:
        return False
    dates = sorted(dates)
    first, last = dates[0], dates[-1]
    delta_days = (last - first).days
    return delta_days >= min_days - 1


def _progress(callback, step, current, total):
    if not callback:
        return
    try:
        callback(step=step, current=current, total=total)
    except Exception:
        pass


def _to_decimal(value):
    if value is None:
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def _to_int(value):
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _to_float(value):
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _to_date(unix_ts):
    if not unix_ts:
        return None
    return timezone.datetime.utcfromtimestamp(int(unix_ts)).date()
