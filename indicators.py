import numpy as np
import pandas as pd

def add_indicators(df: pd.DataFrame, ema_fast: int = 9, ema_slow: int = 21, rsi_period: int = 14, st_period: int = 10, st_multiplier: float = 3.0) -> pd.DataFrame:
    df = df.copy()
    df["ema_fast"] = df["close"].ewm(span=ema_fast, adjust=False).mean()
    df["ema_slow"] = df["close"].ewm(span=ema_slow, adjust=False).mean()

    delta = df["close"].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / rsi_period, min_periods=rsi_period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / rsi_period, min_periods=rsi_period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    df["rsi"] = 100 - (100 / (1 + rs))

    high_low = df["high"] - df["low"]
    high_close = (df["high"] - df["close"].shift(1)).abs()
    low_close = (df["low"] - df["close"].shift(1)).abs()
    tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1 / st_period, min_periods=st_period, adjust=False).mean()

    hl2 = (df["high"] + df["low"]) / 2
    upperband = hl2 + (st_multiplier * atr)
    lowerband = hl2 - (st_multiplier * atr)

    supertrend = [True] * len(df)
    final_upper = upperband.copy()
    final_lower = lowerband.copy()

    for i in range(1, len(df)):
        if df["close"].iloc[i] > final_upper.iloc[i - 1]:
            supertrend[i] = True
        elif df["close"].iloc[i] < final_lower.iloc[i - 1]:
            supertrend[i] = False
        else:
            supertrend[i] = supertrend[i - 1]
            if supertrend[i] and final_lower.iloc[i] < final_lower.iloc[i - 1]:
                final_lower.iloc[i] = final_lower.iloc[i - 1]
            if not supertrend[i] and final_upper.iloc[i] > final_upper.iloc[i - 1]:
                final_upper.iloc[i] = final_upper.iloc[i - 1]

    df["supertrend_up"] = supertrend
    df["supertrend_line"] = np.where(df["supertrend_up"], final_lower, final_upper)
    return df
