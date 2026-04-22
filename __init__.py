"""
Binance Futures Trading Bot — core package.

Public surface:
    BinanceFuturesClient  — low-level REST client
    OrderManager          — high-level order operations
    OrderResult           — normalised order response
    validate_all          — unified input validator
    setup_logging         — configure root logger
    get_logger            — obtain a namespaced child logger
    BinanceAPIError       — API-level error
    BinanceNetworkError   — network-level error
    ValidationError       — input validation error
"""

from .client import BinanceFuturesClient, BinanceAPIError, BinanceNetworkError
from .orders import OrderManager, OrderResult
from .validators import validate_all, ValidationError
from .logging_config import setup_logging, get_logger

__all__ = [
    "BinanceFuturesClient",
    "BinanceAPIError",
    "BinanceNetworkError",
    "OrderManager",
    "OrderResult",
    "validate_all",
    "ValidationError",
    "setup_logging",
    "get_logger",
]
