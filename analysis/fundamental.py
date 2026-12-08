"""
Fundamental analysis module.
Computes valuation scores based on financial ratios and company metrics.
"""

from core.market_data import get_stock_info


def analyze(symbol: str) -> dict:
    """
    Perform fundamental analysis on a stock.
    Returns metrics, scores, and an overall fundamental rating.
    """
    info = get_stock_info(symbol)
    if "error" in info:
        return {"symbol": symbol, "error": info["error"], "rating": "UNKNOWN", "score": 0}

    scores = {}
    details = {}

    # ─── Valuation Scores ───────────────────────────────────────────────
    pe = info.get("pe_ratio")
    if pe and pe > 0:
        if pe < 15:
            scores["pe"] = 2
            details["pe"] = f"PE {pe:.1f} - Attractively valued"
        elif pe < 25:
            scores["pe"] = 1
            details["pe"] = f"PE {pe:.1f} - Fairly valued"
        elif pe < 40:
            scores["pe"] = 0
            details["pe"] = f"PE {pe:.1f} - Expensive"
        else:
            scores["pe"] = -1
            details["pe"] = f"PE {pe:.1f} - Very expensive"

    pb = info.get("pb_ratio")
    if pb and pb > 0:
        if pb < 1.5:
            scores["pb"] = 2
            details["pb"] = f"P/B {pb:.2f} - Below book value territory"
        elif pb < 3:
            scores["pb"] = 1
            details["pb"] = f"P/B {pb:.2f} - Reasonable"
        else:
            scores["pb"] = -1
            details["pb"] = f"P/B {pb:.2f} - Expensive relative to book"

    # ─── Growth Scores ──────────────────────────────────────────────────
    rev_growth = info.get("revenue_growth")
    if rev_growth is not None:
        if rev_growth > 0.20:
            scores["revenue_growth"] = 2
            details["revenue_growth"] = f"Revenue growth {rev_growth*100:.1f}% - Strong"
        elif rev_growth > 0.05:
            scores["revenue_growth"] = 1
            details["revenue_growth"] = f"Revenue growth {rev_growth*100:.1f}% - Moderate"
        elif rev_growth > 0:
            scores["revenue_growth"] = 0
            details["revenue_growth"] = f"Revenue growth {rev_growth*100:.1f}% - Slow"
        else:
            scores["revenue_growth"] = -1
            details["revenue_growth"] = f"Revenue growth {rev_growth*100:.1f}% - Declining"

    earn_growth = info.get("earnings_growth")
    if earn_growth is not None:
        if earn_growth > 0.20:
            scores["earnings_growth"] = 2
            details["earnings_growth"] = f"Earnings growth {earn_growth*100:.1f}% - Strong"
        elif earn_growth > 0:
            scores["earnings_growth"] = 1
            details["earnings_growth"] = f"Earnings growth {earn_growth*100:.1f}% - Positive"
        else:
            scores["earnings_growth"] = -1
            details["earnings_growth"] = f"Earnings growth {earn_growth*100:.1f}% - Declining"

    # ─── Profitability Scores ───────────────────────────────────────────
    margin = info.get("profit_margin")
    if margin is not None:
        if margin > 0.20:
            scores["profit_margin"] = 2
            details["profit_margin"] = f"Profit margin {margin*100:.1f}% - Excellent"
        elif margin > 0.10:
            scores["profit_margin"] = 1
            details["profit_margin"] = f"Profit margin {margin*100:.1f}% - Good"
        elif margin > 0:
            scores["profit_margin"] = 0
            details["profit_margin"] = f"Profit margin {margin*100:.1f}% - Thin"
        else:
            scores["profit_margin"] = -1
            details["profit_margin"] = f"Profit margin {margin*100:.1f}% - Unprofitable"

    roe = info.get("roe")
    if roe is not None:
        if roe > 0.20:
            scores["roe"] = 2
            details["roe"] = f"ROE {roe*100:.1f}% - Excellent capital efficiency"
        elif roe > 0.10:
            scores["roe"] = 1
            details["roe"] = f"ROE {roe*100:.1f}% - Good"
        else:
            scores["roe"] = 0
            details["roe"] = f"ROE {roe*100:.1f}% - Below average"

    # ─── Financial Health ───────────────────────────────────────────────
    de = info.get("debt_to_equity")
    if de is not None:
        if de < 50:
            scores["debt"] = 2
            details["debt"] = f"D/E {de:.0f}% - Low debt"
        elif de < 100:
            scores["debt"] = 1
            details["debt"] = f"D/E {de:.0f}% - Moderate debt"
        elif de < 200:
            scores["debt"] = 0
            details["debt"] = f"D/E {de:.0f}% - High debt"
        else:
            scores["debt"] = -1
            details["debt"] = f"D/E {de:.0f}% - Very high debt"

    cr = info.get("current_ratio")
    if cr is not None:
        if cr > 2:
            scores["liquidity"] = 2
            details["liquidity"] = f"Current ratio {cr:.2f} - Strong liquidity"
        elif cr > 1:
            scores["liquidity"] = 1
            details["liquidity"] = f"Current ratio {cr:.2f} - Adequate"
        else:
            scores["liquidity"] = -1
            details["liquidity"] = f"Current ratio {cr:.2f} - Liquidity concern"

    # ─── Price vs Moving Averages ───────────────────────────────────────
    avg_50 = info.get("50d_avg")
    avg_200 = info.get("200d_avg")

    if avg_50 and avg_200:
        if avg_50 > avg_200:
            scores["ma_trend"] = 1
            details["ma_trend"] = "50-day MA above 200-day MA - Bullish trend"
        else:
            scores["ma_trend"] = -1
            details["ma_trend"] = "50-day MA below 200-day MA - Bearish trend"

    # ─── Analyst Consensus ──────────────────────────────────────────────
    rec = info.get("recommendation")
    if rec:
        rec_map = {"strongBuy": 2, "buy": 1, "hold": 0, "sell": -1, "strongSell": -2}
        scores["analyst"] = rec_map.get(rec, 0)
        details["analyst"] = f"Analyst consensus: {rec} ({info.get('num_analysts', '?')} analysts)"

    # ─── Aggregate Score ────────────────────────────────────────────────
    if scores:
        total_score = sum(scores.values())
        max_possible = len(scores) * 2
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
        "name": info.get("name", symbol),
        "sector": info.get("sector", "Unknown"),
        "rating": rating,
        "score": total_score,
        "normalized_score": round(normalized, 3),
        "metrics": {
            "pe_ratio": info.get("pe_ratio"),
            "pb_ratio": info.get("pb_ratio"),
            "revenue_growth": info.get("revenue_growth"),
            "earnings_growth": info.get("earnings_growth"),
            "profit_margin": info.get("profit_margin"),
            "roe": info.get("roe"),
            "debt_to_equity": info.get("debt_to_equity"),
            "current_ratio": info.get("current_ratio"),
            "market_cap": info.get("market_cap"),
            "dividend_yield": info.get("dividend_yield"),
            "beta": info.get("beta"),
            "target_price": info.get("target_price"),
        },
        "component_scores": scores,
        "details": details,
    }
