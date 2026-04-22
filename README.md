# Binance Futures Testnet Trading Bot

A lightweight, production-structured Python CLI application for placing orders on the
[Binance USDT-M Futures Testnet](https://testnet.binancefuture.com).

---

## Features

| Capability | Details |
|---|---|
| Order types | MARKET, LIMIT, **STOP_MARKET** (bonus) |
| Sides | BUY / SELL |
| CLI | `click`-powered with colour output, env-var support |
| Validation | Centralised `validators.py` — catches bad input before the API call |
| Logging | Rotating file handler (`logs/trading_bot.log`) + console, structured format |
| Error handling | Distinguishes API errors, network errors, and validation errors |
| Structure | Layered: `client.py` → `orders.py` → `cli.py` |

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py          # Public package surface
│   ├── client.py            # Low-level REST client (HMAC signing, retries)
│   ├── orders.py            # Typed order helpers + OrderResult dataclass
│   ├── validators.py        # Input validation (all order types)
│   └── logging_config.py   # Rotating file + console logging setup
├── cli.py                   # CLI entry point (click)
├── logs/
│   └── trading_bot.log      # Auto-created on first run
├── .env.example             # Template for credentials
├── requirements.txt
└── README.md
```

---

## Setup

### 1 — Register on Binance Futures Testnet

1. Visit <https://testnet.binancefuture.com> and create an account.
2. Go to **API Management** → generate a new key pair.
3. Copy your **API Key** and **Secret Key**.

### 2 — Clone / download this project

```bash
git clone <repo-url>
cd trading_bot
```

### 3 — Create a virtual environment (recommended)

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
```

### 4 — Install dependencies

```bash
pip install -r requirements.txt
```

### 5 — Configure credentials

Copy `.env.example` to `.env` and fill in your keys:

```bash
cp .env.example .env
```

```dotenv
BINANCE_API_KEY=your_testnet_api_key_here
BINANCE_API_SECRET=your_testnet_api_secret_here
```

> **Security note:** `.env` is git-ignored by default. Never commit real credentials.

---

## How to Run

All commands accept `--api-key` / `--api-secret` flags **or** read
`BINANCE_API_KEY` / `BINANCE_API_SECRET` from the environment / `.env` file.

### General syntax

```bash
python cli.py [GLOBAL OPTIONS] COMMAND [COMMAND OPTIONS]
```

Global options (all optional when using `.env`):

| Option | Default | Description |
|--------|---------|-------------|
| `--api-key` | env var | Testnet API key |
| `--api-secret` | env var | Testnet API secret |
| `--base-url` | `https://testnet.binancefuture.com` | Override API base URL |
| `--log-level` | `INFO` | Console verbosity: DEBUG / INFO / WARNING / ERROR |

---

### Place a MARKET order

```bash
# BUY 0.01 BTC at market price
python cli.py place \
  --symbol BTCUSDT \
  --side   BUY \
  --type   MARKET \
  --quantity 0.01
```

Expected output:

```
────────────────────────────────────────────────────────────
  ORDER REQUEST
────────────────────────────────────────────────────────────
  Symbol              BTCUSDT
  Side                BUY
  Order Type          MARKET
  Quantity            0.01

────────────────────────────────────────────────────────────
  ORDER RESPONSE
────────────────────────────────────────────────────────────
  Order ID            3492817364
  Client OID          web_xxx
  Status              FILLED
  Executed Qty        0.010
  Avg Price           67423.50000
  ...

✔  Order placed successfully!
```

---

### Place a LIMIT order

```bash
# SELL 0.1 ETH at 3250 USDT, Good-Till-Cancelled
python cli.py place \
  --symbol   ETHUSDT \
  --side     SELL \
  --type     LIMIT \
  --quantity 0.1 \
  --price    3250 \
  --tif      GTC
```

---

### Place a STOP_MARKET order (bonus)

```bash
# Trigger a market SELL of 0.01 BTC if price drops to 60000
python cli.py place \
  --symbol     BTCUSDT \
  --side       SELL \
  --type       STOP_MARKET \
  --quantity   0.01 \
  --stop-price 60000
```

---

### View account information

```bash
python cli.py account
```

---

### View open orders

```bash
# All symbols
python cli.py open-orders

# Filtered by symbol
python cli.py open-orders --symbol BTCUSDT
```

---

### Help

```bash
python cli.py --help
python cli.py place --help
```

---

## Log Files

Logs are written to `logs/trading_bot.log` automatically.
The file rotates at 5 MB, keeping the last 5 backups.

Log format:

```
2026-04-22 03:20:43 | INFO     | trading_bot.orders   | MARKET order → symbol=BTCUSDT side=BUY qty=0.01
2026-04-22 03:20:43 | INFO     | trading_bot.client   | Order placed — orderId=3492817364 status=FILLED
```

To get verbose DEBUG logs (includes full request parameters):

```bash
python cli.py --log-level DEBUG place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01
```

---

## Validation

The bot validates all input **before** hitting the API:

| Check | Rule |
|---|---|
| Symbol | Non-empty, alphanumeric |
| Side | Must be `BUY` or `SELL` |
| Order type | Must be `MARKET`, `LIMIT`, or `STOP_MARKET` |
| Quantity | Positive Decimal, ≥ 0.001 |
| Price | Required for `LIMIT`; must be > 0 and < 10,000,000 |
| Stop price | Required for `STOP_MARKET`; must be > 0 |

Invalid input exits immediately with a clear error message and is never sent to Binance.

---

## Error Handling

| Error class | Triggered when |
|---|---|
| `ValidationError` | User supplies invalid CLI input |
| `BinanceAPIError` | Binance returns a negative `code` (e.g. `-1121` invalid symbol) |
| `BinanceNetworkError` | Connection failure, timeout, or HTTP adapter error |

All errors are logged to the log file and printed to stderr with a descriptive message.
The process exits with code `1` on any failure.

---

## Assumptions

* The testnet mirrors mainnet API endpoints; only the base URL differs.
* Quantity / price precision requirements vary by symbol — if Binance rejects an order
  due to filter violations (e.g. `LOT_SIZE`, `PRICE_FILTER`), the error code and message
  are surfaced clearly so the user can adjust.
* `STOP_MARKET` orders use the default `workingType` (`CONTRACT_PRICE`) unless overridden
  directly in `client.py`.
* Credentials are loaded from the `.env` file or environment variables; they are never
  hard-coded.

---

## Running Tests

```bash
python -m pytest tests/ -v          # if a tests/ directory is added
```

The validators can be exercised directly:

```bash
python -c "
from bot.validators import validate_all
print(validate_all(symbol='BTCUSDT', side='BUY', order_type='MARKET', quantity='0.01'))
"
```
