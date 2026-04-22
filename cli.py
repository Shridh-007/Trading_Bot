#!/usr/bin/env python3
"""
cli.py — Command-line interface for the Binance Futures Trading Bot.

Usage examples:
    python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01
    python cli.py place --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.1 --price 3500
    python cli.py place --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.01 --stop-price 60000
    python cli.py account
    python cli.py open-orders --symbol BTCUSDT
"""

from __future__ import annotations

import json
import os
import sys
import textwrap
from decimal import Decimal
from typing import Optional

import click
from dotenv import load_dotenv

# ── Bootstrap ─────────────────────────────────────────────────────────────────
load_dotenv()   # loads .env if present

from bot import (
    BinanceFuturesClient,
    BinanceAPIError,
    BinanceNetworkError,
    OrderManager,
    ValidationError,
    setup_logging,
    validate_all,
)

# ── ANSI colour helpers ───────────────────────────────────────────────────────

GREEN  = "\033[92m"
RED    = "\033[91m"
YELLOW = "\033[93m"
CYAN   = "\033[96m"
BOLD   = "\033[1m"
RESET  = "\033[0m"

def _ok(msg: str) -> str:   return f"{GREEN}{BOLD}✔  {msg}{RESET}"
def _err(msg: str) -> str:  return f"{RED}{BOLD}✘  {msg}{RESET}"
def _info(msg: str) -> str: return f"{CYAN}{msg}{RESET}"
def _warn(msg: str) -> str: return f"{YELLOW}⚠  {msg}{RESET}"

def _header(title: str) -> None:
    width = 60
    click.echo(f"\n{BOLD}{CYAN}{'─' * width}{RESET}")
    click.echo(f"{BOLD}{CYAN}  {title}{RESET}")
    click.echo(f"{BOLD}{CYAN}{'─' * width}{RESET}")

def _kv(key: str, value, indent: int = 2) -> None:
    pad = " " * indent
    click.echo(f"{pad}{BOLD}{key:<20}{RESET}{value}")


# ── CLI group ─────────────────────────────────────────────────────────────────

@click.group()
@click.option(
    "--api-key",
    envvar="BINANCE_API_KEY",
    required=True,
    help="Binance Testnet API key (or set BINANCE_API_KEY env var).",
)
@click.option(
    "--api-secret",
    envvar="BINANCE_API_SECRET",
    required=True,
    help="Binance Testnet API secret (or set BINANCE_API_SECRET env var).",
)
@click.option(
    "--base-url",
    default="https://testnet.binancefuture.com",
    show_default=True,
    help="Testnet base URL.",
)
@click.option(
    "--log-level",
    default="INFO",
    type=click.Choice(["DEBUG", "INFO", "WARNING", "ERROR"], case_sensitive=False),
    show_default=True,
    help="Console log verbosity.",
)
@click.pass_context
def cli(ctx, api_key, api_secret, base_url, log_level):
    """
    \b
    ╔══════════════════════════════════════════════╗
    ║   Binance Futures Testnet Trading Bot CLI    ║
    ╚══════════════════════════════════════════════╝

    All commands require a valid API key/secret pair.
    Credentials can be supplied via --api-key / --api-secret flags
    or via BINANCE_API_KEY / BINANCE_API_SECRET environment variables.
    """
    setup_logging(log_level)
    ctx.ensure_object(dict)
    ctx.obj["client"] = BinanceFuturesClient(
        api_key=api_key,
        api_secret=api_secret,
        base_url=base_url,
    )
    ctx.obj["order_manager"] = OrderManager(ctx.obj["client"])


# ── place command ─────────────────────────────────────────────────────────────

@cli.command("place")
@click.option("--symbol",     required=True,  help="Trading pair, e.g. BTCUSDT.")
@click.option("--side",       required=True,  type=click.Choice(["BUY", "SELL"], case_sensitive=False))
@click.option("--type",  "order_type", required=True,
              type=click.Choice(["MARKET", "LIMIT", "STOP_MARKET"], case_sensitive=False))
@click.option("--quantity",   required=True,  help="Order quantity.")
@click.option("--price",      default=None,   help="Limit price (required for LIMIT orders).")
@click.option("--stop-price", default=None,   help="Stop trigger price (required for STOP_MARKET).")
@click.option("--tif",        default="GTC",
              type=click.Choice(["GTC", "IOC", "FOK"], case_sensitive=False),
              show_default=True,
              help="Time-in-force for LIMIT orders.")
@click.pass_context
def place_order(ctx, symbol, side, order_type, quantity, price, stop_price, tif):
    """Place a futures order on the testnet."""

    om: OrderManager = ctx.obj["order_manager"]

    # ── Print request summary ──────────────────────────────────────────────
    _header("ORDER REQUEST")
    _kv("Symbol",      symbol.upper())
    _kv("Side",        side.upper())
    _kv("Order Type",  order_type.upper())
    _kv("Quantity",    quantity)
    if price:
        _kv("Price",   price)
    if stop_price:
        _kv("Stop Price", stop_price)
    if order_type.upper() == "LIMIT":
        _kv("Time-in-Force", tif.upper())

    # ── Validate input ─────────────────────────────────────────────────────
    try:
        clean = validate_all(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            stop_price=stop_price,
        )
    except ValidationError as exc:
        click.echo("\n" + _err(f"Validation failed: {exc}"))
        sys.exit(1)

    # ── Place order ────────────────────────────────────────────────────────
    try:
        result = om.place_order(
            symbol=clean["symbol"],
            side=clean["side"],
            order_type=clean["order_type"],
            quantity=clean["quantity"],
            price=clean["price"],
            stop_price=clean["stop_price"],
            time_in_force=tif.upper(),
        )
    except ValidationError as exc:
        click.echo("\n" + _err(f"Validation error: {exc}"))
        sys.exit(1)
    except BinanceAPIError as exc:
        click.echo("\n" + _err(f"Binance API error [{exc.code}]: {exc.message}"))
        sys.exit(1)
    except BinanceNetworkError as exc:
        click.echo("\n" + _err(f"Network error: {exc}"))
        sys.exit(1)
    except Exception as exc:
        click.echo("\n" + _err(f"Unexpected error: {exc}"))
        sys.exit(1)

    # ── Print result ───────────────────────────────────────────────────────
    _header("ORDER RESPONSE")
    _kv("Order ID",       result.order_id)
    _kv("Client OID",     result.client_order_id)
    _kv("Status",         result.status)
    _kv("Executed Qty",   result.executed_qty)
    _kv("Avg Price",      result.avg_price   or "N/A")
    _kv("Limit Price",    result.price       or "N/A")
    _kv("Stop Price",     result.stop_price  or "N/A")
    _kv("Time-in-Force",  result.time_in_force or "N/A")

    click.echo()
    click.echo(_ok("Order placed successfully!"))
    click.echo()


# ── account command ───────────────────────────────────────────────────────────

@cli.command("account")
@click.pass_context
def account_info(ctx):
    """Display account balances and positions."""
    client: BinanceFuturesClient = ctx.obj["client"]

    _header("ACCOUNT INFORMATION")
    try:
        data = client.get_account()
    except (BinanceAPIError, BinanceNetworkError) as exc:
        click.echo(_err(str(exc)))
        sys.exit(1)

    # USDT balance
    for asset in data.get("assets", []):
        if asset.get("asset") == "USDT":
            _kv("Wallet Balance",     asset.get("walletBalance"))
            _kv("Unrealised PnL",     asset.get("unrealizedProfit"))
            _kv("Available Balance",  asset.get("availableBalance"))
            break

    # Open positions
    positions = [p for p in data.get("positions", []) if float(p.get("positionAmt", 0)) != 0]
    if positions:
        click.echo(f"\n  {BOLD}Open Positions:{RESET}")
        for pos in positions:
            click.echo(
                f"    {pos['symbol']:12s}  amt={pos['positionAmt']:>14}  "
                f"entry={pos['entryPrice']:>12}  pnl={pos['unrealizedProfit']}"
            )
    else:
        click.echo(f"\n  {_info('No open positions.')}")
    click.echo()


# ── open-orders command ───────────────────────────────────────────────────────

@cli.command("open-orders")
@click.option("--symbol", default=None, help="Filter by symbol (optional).")
@click.pass_context
def open_orders(ctx, symbol):
    """List open orders."""
    client: BinanceFuturesClient = ctx.obj["client"]

    _header("OPEN ORDERS" + (f" — {symbol.upper()}" if symbol else ""))
    try:
        orders = client.get_open_orders(symbol)
    except (BinanceAPIError, BinanceNetworkError) as exc:
        click.echo(_err(str(exc)))
        sys.exit(1)

    if not orders:
        click.echo(f"  {_info('No open orders.')}")
    else:
        for o in orders:
            click.echo(
                f"  {o['orderId']}  {o['symbol']:12s}  {o['side']:4s}  {o['type']:12s}  "
                f"qty={o['origQty']:>10}  price={o['price']:>12}  status={o['status']}"
            )
    click.echo()


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    cli()
