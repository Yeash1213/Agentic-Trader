"""
MCP Server for fundamental analysis.
Exposes tools for analyzing stocks based on financial fundamentals.
"""

import sys
import os

PROJECT_ROOT = os.path.dirname(os.path.dirname(__file__))
sys.path.insert(0, PROJECT_ROOT)

from mcp.server.fastmcp import FastMCP
from analysis.fundamental import analyze
from config import STOCK_UNIVERSE

mcp = FastMCP("Fundamental Analysis Server")


@mcp.tool()
def analyze_fundamentals(symbol: str) -> str:
    """
    Perform comprehensive fundamental analysis on a stock.
    Evaluates valuation (PE, PB), growth, profitability, financial health,
    and analyst consensus. Returns a rating and detailed breakdown.

    Args:
        symbol: Stock ticker symbol (e.g., AAPL, MSFT)
    """
    result = analyze(symbol)

    if "error" in result:
        return f"Error analyzing {symbol}: {result['error']}"

    lines = [
        f"=== Fundamental Analysis: {result.get('name', symbol)} ({symbol}) ===",
        f"Sector: {result.get('sector', 'Unknown')}",
        f"Overall Rating: {result['rating']} (score: {result['score']}, normalized: {result['normalized_score']})",
        "",
        "Detailed Breakdown:",
    ]

    for key, detail in result["details"].items():
        score = result["component_scores"].get(key, "?")
        lines.append(f"  [{score:+d}] {detail}")

    lines.append("")
    lines.append("Key Metrics:")
    metrics = result["metrics"]
    if metrics.get("market_cap"):
        mc = metrics["market_cap"]
        mc_str = f"${mc/1e12:.2f}T" if mc >= 1e12 else f"${mc/1e9:.2f}B" if mc >= 1e9 else f"${mc/1e6:.0f}M"
        lines.append(f"  Market Cap: {mc_str}")
    if metrics.get("pe_ratio"):
        lines.append(f"  P/E Ratio: {metrics['pe_ratio']:.2f}")
    if metrics.get("target_price"):
        lines.append(f"  Analyst Target Price: ${metrics['target_price']:.2f}")
    if metrics.get("beta"):
        lines.append(f"  Beta: {metrics['beta']:.2f}")

    return "\n".join(lines)


@mcp.tool()
def scan_all_fundamentals() -> str:
    """
    Run fundamental analysis on all stocks in the trading universe.
    Returns a ranked summary from strongest to weakest fundamentals.
    """
    results = []
    for symbol in STOCK_UNIVERSE:
        result = analyze(symbol)
        results.append(result)

    results.sort(key=lambda x: x.get("normalized_score", 0), reverse=True)

    lines = ["=== Fundamental Scan - All Stocks ===", ""]
    for r in results:
        name = r.get("name", r["symbol"])
        rating = r.get("rating", "UNKNOWN")
        score = r.get("normalized_score", 0)
        lines.append(f"  {r['symbol']:6s} | {rating:12s} | Score: {score:+.3f} | {name}")

    return "\n".join(lines)


if __name__ == "__main__":
    mcp.run()
