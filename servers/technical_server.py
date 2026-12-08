"""
MCP Server for technical analysis.
Exposes tools for analyzing stocks based on price action and technical indicators.
"""

import sys
import os

PROJECT_ROOT = os.path.dirname(os.path.dirname(__file__))
sys.path.insert(0, PROJECT_ROOT)

from mcp.server.fastmcp import FastMCP
from analysis.technical import analyze
from config import STOCK_UNIVERSE

mcp = FastMCP("Technical Analysis Server")


@mcp.tool()
def analyze_technicals(symbol: str) -> str:
    """
    Perform comprehensive technical analysis on a stock.
    Evaluates RSI, MACD, moving averages, Bollinger Bands, volume,
    and momentum. Returns a rating and detailed breakdown.

    Args:
        symbol: Stock ticker symbol (e.g., AAPL, NVDA)
    """
    result = analyze(symbol)

    if "error" in result:
        return f"Error analyzing {symbol}: {result['error']}"

    lines = [
        f"=== Technical Analysis: {symbol} ===",
        f"Current Price: ${result['current_price']:.2f}",
        f"Overall Rating: {result['rating']} (score: {result['score']}, normalized: {result['normalized_score']})",
        "",
        "Signals:",
    ]

    for key, detail in result["details"].items():
        score = result["signals"].get(key, "?")
        if isinstance(score, (int, float)):
            lines.append(f"  [{score:+d}] {detail}")
        else:
            lines.append(f"  [  ] {detail}")

    lines.append("")
    lines.append("Key Indicators:")
    ind = result["indicators"]
    lines.append(f"  RSI: {ind.get('rsi', 'N/A')}")
    lines.append(f"  MACD: {ind.get('macd', 'N/A')} (Signal: {ind.get('macd_signal', 'N/A')})")
    lines.append(f"  SMA20: ${ind.get('sma_20', 0):.2f} | SMA50: ${ind.get('sma_50', 0):.2f}")
    lines.append(f"  Bollinger: ${ind.get('bb_lower', 0):.2f} - ${ind.get('bb_upper', 0):.2f}")
    if ind.get("change_5d") is not None:
        lines.append(f"  5-Day Change: {ind['change_5d']:+.2f}%")
    if ind.get("change_20d") is not None:
        lines.append(f"  20-Day Change: {ind['change_20d']:+.2f}%")
    lines.append(f"  Support: ${ind.get('support_20d', 0):.2f} | Resistance: ${ind.get('resistance_20d', 0):.2f}")

    return "\n".join(lines)


@mcp.tool()
def scan_all_technicals() -> str:
    """
    Run technical analysis on all stocks in the trading universe.
    Returns a ranked summary from most bullish to most bearish signals.
    """
    results = []
    for symbol in STOCK_UNIVERSE:
        result = analyze(symbol)
        results.append(result)

    results.sort(key=lambda x: x.get("normalized_score", 0), reverse=True)

    lines = ["=== Technical Scan - All Stocks ===", ""]
    for r in results:
        rating = r.get("rating", "UNKNOWN")
        score = r.get("normalized_score", 0)
        price = r.get("current_price", 0)
        rsi = r.get("indicators", {}).get("rsi", "?")
        lines.append(f"  {r['symbol']:6s} | {rating:12s} | Score: {score:+.3f} | ${price:.2f} | RSI: {rsi}")

    return "\n".join(lines)


if __name__ == "__main__":
    mcp.run()
