import datetime as dt
from django.utils import timezone
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


BASE_URL = "https://min-api.cryptocompare.com"
_SESSION = None


def _get_session():
    global _SESSION
    if _SESSION is None:
        retry = Retry(
            total=3,
            backoff_factor=0.5,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET"],
        )
        adapter = HTTPAdapter(max_retries=retry)
        _SESSION = requests.Session()
        _SESSION.mount("https://", adapter)
        _SESSION.mount("http://", adapter)
    return _SESSION


def _get_json(path, params=None, api_key=None):
    url = f"{BASE_URL}{path}"
    headers = {"authorization": f"Apikey {api_key}"} if api_key else {}
    resp = _get_session().get(url, params=params or {}, headers=headers, timeout=30)
    resp.raise_for_status()
    return resp.json()


def fetch_coin_list(api_key=None):
    data = _get_json("/data/all/coinlist", api_key=api_key)
    return data.get("Data", {})


def fetch_top_by_volume(limit=100, page=0, tsym="USD", api_key=None):
    params = {"tsym": tsym, "limit": limit, "page": page}
    data = _get_json("/data/top/totalvolfull", params=params, api_key=api_key)
    return data


def fetch_top_by_volume_paged(top_n=500, tsym="USD", api_key=None):
    """
    CryptoCompare limite le toplist a 100 par page.
    On paginate pour atteindre top_n.
    """
    all_rows = []
    page_size = 100
    pages = (top_n + page_size - 1) // page_size
    for page in range(pages):
        data = fetch_top_by_volume(limit=page_size, page=page, tsym=tsym, api_key=api_key)
        rows = data.get("Data", []) if isinstance(data, dict) else []
        all_rows.extend(rows)
        if len(rows) < page_size:
            break
    return all_rows[:top_n]


def fetch_current_prices(symbols, tsym="USD", api_key=None):
    if not symbols:
        return {}
    params = {"fsyms": ",".join(symbols), "tsyms": tsym}
    data = _get_json("/data/pricemultifull", params=params, api_key=api_key)
    raw = data.get("RAW", {})
    results = {}
    for sym, payload in raw.items():
        fiat_data = payload.get(tsym, {})
        results[sym] = {
            "price": fiat_data.get("PRICE"),
            "last_update": _to_datetime(fiat_data.get("LASTUPDATE")),
            "source": "CryptoCompare",
        }
    return results


def fetch_historical_daily(symbol, tsym="USD", limit=180, api_key=None):
    params = {"fsym": symbol, "tsym": tsym, "limit": limit}
    data = _get_json("/data/v2/histoday", params=params, api_key=api_key)
    payload = data.get("Data", {}).get("Data", [])
    rows = []
    for item in payload:
        rows.append(
            {
                "date": _to_date(item.get("time")),
                "open": item.get("open"),
                "high": item.get("high"),
                "low": item.get("low"),
                "close": item.get("close"),
                "volumefrom": item.get("volumefrom"),
                "volumeto": item.get("volumeto"),
                "source": "CryptoCompare",
            }
        )
    return rows


def fetch_social_latest(coin_id, api_key=None):
    params = {"coinId": coin_id}
    return _get_json("/data/social/coin/latest", params=params, api_key=api_key)


def fetch_social_histo_daily(coin_id, limit=180, api_key=None):
    params = {"coinId": coin_id, "limit": limit}
    return _get_json("/data/social/coin/histo/day", params=params, api_key=api_key)


def fetch_onchain_latest(symbol, api_key=None):
    params = {"fsym": symbol}
    return _get_json("/data/blockchain/latest", params=params, api_key=api_key)


def fetch_onchain_histo_daily(symbol, limit=180, api_key=None):
    params = {"fsym": symbol, "limit": limit}
    return _get_json("/data/blockchain/histo/day", params=params, api_key=api_key)


def fetch_orderbook_l1(symbol, tsym="USD", exchange="Binance", api_key=None):
    params = {"fsym": symbol, "tsym": tsym, "exchange": exchange}
    return _get_json("/data/ob/l1/top", params=params, api_key=api_key)


def _to_datetime(unix_ts):
    if not unix_ts:
        return None
    return timezone.make_aware(
        dt.datetime.utcfromtimestamp(int(unix_ts)),
        timezone=dt.timezone.utc,
    )


def _to_date(unix_ts):
    if not unix_ts:
        return None
    return dt.datetime.utcfromtimestamp(int(unix_ts)).date()
