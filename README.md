# Trading_Bot
A Python CLI trading bot for Binance USDT-M Futures Testnet. Places MARKET, LIMIT, and STOP_MARKET orders (BUY/SELL) via a clean 3-layer architecture: REST client → order logic → CLI. Features HMAC-signed requests, input validation, rotating file logging, and typed error handling. Built with click requests and python-dotenv No hardcoded credentials
