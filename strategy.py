import pandas as pd

def generate_signal(df: pd.DataFrame, rsi_buy_max: float = 65.0, rsi_sell_min: float = 35.0) -> dict:
    if len(df) < 25:
        return {"signal": "HOLD", "reason": "بيانات غير كافية", "entry": None, "stop_loss": None}

    closed = df.iloc[-2]
    ema_bull = closed["ema_fast"] > closed["ema_slow"]
    ema_bear = closed["ema_fast"] < closed["ema_slow"]
    st_bull = bool(closed["supertrend_up"])
    rsi_val = float(closed["rsi"])
    price = float(closed["close"])
    st_line = float(closed["supertrend_line"])

    if st_bull and ema_bull and rsi_val <= rsi_buy_max:
        stop_loss = st_line if st_line < price else price * 0.985
        return {
            "signal": "BUY",
            "reason": f"Supertrend صاعد + EMA صاعد + RSI={rsi_val:.1f}",
            "entry": price,
            "stop_loss": round(stop_loss, 2),
        }

    if (not st_bull) and ema_bear and rsi_val >= rsi_sell_min:
        stop_loss = st_line if st_line > price else price * 1.015
        return {
            "signal": "SELL",
            "reason": f"Supertrend هابط + EMA هابط + RSI={rsi_val:.1f}",
            "entry": price,
            "stop_loss": round(stop_loss, 2),
        }

    return {
        "signal": "HOLD",
        "reason": f"لا توجد إشارة مكتملة (ST={st_bull}, RSI={rsi_val:.1f})",
        "entry": price,
        "stop_loss": None,
    }


def calculate_position_size(balance_usdt: float, risk_per_trade: float, entry_price: float, stop_loss_price: float) -> float:
    risk_amount = balance_usdt * risk_per_trade
    price_diff = abs(entry_price - stop_loss_price)
    if risk_amount <= 0 or price_diff <= 0 or entry_price <= 0:
        return 0.0
    qty = risk_amount / price_diff
    return max(round(qty, 6), 0.0)
