"""
Market data retrieval using yfinance.
Provides current prices, historical data, and basic stock info.
"""

import sys

import yfinance as yf
import pandas as pd
from datetime import datetime
from core import database as db


def get_current_price(symbol: str) -> float | None:
    """Get the latest available price for a stock."""
    try:
        ticker = yf.Ticker(symbol)
        price = ticker.fast_info.get("lastPrice")
        if price and price > 0:
            db.cache_price(symbol, datetime.now().strftime("%Y-%m-%d"), price)
            return round(price, 2)

        hist = ticker.history(period="1d")
        if not hist.empty:
            price = hist["Close"].iloc[-1]
            db.cache_price(symbol, datetime.now().strftime("%Y-%m-%d"), price)
            return round(float(price), 2)
    except Exception as e:
        print(f"Error fetching price for {symbol}: {e}")

    cached = db.get_cached_price(symbol, datetime.now().strftime("%Y-%m-%d"))
    return cached


def get_bulk_prices(symbols: list[str]) -> dict[str, float]:
    """Get current prices for multiple symbols."""
    prices = {}
    for symbol in symbols:
        price = get_current_price(symbol)
        if price:
            prices[symbol] = price
    return prices


def get_historical_prices(symbol: str, period: str = "3mo") -> pd.DataFrame:
    """
    Get historical OHLCV data.
    period: 1d, 5d, 1mo, 3mo, 6mo, 1y, 2y, 5y, max
    """
    try:
        ticker = yf.Ticker(symbol)
        hist = ticker.history(period=period)
        return hist
    except Exception as e:
        print(f"Error fetching history for {symbol}: {e}")
        return pd.DataFrame()


def get_stock_info(symbol: str) -> dict:
    """Get fundamental stock information."""
    try:
        ticker = yf.Ticker(symbol)
        info = ticker.info
        return {
            "symbol": symbol,
            "name": info.get("longName", symbol),
            "sector": info.get("sector", "Unknown"),
            "industry": info.get("industry", "Unknown"),
            "market_cap": info.get("marketCap"),
            "pe_ratio": info.get("trailingPE"),
            "forward_pe": info.get("forwardPE"),
            "pb_ratio": info.get("priceToBook"),
            "ps_ratio": info.get("priceToSalesTrailing12Months"),
            "dividend_yield": info.get("dividendYield"),
            "beta": info.get("beta"),
            "52w_high": info.get("fiftyTwoWeekHigh"),
            "52w_low": info.get("fiftyTwoWeekLow"),
            "50d_avg": info.get("fiftyDayAverage"),
            "200d_avg": info.get("twoHundredDayAverage"),
            "revenue": info.get("totalRevenue"),
            "revenue_growth": info.get("revenueGrowth"),
            "earnings_growth": info.get("earningsGrowth"),
            "profit_margin": info.get("profitMargins"),
            "operating_margin": info.get("operatingMargins"),
            "roe": info.get("returnOnEquity"),
            "roa": info.get("returnOnAssets"),
            "debt_to_equity": info.get("debtToEquity"),
            "current_ratio": info.get("currentRatio"),
            "free_cash_flow": info.get("freeCashflow"),
            "target_price": info.get("targetMeanPrice"),
            "recommendation": info.get("recommendationKey"),
            "num_analysts": info.get("numberOfAnalystOpinions"),
        }
    except Exception as e:
        print(f"Error fetching info for {symbol}: {e}")
        return {"symbol": symbol, "error": str(e)}


def _normalize_news_item(item: dict) -> dict:
    """
    Flatten one yfinance news item.

    yf.Search returns flat items (title, publisher, link, providerPublishTime).
    Ticker.news in yfinance 1.x nests the article under "content" (title,
    provider.displayName, canonicalUrl.url, pubDate, contentType).
    """
    content = item.get("content") or item
    provider = content.get("provider") or {}
    url = (content.get("canonicalUrl") or {}).get("url") or (content.get("clickThroughUrl") or {}).get("url")
    return {
        "title": (content.get("title") or "").strip(),
        "publisher": provider.get("displayName") or content.get("publisher", ""),
        "link": url or content.get("link", ""),
        "published": content.get("pubDate") or content.get("providerPublishTime", ""),
        "type": content.get("contentType") or content.get("type", ""),
    }


def get_news(symbol: str, limit: int = 10) -> list[dict]:
    """
    Get recent news headlines for a stock.

    Uses Yahoo's search endpoint first: the Ticker.news endpoint started
    returning 404 in December 2026. Items without a headline are dropped so
    they can't be scored as neutral articles.
    """
    fetchers = (
        ("search", lambda: yf.Search(symbol, news_count=limit, max_results=0).news),
        ("ticker", lambda: yf.Ticker(symbol).news),
    )
    for source, fetch in fetchers:
        try:
            items = [_normalize_news_item(i) for i in (fetch() or [])]
        except Exception as e:
            # stderr, not stdout: this runs inside MCP stdio servers, where stdout is the protocol stream.
            print(f"News via {source} failed for {symbol}: {e}", file=sys.stderr)
            continue
        items = [i for i in items if i["title"]]
        if items:
            return items[:limit]
    return []


def is_market_open() -> bool:
    """Check if US stock market is currently open (rough check)."""
    now = datetime.now()
    if now.weekday() > 4:
        return False
    hour = now.hour
    if hour < 9 or hour >= 16:
        return False
    if hour == 9 and now.minute < 30:
        return False
    return True
