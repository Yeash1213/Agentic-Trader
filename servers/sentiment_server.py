"""
MCP Server for sentiment analysis.
Exposes tools for analyzing market sentiment based on news and headlines.
"""

import sys
import os

PROJECT_ROOT = os.path.dirname(os.path.dirname(__file__))
sys.path.insert(0, PROJECT_ROOT)

from mcp.server.fastmcp import FastMCP
from analysis.sentiment import analyze
from config import STOCK_UNIVERSE

mcp = FastMCP("Sentiment Analysis Server")


@mcp.tool()
def analyze_sentiment(symbol: str) -> str:
    """
    Analyze market sentiment for a stock based on recent news.
    Scores news headlines and provides an overall sentiment rating.

    Args:
        symbol: Stock ticker symbol (e.g., AAPL, TSLA)
    """
    result = analyze(symbol)

    lines = [
        f"=== Sentiment Analysis: {symbol} ===",
        f"Overall Sentiment: {result['rating']}",
        f"Score: {result['normalized_score']:+.3f}",
        f"Articles Analyzed: {result['num_articles']}",
        f"  Positive: {result.get('positive_count', 0)}",
        f"  Negative: {result.get('negative_count', 0)}",
        f"  Neutral: {result.get('neutral_count', 0)}",
        "",
    ]

    if result["articles"]:
        lines.append("Recent Headlines:")
        for article in result["articles"][:8]:
            sentiment_icon = {
                "POSITIVE": "+",
                "NEGATIVE": "-",
                "NEUTRAL": "~",
            }.get(article["sentiment"], "?")
            lines.append(f"  [{sentiment_icon}] {article['title']}")
            if article.get("publisher"):
                lines.append(f"      — {article['publisher']}")

    lines.append("")
    lines.append(f"Summary: {result['summary']}")

    return "\n".join(lines)


@mcp.tool()
def scan_all_sentiment() -> str:
    """
    Run sentiment analysis on all stocks in the trading universe.
    Returns a ranked summary from most positive to most negative sentiment.
    """
    results = []
    for symbol in STOCK_UNIVERSE:
        result = analyze(symbol)
        results.append(result)

    results.sort(key=lambda x: x.get("normalized_score", 0), reverse=True)

    lines = ["=== Sentiment Scan - All Stocks ===", ""]
    for r in results:
        rating = r.get("rating", "UNKNOWN")
        score = r.get("normalized_score", 0)
        num = r.get("num_articles", 0)
        lines.append(f"  {r['symbol']:6s} | {rating:15s} | Score: {score:+.3f} | {num} articles")

    return "\n".join(lines)


if __name__ == "__main__":
    mcp.run()
