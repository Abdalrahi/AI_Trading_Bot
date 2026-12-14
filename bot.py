import csv
import time
import logging
import os
from datetime import datetime, timezone
import ccxt
import pandas as pd
import config
from indicators import add_indicators
from strategy import generate_signal, calculate_position_size

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("AI_Trading_Bot")

DRY_RUN = os.getenv("DRY_RUN", "true").lower() == "true"
LOOP_SECONDS = int(os.getenv("LOOP_SECONDS", "60"))
LOG_CSV = "trades_log.csv"
LAST_PROCESSED_CANDLE = None


def log_to_csv(row: dict) -> None:
    file_exists = os.path.isfile(LOG_CSV)
    fieldnames = [
        "logged_at_utc",
        "market",
        "symbol",
        "timeframe",
        "candle_ts",
        "signal",
        "entry",
        "stop_loss",
        "balance_usdt",
        "qty",
        "mode",
        "status",
        "reason",
    ]
    with open(LOG_CSV, mode="a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if not file_exists:
            writer.writeheader()
        writer.writerow(row)


def create_exchange() -> ccxt.binance:
    params = {
        "apiKey": config.API_KEY or None,
        "secret": config.API_SECRET or None,
        "enableRateLimit": True,
        "options": {
            "defaultType": config.MARKET_TYPE,
        },
    }
    exchange = ccxt.binance(params)
    if config.USE_TESTNET:
        exchange.set_sandbox_mode(True)
    return exchange


def fetch_market_df(exchange: ccxt.binance, symbol: str, timeframe: str, limit: int = 120) -> pd.DataFrame:
    ohlcv = exchange.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit)
    df = pd.DataFrame(ohlcv, columns=["timestamp", "open", "high", "low", "close", "volume"])
    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms")
    return df


def get_usdt_balance(exchange: ccxt.binance) -> float:
    if not config.API_KEY or not config.API_SECRET:
        return 1000.0
    balance = exchange.fetch_balance()
    usdt_info = balance.get("USDT", {})
    free_bal = usdt_info.get("free")
    if free_bal is None:
        free_bal = usdt_info.get("total", 1000.0)
    return float(free_bal or 1000.0)


def run_once(exchange: ccxt.binance) -> None:
    global LAST_PROCESSED_CANDLE

    df = fetch_market_df(exchange, config.SYMBOL, config.TIMEFRAME, limit=120)
    df = add_indicators(df)

    if len(df) < 25:
        logger.info("HOLD | Insufficient candle history")
        return

    closed_ts = str(df.iloc[-2]["timestamp"])
    if closed_ts == LAST_PROCESSED_CANDLE:
        logger.info("HOLD | Candle already processed (%s)", closed_ts)
        return

    sig = generate_signal(df)
    signal_type = sig["signal"]
    entry = sig["entry"]
    stop_loss = sig["stop_loss"]
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    if signal_type == "HOLD" or not entry or not stop_loss:
        LAST_PROCESSED_CANDLE = closed_ts
        logger.info("HOLD | %s | price=%s | candle=%s", sig["reason"], entry, closed_ts)
        return

    balance_usdt = get_usdt_balance(exchange)
    qty = calculate_position_size(balance_usdt, config.RISK_PER_TRADE, entry, stop_loss)

    logger.info(
        "SIGNAL=%s | candle=%s | entry=%.4f | sl=%.4f | balance=%.2f | qty=%.6f",
        signal_type,
        closed_ts,
        entry,
        stop_loss,
        balance_usdt,
        qty,
    )

    if qty <= 0:
        logger.warning("Calculated quantity is 0; order skipped.")
        LAST_PROCESSED_CANDLE = closed_ts
        log_to_csv({
            "logged_at_utc": now_utc,
            "market": config.MARKET_TYPE,
            "symbol": config.SYMBOL,
            "timeframe": config.TIMEFRAME,
            "candle_ts": closed_ts,
            "signal": signal_type,
            "entry": round(float(entry), 4),
            "stop_loss": round(float(stop_loss), 4),
            "balance_usdt": round(float(balance_usdt), 2),
            "qty": 0.0,
            "mode": "DRY_RUN" if DRY_RUN else "TESTNET_LIVE",
            "status": "SKIPPED_ZERO_QTY",
            "reason": sig["reason"],
        })
        return

    if DRY_RUN:
        logger.info("[DRY_RUN] Simulated %s order for %s qty=%.6f at ~%.4f", signal_type, config.SYMBOL, qty, entry)
        LAST_PROCESSED_CANDLE = closed_ts
        log_to_csv({
            "logged_at_utc": now_utc,
            "market": config.MARKET_TYPE,
            "symbol": config.SYMBOL,
            "timeframe": config.TIMEFRAME,
            "candle_ts": closed_ts,
            "signal": signal_type,
            "entry": round(float(entry), 4),
            "stop_loss": round(float(stop_loss), 4),
            "balance_usdt": round(float(balance_usdt), 2),
            "qty": qty,
            "mode": "DRY_RUN",
            "status": "SIMULATED",
            "reason": sig["reason"],
        })
        return

    side = "buy" if signal_type == "BUY" else "sell"
    order = exchange.create_market_order(config.SYMBOL, side, qty)
    LAST_PROCESSED_CANDLE = closed_ts
    order_status = order.get("status") or "SUBMITTED"
    logger.info("Order executed: id=%s status=%s", order.get("id"), order_status)
    log_to_csv({
        "logged_at_utc": now_utc,
        "market": config.MARKET_TYPE,
        "symbol": config.SYMBOL,
        "timeframe": config.TIMEFRAME,
        "candle_ts": closed_ts,
        "signal": signal_type,
        "entry": round(float(entry), 4),
        "stop_loss": round(float(stop_loss), 4),
        "balance_usdt": round(float(balance_usdt), 2),
        "qty": qty,
        "mode": "TESTNET_LIVE",
        "status": order_status,
        "reason": sig["reason"],
    })


def main() -> None:
    logger.info(
        "Starting bot | market=%s | symbol=%s | tf=%s | testnet=%s | dry_run=%s",
        config.MARKET_TYPE,
        config.SYMBOL,
        config.TIMEFRAME,
        config.USE_TESTNET,
        DRY_RUN,
    )
    exchange = create_exchange()

    while True:
        try:
            run_once(exchange)
        except ccxt.NetworkError as e:
            logger.warning("Network error: %s. Retrying next cycle...", e)
        except ccxt.ExchangeError as e:
            logger.error("Exchange error: %s. Retrying next cycle...", e)
        except Exception as e:
            logger.exception("Unexpected error: %s", e)

        time.sleep(LOOP_SECONDS)


if __name__ == "__main__":
    main()
