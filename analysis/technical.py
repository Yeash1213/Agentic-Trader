"""
Technical analysis module.
Computes technical indicators from historical price data and produces signals.
"""

import numpy as np
import pandas as pd
from core.market_data import get_historical_prices


def _sma(series: pd.Series, window: int) -> pd.Series:
    return series.rolling(window=window).mean()


def _ema(series: pd.Series, span: int) -> pd.Series:
    return series.ewm(span=span, adjust=False).mean()


def _rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.where(delta > 0, 0.0)
    loss = -delta.where(delta < 0, 0.0)
    avg_gain = gain.rolling(window=period).mean()
    avg_loss = loss.rolling(window=period).mean()
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))


def _macd(series: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> dict:
    ema_fast = _ema(series, fast)
    ema_slow = _ema(series, slow)
    macd_line = ema_fast - ema_slow
    signal_line = _ema(macd_line, signal)
    histogram = macd_line - signal_line
    return {"macd": macd_line, "signal": signal_line, "histogram": histogram}


def _bollinger_bands(series: pd.Series, window: int = 20, num_std: float = 2.0) -> dict:
    middle = _sma(series, window)
    std = series.rolling(window=window).std()
    upper = middle + (std * num_std)
    lower = middle - (std * num_std)
    return {"upper": upper, "middle": middle, "lower": lower}


def _atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
    tr1 = high - low
    tr2 = abs(high - close.shift(1))
    tr3 = abs(low - close.shift(1))
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    return tr.rolling(window=period).mean()


def analyze(symbol: str) -> dict:
    """
    Perform technical analysis on a stock.
    Returns indicators, signals, and an overall technical rating.
    """
    hist = get_historical_prices(symbol, period="6mo")

    if hist.empty or len(hist) < 30:
        return {"symbol": symbol, "error": "Insufficient historical data", "rating": "UNKNOWN", "score": 0}

    close = hist["Close"]
    high = hist["High"]
    low = hist["Low"]
    volume = hist["Volume"]
    current_price = float(close.iloc[-1])

    signals = {}
    details = {}
    indicators = {}

    # ─── Moving Averages ────────────────────────────────────────────────
    sma_20 = float(_sma(close, 20).iloc[-1])
    sma_50 = float(_sma(close, 50).iloc[-1])
    ema_12 = float(_ema(close, 12).iloc[-1])
    ema_26 = float(_ema(close, 26).iloc[-1])

    indicators["sma_20"] = round(sma_20, 2)
    indicators["sma_50"] = round(sma_50, 2)
    indicators["ema_12"] = round(ema_12, 2)
    indicators["ema_26"] = round(ema_26, 2)

    if current_price > sma_20:
        signals["sma_20"] = 1
        details["sma_20"] = f"Price ${current_price:.2f} above SMA20 ${sma_20:.2f} - Bullish"
    else:
        signals["sma_20"] = -1
        details["sma_20"] = f"Price ${current_price:.2f} below SMA20 ${sma_20:.2f} - Bearish"

    if current_price > sma_50:
        signals["sma_50"] = 1
        details["sma_50"] = f"Price above SMA50 ${sma_50:.2f} - Medium-term bullish"
    else:
        signals["sma_50"] = -1
        details["sma_50"] = f"Price below SMA50 ${sma_50:.2f} - Medium-term bearish"

    if sma_20 > sma_50:
        signals["ma_cross"] = 1
        details["ma_cross"] = "SMA20 above SMA50 - Golden cross territory"
    else:
        signals["ma_cross"] = -1
        details["ma_cross"] = "SMA20 below SMA50 - Death cross territory"

    # ─── RSI ────────────────────────────────────────────────────────────
    rsi_series = _rsi(close)
    rsi_value = float(rsi_series.iloc[-1])
    indicators["rsi"] = round(rsi_value, 2)

    if rsi_value > 70:
        signals["rsi"] = -2
        details["rsi"] = f"RSI {rsi_value:.1f} - Overbought (bearish signal)"
    elif rsi_value > 60:
        signals["rsi"] = -1
        details["rsi"] = f"RSI {rsi_value:.1f} - Approaching overbought"
    elif rsi_value < 30:
        signals["rsi"] = 2
        details["rsi"] = f"RSI {rsi_value:.1f} - Oversold (bullish signal)"
    elif rsi_value < 40:
        signals["rsi"] = 1
        details["rsi"] = f"RSI {rsi_value:.1f} - Approaching oversold"
    else:
        signals["rsi"] = 0
        details["rsi"] = f"RSI {rsi_value:.1f} - Neutral"

    # ─── MACD ───────────────────────────────────────────────────────────
    macd_data = _macd(close)
    macd_val = float(macd_data["macd"].iloc[-1])
    macd_signal = float(macd_data["signal"].iloc[-1])
    macd_hist = float(macd_data["histogram"].iloc[-1])

    indicators["macd"] = round(macd_val, 4)
    indicators["macd_signal"] = round(macd_signal, 4)
    indicators["macd_histogram"] = round(macd_hist, 4)

    if macd_val > macd_signal:
        signals["macd"] = 1
        details["macd"] = f"MACD ({macd_val:.4f}) above signal ({macd_signal:.4f}) - Bullish"
    else:
        signals["macd"] = -1
        details["macd"] = f"MACD ({macd_val:.4f}) below signal ({macd_signal:.4f}) - Bearish"

    if len(macd_data["histogram"]) >= 3:
        hist_prev = float(macd_data["histogram"].iloc[-3])
        if macd_hist > hist_prev:
            signals["macd_momentum"] = 1
            details["macd_momentum"] = "MACD histogram expanding - Increasing momentum"
        else:
            signals["macd_momentum"] = -1
            details["macd_momentum"] = "MACD histogram contracting - Decreasing momentum"

    # ─── Bollinger Bands ────────────────────────────────────────────────
    bb = _bollinger_bands(close)
    bb_upper = float(bb["upper"].iloc[-1])
    bb_lower = float(bb["lower"].iloc[-1])
    bb_middle = float(bb["middle"].iloc[-1])
    bb_width = (bb_upper - bb_lower) / bb_middle

    indicators["bb_upper"] = round(bb_upper, 2)
    indicators["bb_lower"] = round(bb_lower, 2)
    indicators["bb_width"] = round(bb_width, 4)

    if current_price > bb_upper:
        signals["bollinger"] = -1
        details["bollinger"] = f"Price above upper Bollinger Band (${bb_upper:.2f}) - Potentially overbought"
    elif current_price < bb_lower:
        signals["bollinger"] = 1
        details["bollinger"] = f"Price below lower Bollinger Band (${bb_lower:.2f}) - Potentially oversold"
    else:
        pct_b = (current_price - bb_lower) / (bb_upper - bb_lower)
        signals["bollinger"] = 0
        details["bollinger"] = f"Price within Bollinger Bands (%B: {pct_b:.2f})"
        indicators["bb_pct_b"] = round(pct_b, 4)

    # ─── Volume Analysis ────────────────────────────────────────────────
    avg_volume = float(volume.rolling(20).mean().iloc[-1])
    current_volume = float(volume.iloc[-1])
    vol_ratio = current_volume / avg_volume if avg_volume > 0 else 1

    indicators["current_volume"] = int(current_volume)
    indicators["avg_volume_20d"] = int(avg_volume)
    indicators["volume_ratio"] = round(vol_ratio, 2)

    if vol_ratio > 1.5:
        details["volume"] = f"Volume {vol_ratio:.1f}x average - High activity"
    elif vol_ratio < 0.5:
        details["volume"] = f"Volume {vol_ratio:.1f}x average - Low activity"
    else:
        details["volume"] = f"Volume {vol_ratio:.1f}x average - Normal"

    # ─── ATR (Volatility) ──────────────────────────────────────────────
    atr_value = float(_atr(high, low, close).iloc[-1])
    atr_pct = atr_value / current_price * 100
    indicators["atr"] = round(atr_value, 2)
    indicators["atr_pct"] = round(atr_pct, 2)
    details["volatility"] = f"ATR ${atr_value:.2f} ({atr_pct:.1f}% of price)"

    # ─── Price Momentum ─────────────────────────────────────────────────
    if len(close) >= 5:
        change_5d = (current_price / float(close.iloc[-5]) - 1) * 100
        indicators["change_5d"] = round(change_5d, 2)
    if len(close) >= 20:
        change_20d = (current_price / float(close.iloc[-20]) - 1) * 100
        indicators["change_20d"] = round(change_20d, 2)

    # ─── Support & Resistance ───────────────────────────────────────────
    recent_high = float(high.tail(20).max())
    recent_low = float(low.tail(20).min())
    indicators["support_20d"] = round(recent_low, 2)
    indicators["resistance_20d"] = round(recent_high, 2)
    details["support_resistance"] = f"20-day support: ${recent_low:.2f}, resistance: ${recent_high:.2f}"

    # ─── Aggregate Score ────────────────────────────────────────────────
    if signals:
        total_score = sum(signals.values())
        max_possible = len(signals) * 2
        normalized = total_score / max_possible if max_possible > 0 else 0

        if normalized > 0.4:
            rating = "STRONG_BUY"
        elif normalized > 0.15:
            rating = "BUY"
        elif normalized > -0.15:
            rating = "HOLD"
        elif normalized > -0.4:
            rating = "SELL"
        else:
            rating = "STRONG_SELL"
    else:
        total_score = 0
        normalized = 0
        rating = "UNKNOWN"

    return {
        "symbol": symbol,
        "current_price": current_price,
        "rating": rating,
        "score": total_score,
        "normalized_score": round(normalized, 3),
        "indicators": indicators,
        "signals": signals,
        "details": details,
    }
