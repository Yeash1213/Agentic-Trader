"""
MCP Server for market data.
Exposes tools for looking up stock prices and basic market info.
"""

import sys
import os

PROJECT_ROOT = os.path.dirname(os.path.dirname(__file__))
sys.path.insert(0, PROJECT_ROOT)

from mcp.server.fastmcp import FastMCP
from core.market_data import get_current_price, get_bulk_prices, get_stock_info, is_market_open
from config import STOCK_UNIVERSE

mcp = FastMCP("Market Data Server")


@mcp.tool()
def lookup_price(symbol: str) -> str:
    """
    Get the current price of a stock.

    Args:
        symbol: Stock ticker symbol (e.g., AAPL, MSFT, NVDA)
    """
    price = get_current_price(symbol)
    if price:
        return f"{symbol}: ${price:.2f}"
    return f"Could not retrieve price for {symbol}"


@mcp.tool()
def lookup_all_prices() -> str:
    """Get current prices for all stocks in our trading universe."""
    prices = get_bulk_prices(STOCK_UNIVERSE)
    lines = ["Current Stock Prices:"]
    for symbol in STOCK_UNIVERSE:
        if symbol in prices:
            lines.append(f"  {symbol}: ${prices[symbol]:.2f}")
        else:
            lines.append(f"  {symbol}: Price unavailable")
    return "\n".join(lines)


@mcp.tool()
def get_stock_overview(symbol: str) -> str:
    """
    Get a quick overview of a stock including sector, market cap, and key ratios.

    Args:
        symbol: Stock ticker symbol
    """
    info = get_stock_info(symbol)
    if "error" in info:
        return f"Error retrieving info for {symbol}: {info['error']}"

    parts = [
        f"=== {info.get('name', symbol)} ({symbol}) ===",
        f"Sector: {info.get('sector', 'Unknown')}",
        f"Industry: {info.get('industry', 'Unknown')}",
    ]

    mc = info.get("market_cap")
    if mc:
        if mc >= 1e12:
            parts.append(f"Market Cap: ${mc/1e12:.2f}T")
        elif mc >= 1e9:
            parts.append(f"Market Cap: ${mc/1e9:.2f}B")
        else:
            parts.append(f"Market Cap: ${mc/1e6:.0f}M")

    if info.get("pe_ratio"):
        parts.append(f"P/E Ratio: {info['pe_ratio']:.2f}")
    if info.get("dividend_yield"):
        parts.append(f"Dividend Yield: {info['dividend_yield']*100:.2f}%")
    if info.get("52w_high") and info.get("52w_low"):
        parts.append(f"52-Week Range: ${info['52w_low']:.2f} - ${info['52w_high']:.2f}")
    if info.get("recommendation"):
        parts.append(f"Analyst Recommendation: {info['recommendation']}")

    return "\n".join(parts)


@mcp.tool()
def check_market_status() -> str:
    """Check if the US stock market is currently open."""
    if is_market_open():
        return "The US stock market is currently OPEN."
    return "The US stock market is currently CLOSED. Prices shown are from the last trading session."


if __name__ == "__main__":
    mcp.run()
