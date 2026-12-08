"""
MCP Server for account/portfolio operations.
Exposes tools for buying, selling, shorting, and checking portfolio status.
"""

import sys
import os

# Add project root to path so we can import our modules
PROJECT_ROOT = os.path.dirname(os.path.dirname(__file__))
sys.path.insert(0, PROJECT_ROOT)

from mcp.server.fastmcp import FastMCP
from core.accounts import Account
from core.market_data import get_current_price, get_bulk_prices
from config import STOCK_UNIVERSE

mcp = FastMCP("Accounts Server")
account = Account("main")


def _held_prices() -> dict[str, float]:
    """Current prices of every symbol held or shorted, to value the portfolio for the risk limits."""
    prices = {}
    for symbol in set(account.holdings) | set(account.short_positions):
        p = get_current_price(symbol)
        if p:
            prices[symbol] = p
    return prices


@mcp.tool()
def get_portfolio() -> str:
    """Get the full portfolio report including balance, holdings, short positions, and P&L."""
    prices = get_bulk_prices(STOCK_UNIVERSE)
    for symbol in list(account.holdings.keys()) + [s for s in account.short_positions.keys()]:
        if symbol not in prices:
            p = get_current_price(symbol)
            if p:
                prices[symbol] = p
    return account.report(prices)


@mcp.tool()
def get_balance() -> str:
    """Get the current cash balance available for trading."""
    return f"Cash balance: ${account.balance:,.2f}"


@mcp.tool()
def get_holdings() -> str:
    """Get all current long stock positions."""
    if not account.holdings:
        return "No long positions currently held."
    lines = ["Current Holdings:"]
    for symbol, shares in account.holdings.items():
        price = get_current_price(symbol) or 0
        value = shares * price
        lines.append(f"  {symbol}: {shares} shares @ ${price:.2f} = ${value:,.2f}")
    return "\n".join(lines)


@mcp.tool()
def get_short_positions() -> str:
    """Get all current short positions."""
    if not account.short_positions:
        return "No short positions currently held."
    lines = ["Current Short Positions:"]
    for symbol, pos in account.short_positions.items():
        price = get_current_price(symbol) or pos["entry_price"]
        pnl = (pos["entry_price"] - price) * pos["shares"]
        lines.append(f"  {symbol}: {pos['shares']} shares (entry ${pos['entry_price']:.2f}, now ${price:.2f}, P&L: ${pnl:+,.2f})")
    return "\n".join(lines)


@mcp.tool()
def buy_shares(symbol: str, shares: int, reasoning: str = "") -> str:
    """
    Buy shares of a stock (go long).

    Args:
        symbol: Stock ticker symbol (e.g., AAPL, MSFT)
        shares: Number of shares to buy (must be positive integer)
        reasoning: Brief explanation for this trade decision
    """
    price = get_current_price(symbol)
    if not price:
        return f"Cannot get current price for {symbol}. Trade not executed."
    return account.buy(symbol, shares, price, reasoning, prices=_held_prices())


@mcp.tool()
def sell_shares(symbol: str, shares: int, reasoning: str = "") -> str:
    """
    Sell shares of a stock (close long position).

    Args:
        symbol: Stock ticker symbol
        shares: Number of shares to sell
        reasoning: Brief explanation for this trade decision
    """
    price = get_current_price(symbol)
    if not price:
        return f"Cannot get current price for {symbol}. Trade not executed."
    return account.sell(symbol, shares, price, reasoning)


@mcp.tool()
def short_sell(symbol: str, shares: int, reasoning: str = "") -> str:
    """
    Short sell shares of a stock (bet on price decrease).
    Requires margin (150% of position value held as collateral).

    Args:
        symbol: Stock ticker symbol
        shares: Number of shares to short
        reasoning: Brief explanation for this trade decision
    """
    price = get_current_price(symbol)
    if not price:
        return f"Cannot get current price for {symbol}. Trade not executed."
    return account.short(symbol, shares, price, reasoning, prices=_held_prices())


@mcp.tool()
def cover_short(symbol: str, shares: int, reasoning: str = "") -> str:
    """
    Cover (close) a short position by buying back shares.

    Args:
        symbol: Stock ticker symbol
        shares: Number of shares to cover
        reasoning: Brief explanation for this trade decision
    """
    price = get_current_price(symbol)
    if not price:
        return f"Cannot get current price for {symbol}. Trade not executed."
    return account.cover_short(symbol, shares, price, reasoning)


if __name__ == "__main__":
    mcp.run()
