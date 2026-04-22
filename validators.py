"""
Input validation for the Binance Futures Trading Bot.
All validation is centralised here so the CLI and API layers stay clean.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Optional

from .logging_config import get_logger

logger = get_logger("validators")

# ── Constants ─────────────────────────────────────────────────────────────────

VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_MARKET"}

# Binance minimum notional / quantity limits (testnet mirrors mainnet rules)
MIN_QUANTITY = Decimal("0.001")
MIN_PRICE = Decimal("0.01")
MAX_PRICE = Decimal("10_000_000")


# ── Exceptions ────────────────────────────────────────────────────────────────

class ValidationError(ValueError):
    """Raised when user-supplied input fails validation."""


# ── Helpers ───────────────────────────────────────────────────────────────────

def _to_decimal(value: str | float | Decimal, field: str) -> Decimal:
    try:
        d = Decimal(str(value))
    except InvalidOperation:
        raise ValidationError(f"'{field}' must be a valid number, got: {value!r}")
    return d


# ── Public validators ─────────────────────────────────────────────────────────

def validate_symbol(symbol: str) -> str:
    """Normalise and basic-check a trading symbol."""
    symbol = symbol.strip().upper()
    if not symbol:
        raise ValidationError("Symbol cannot be empty.")
    if not symbol.isalnum():
        raise ValidationError(
            f"Symbol must be alphanumeric (e.g. BTCUSDT), got: {symbol!r}"
        )
    logger.debug("Symbol validated: %s", symbol)
    return symbol


def validate_side(side: str) -> str:
    """Ensure side is BUY or SELL."""
    side = side.strip().upper()
    if side not in VALID_SIDES:
        raise ValidationError(
            f"Side must be one of {sorted(VALID_SIDES)}, got: {side!r}"
        )
    logger.debug("Side validated: %s", side)
    return side


def validate_order_type(order_type: str) -> str:
    """Ensure order type is supported."""
    order_type = order_type.strip().upper()
    if order_type not in VALID_ORDER_TYPES:
        raise ValidationError(
            f"Order type must be one of {sorted(VALID_ORDER_TYPES)}, got: {order_type!r}"
        )
    logger.debug("Order type validated: %s", order_type)
    return order_type


def validate_quantity(quantity: str | float | Decimal) -> Decimal:
    """Ensure quantity is a positive Decimal above the minimum."""
    qty = _to_decimal(quantity, "quantity")
    if qty <= 0:
        raise ValidationError(f"Quantity must be positive, got: {qty}")
    if qty < MIN_QUANTITY:
        raise ValidationError(
            f"Quantity must be >= {MIN_QUANTITY}, got: {qty}"
        )
    logger.debug("Quantity validated: %s", qty)
    return qty


def validate_price(
    price: Optional[str | float | Decimal],
    order_type: str,
) -> Optional[Decimal]:
    """
    Validate price field.

    - MARKET orders: price must be None/empty (ignored if provided, with a warning).
    - LIMIT / STOP_MARKET orders: price is required and must be > 0.
    """
    order_type = order_type.strip().upper()

    if order_type in ("MARKET", "STOP_MARKET"):
        if price is not None and str(price).strip() != "":
            logger.warning(
                "Price was supplied for a %s order; it will be ignored.", order_type
            )
        return None

    # For LIMIT price is mandatory
    if price is None or str(price).strip() == "":
        raise ValidationError(
            f"Price is required for {order_type} orders."
        )

    p = _to_decimal(price, "price")
    if p <= 0:
        raise ValidationError(f"Price must be positive, got: {p}")
    if p < MIN_PRICE:
        raise ValidationError(f"Price must be >= {MIN_PRICE}, got: {p}")
    if p > MAX_PRICE:
        raise ValidationError(
            f"Price must be <= {MAX_PRICE}, got: {p} (sanity check failed)"
        )
    logger.debug("Price validated: %s", p)
    return p


def validate_stop_price(
    stop_price: Optional[str | float | Decimal],
    order_type: str,
) -> Optional[Decimal]:
    """
    Validate stop_price for STOP_MARKET orders.
    """
    order_type = order_type.strip().upper()

    if order_type != "STOP_MARKET":
        return None

    if stop_price is None or str(stop_price).strip() == "":
        raise ValidationError("stop_price is required for STOP_MARKET orders.")

    sp = _to_decimal(stop_price, "stop_price")
    if sp <= 0:
        raise ValidationError(f"stop_price must be positive, got: {sp}")
    logger.debug("Stop price validated: %s", sp)
    return sp


def validate_all(
    *,
    symbol: str,
    side: str,
    order_type: str,
    quantity: str | float | Decimal,
    price: Optional[str | float | Decimal] = None,
    stop_price: Optional[str | float | Decimal] = None,
) -> dict:
    """
    Run all validators and return a clean dict ready for the API layer.

    Raises ValidationError on the first problem encountered.
    """
    clean = {
        "symbol": validate_symbol(symbol),
        "side": validate_side(side),
        "order_type": validate_order_type(order_type),
        "quantity": validate_quantity(quantity),
        "price": validate_price(price, order_type),
        "stop_price": validate_stop_price(stop_price, order_type),
    }
    logger.info(
        "Input validated — symbol=%s side=%s type=%s qty=%s price=%s stop=%s",
        clean["symbol"],
        clean["side"],
        clean["order_type"],
        clean["quantity"],
        clean["price"],
        clean["stop_price"],
    )
    return clean
