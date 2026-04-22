"""
Low-level Binance Futures Testnet REST client.

Handles:
- HMAC-SHA256 request signing
- Timestamp & recvWindow management
- HTTP session with retry logic
- Structured logging of every request / response
"""

from __future__ import annotations

import hashlib
import hmac
import time
from typing import Any, Dict, Optional
from urllib.parse import urlencode

import requests
from requests.adapters import HTTPAdapter, Retry

from .logging_config import get_logger

logger = get_logger("client")

# ── Defaults ──────────────────────────────────────────────────────────────────

TESTNET_BASE_URL = "https://testnet.binancefuture.com"
DEFAULT_RECV_WINDOW = 5_000   # ms
REQUEST_TIMEOUT = 10          # seconds

_RETRY_STRATEGY = Retry(
    total=3,
    backoff_factor=0.5,
    status_forcelist=[429, 500, 502, 503, 504],
    allowed_methods=["GET", "POST", "DELETE"],
)


# ── Exceptions ────────────────────────────────────────────────────────────────

class BinanceAPIError(Exception):
    """Wraps an error response from the Binance REST API."""

    def __init__(self, code: int, message: str, http_status: int = 0):
        self.code = code
        self.message = message
        self.http_status = http_status
        super().__init__(f"Binance API error {code}: {message}")


class BinanceNetworkError(Exception):
    """Raised when a network-level failure occurs."""


# ── Client ────────────────────────────────────────────────────────────────────

class BinanceFuturesClient:
    """
    Thin wrapper around the Binance USDT-M Futures REST API (testnet).

    Parameters
    ----------
    api_key:    Testnet API key.
    api_secret: Testnet API secret.
    base_url:   Override the default testnet URL (useful for mocking).
    recv_window: Milliseconds the server will accept the request after timestamp.
    """

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        base_url: str = TESTNET_BASE_URL,
        recv_window: int = DEFAULT_RECV_WINDOW,
    ):
        if not api_key or not api_secret:
            raise ValueError("api_key and api_secret must not be empty.")

        self._api_key = api_key
        self._api_secret = api_secret.encode()
        self.base_url = base_url.rstrip("/")
        self.recv_window = recv_window

        self._session = self._build_session()
        logger.info("BinanceFuturesClient initialised — base_url=%s", self.base_url)

    # ── Internal helpers ──────────────────────────────────────────────────────

    @staticmethod
    def _build_session() -> requests.Session:
        session = requests.Session()
        adapter = HTTPAdapter(max_retries=_RETRY_STRATEGY)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        return session

    @staticmethod
    def _timestamp() -> int:
        return int(time.time() * 1000)

    def _sign(self, params: Dict[str, Any]) -> str:
        query = urlencode(params)
        return hmac.new(self._api_secret, query.encode(), hashlib.sha256).hexdigest()

    def _headers(self) -> Dict[str, str]:
        return {"X-MBX-APIKEY": self._api_key}

    def _signed_params(self, params: Dict[str, Any]) -> Dict[str, Any]:
        params["timestamp"] = self._timestamp()
        params["recvWindow"] = self.recv_window
        params["signature"] = self._sign(params)
        return params

    # ── HTTP layer ────────────────────────────────────────────────────────────

    def _request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
        signed: bool = False,
    ) -> Any:
        url = f"{self.base_url}{endpoint}"
        params = dict(params or {})

        if signed:
            params = self._signed_params(params)

        logger.debug(
            "→ %s %s  params=%s",
            method.upper(),
            endpoint,
            {k: v for k, v in params.items() if k != "signature"},
        )

        try:
            response = self._session.request(
                method=method,
                url=url,
                params=params if method.upper() == "GET" else None,
                data=params if method.upper() == "POST" else None,
                headers=self._headers(),
                timeout=REQUEST_TIMEOUT,
            )
        except requests.exceptions.ConnectionError as exc:
            logger.error("Network connection error: %s", exc)
            raise BinanceNetworkError(f"Connection error: {exc}") from exc
        except requests.exceptions.Timeout as exc:
            logger.error("Request timed out: %s", exc)
            raise BinanceNetworkError(f"Request timed out: {exc}") from exc
        except requests.exceptions.RequestException as exc:
            logger.error("Unexpected request error: %s", exc)
            raise BinanceNetworkError(f"Request failed: {exc}") from exc

        logger.debug("← HTTP %s  body=%s", response.status_code, response.text[:500])

        data = response.json()

        # Binance error responses include a 'code' key that is negative
        if isinstance(data, dict) and data.get("code", 0) < 0:
            logger.error(
                "API error — code=%s msg=%s", data["code"], data.get("msg", "")
            )
            raise BinanceAPIError(
                code=data["code"],
                message=data.get("msg", "Unknown error"),
                http_status=response.status_code,
            )

        return data

    # ── Public API wrappers ───────────────────────────────────────────────────

    def get_exchange_info(self) -> Dict[str, Any]:
        """Fetch exchange info (symbol rules, filters, etc.)."""
        return self._request("GET", "/fapi/v1/exchangeInfo")

    def get_account(self) -> Dict[str, Any]:
        """Fetch account information (balances, positions)."""
        return self._request("GET", "/fapi/v2/account", signed=True)

    def place_order(self, **kwargs) -> Dict[str, Any]:
        """
        Place a futures order.

        Common keyword arguments mirror the Binance API:
            symbol, side, type, quantity, price, stopPrice,
            timeInForce, reduceOnly, newClientOrderId …
        """
        logger.info(
            "Placing order — symbol=%s side=%s type=%s qty=%s price=%s",
            kwargs.get("symbol"),
            kwargs.get("side"),
            kwargs.get("type"),
            kwargs.get("quantity"),
            kwargs.get("price", "N/A"),
        )
        result = self._request("POST", "/fapi/v1/order", params=kwargs, signed=True)
        logger.info(
            "Order placed — orderId=%s status=%s",
            result.get("orderId"),
            result.get("status"),
        )
        return result

    def get_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        """Query an existing order by orderId."""
        params = {"symbol": symbol, "orderId": order_id}
        return self._request("GET", "/fapi/v1/order", params=params, signed=True)

    def cancel_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        """Cancel an open order."""
        params = {"symbol": symbol, "orderId": order_id}
        return self._request("DELETE", "/fapi/v1/order", params=params, signed=True)

    def get_open_orders(self, symbol: Optional[str] = None) -> list:
        """Fetch open orders, optionally filtered by symbol."""
        params = {}
        if symbol:
            params["symbol"] = symbol
        return self._request("GET", "/fapi/v1/openOrders", params=params, signed=True)
