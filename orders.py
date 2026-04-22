"""
Order placement logic for the Binance Futures Trading Bot.

This module sits between the CLI layer and the raw BinanceFuturesClient,
providing typed helpers for each order type and a consistent result format.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Dict, Optional

from .client import BinanceFuturesClient
from .logging_config import get_logger

logger = get_logger("orders")


# ── Result dataclass ──────────────────────────────────────────────────────────

@dataclass
class OrderResult:
    """Normalised view of a Binance order response."""

    success: bool
    order_id: Optional[int] = None
    client_order_id: Optional[str] = None
    symbol: Optional[str] = None
    side: Optional[str] = None
    order_type: Optional[str] = None
    status: Optional[str] = None
    orig_qty: Optional[str] = None
    executed_qty: Optional[str] = None
    avg_price: Optional[str] = None
    price: Optional[str] = None
    stop_price: Optional[str] = None
    time_in_force: Optional[str] = None
    error_code: Optional[int] = None
    error_message: Optional[str] = None
    raw: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_response(cls, data: Dict[str, Any]) -> "OrderResult":
        return cls(
            success=True,
            order_id=data.get("orderId"),
            client_order_id=data.get("clientOrderId"),
            symbol=data.get("symbol"),
            side=data.get("side"),
            order_type=data.get("type"),
            status=data.get("status"),
            orig_qty=data.get("origQty"),
            executed_qty=data.get("executedQty"),
            avg_price=data.get("avgPrice"),
            price=data.get("price"),
            stop_price=data.get("stopPrice"),
            time_in_force=data.get("timeInForce"),
            raw=data,
        )

    @classmethod
    def from_error(cls, code: int, message: str) -> "OrderResult":
        return cls(
            success=False,
            error_code=code,
            error_message=message,
        )


# ── Order manager ─────────────────────────────────────────────────────────────

class OrderManager:
    """
    High-level order operations using a BinanceFuturesClient.

    Each method accepts validated Decimal values and handles the
    conversion to strings required by the Binance API.
    """

    def __init__(self, client: BinanceFuturesClient):
        self._client = client

    # ── Helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _fmt(value: Optional[Decimal]) -> Optional[str]:
        """Format a Decimal for the API (strip trailing zeros)."""
        if value is None:
            return None
        return f"{value:f}"  # fixed-point, no scientific notation

    # ── Order type methods ────────────────────────────────────────────────────

    def place_market_order(
        self,
        symbol: str,
        side: str,
        quantity: Decimal,
    ) -> OrderResult:
        """
        Place a MARKET order.

        Args:
            symbol:   Trading pair, e.g. "BTCUSDT".
            side:     "BUY" or "SELL".
            quantity: Order size.

        Returns:
            OrderResult with response details.
        """
        logger.info(
            "MARKET order → symbol=%s side=%s qty=%s", symbol, side, quantity
        )
        params: Dict[str, Any] = {
            "symbol": symbol,
            "side": side,
            "type": "MARKET",
            "quantity": self._fmt(quantity),
        }
        response = self._client.place_order(**params)
        result = OrderResult.from_response(response)
        logger.info(
            "MARKET order accepted — orderId=%s status=%s executedQty=%s avgPrice=%s",
            result.order_id,
            result.status,
            result.executed_qty,
            result.avg_price,
        )
        return result

    def place_limit_order(
        self,
        symbol: str,
        side: str,
        quantity: Decimal,
        price: Decimal,
        time_in_force: str = "GTC",
    ) -> OrderResult:
        """
        Place a LIMIT order.

        Args:
            symbol:        Trading pair.
            side:          "BUY" or "SELL".
            quantity:      Order size.
            price:         Limit price.
            time_in_force: GTC | IOC | FOK (default GTC).

        Returns:
            OrderResult with response details.
        """
        logger.info(
            "LIMIT order → symbol=%s side=%s qty=%s price=%s tif=%s",
            symbol, side, quantity, price, time_in_force,
        )
        params: Dict[str, Any] = {
            "symbol": symbol,
            "side": side,
            "type": "LIMIT",
            "quantity": self._fmt(quantity),
            "price": self._fmt(price),
            "timeInForce": time_in_force,
        }
        response = self._client.place_order(**params)
        result = OrderResult.from_response(response)
        logger.info(
            "LIMIT order accepted — orderId=%s status=%s price=%s qty=%s",
            result.order_id,
            result.status,
            result.price,
            result.orig_qty,
        )
        return result

    def place_stop_market_order(
        self,
        symbol: str,
        side: str,
        quantity: Decimal,
        stop_price: Decimal,
    ) -> OrderResult:
        """
        Place a STOP_MARKET order (bonus order type).

        The order triggers a market execution when the mark price
        reaches stop_price.

        Args:
            symbol:     Trading pair.
            side:       "BUY" or "SELL".
            quantity:   Order size.
            stop_price: Trigger price.

        Returns:
            OrderResult with response details.
        """
        logger.info(
            "STOP_MARKET order → symbol=%s side=%s qty=%s stopPrice=%s",
            symbol, side, quantity, stop_price,
        )
        params: Dict[str, Any] = {
            "symbol": symbol,
            "side": side,
            "type": "STOP_MARKET",
            "quantity": self._fmt(quantity),
            "stopPrice": self._fmt(stop_price),
        }
        response = self._client.place_order(**params)
        result = OrderResult.from_response(response)
        logger.info(
            "STOP_MARKET order accepted — orderId=%s status=%s stopPrice=%s",
            result.order_id,
            result.status,
            result.stop_price,
        )
        return result

    # ── Dispatch helper ───────────────────────────────────────────────────────

    def place_order(
        self,
        *,
        symbol: str,
        side: str,
        order_type: str,
        quantity: Decimal,
        price: Optional[Decimal] = None,
        stop_price: Optional[Decimal] = None,
        time_in_force: str = "GTC",
    ) -> OrderResult:
        """
        Unified order dispatcher — routes to the correct typed method.

        Raises:
            ValueError: If an unsupported order type is passed.
        """
        order_type = order_type.upper()

        if order_type == "MARKET":
            return self.place_market_order(symbol, side, quantity)

        if order_type == "LIMIT":
            if price is None:
                raise ValueError("price is required for LIMIT orders.")
            return self.place_limit_order(symbol, side, quantity, price, time_in_force)

        if order_type == "STOP_MARKET":
            if stop_price is None:
                raise ValueError("stop_price is required for STOP_MARKET orders.")
            return self.place_stop_market_order(symbol, side, quantity, stop_price)

        raise ValueError(f"Unsupported order type: {order_type!r}")
