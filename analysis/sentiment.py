"""
Sentiment analysis module.
Gathers news and computes sentiment scores for stocks.
"""

from core.market_data import get_news


POSITIVE_KEYWORDS = [
    "surge", "soar", "rally", "gain", "rise", "jump", "boost", "profit",
    "beat", "exceed", "upgrade", "bullish", "growth", "record", "strong",
    "outperform", "optimistic", "positive", "upside", "breakout", "buy",
    "innovation", "breakthrough", "expansion", "dividend", "partnership",
]

NEGATIVE_KEYWORDS = [
    "drop", "fall", "decline", "crash", "plunge", "loss", "miss", "cut",
    "downgrade", "bearish", "weak", "underperform", "pessimistic", "risk",
    "layoff", "lawsuit", "investigation", "fine", "warning", "concern",
    "sell", "recession", "inflation", "debt", "default", "bankruptcy",
    "fraud", "scandal", "volatility", "downturn",
]


def _keyword_score(text: str) -> float:
    text_lower = text.lower()
    pos_count = sum(1 for kw in POSITIVE_KEYWORDS if kw in text_lower)
    neg_count = sum(1 for kw in NEGATIVE_KEYWORDS if kw in text_lower)
    total = pos_count + neg_count
    if total == 0:
        return 0.0
    return (pos_count - neg_count) / total


def analyze(symbol: str) -> dict:
    """
    Perform sentiment analysis on a stock based on recent news.
    Returns news items with sentiment scores and an aggregate rating.
    """
    news_items = get_news(symbol)

    if not news_items:
        return {
            "symbol": symbol,
            "rating": "NEUTRAL",
            "score": 0,
            "normalized_score": 0,
            "num_articles": 0,
            "articles": [],
            "summary": "No recent news found for analysis.",
        }

    scored_articles = []
    total_score = 0

    for item in news_items:
        title = item.get("title", "")
        score = _keyword_score(title)
        total_score += score

        if score > 0.2:
            sentiment = "POSITIVE"
        elif score < -0.2:
            sentiment = "NEGATIVE"
        else:
            sentiment = "NEUTRAL"

        scored_articles.append({
            "title": title,
            "publisher": item.get("publisher", ""),
            "sentiment": sentiment,
            "score": round(score, 3),
        })

    avg_score = total_score / len(scored_articles) if scored_articles else 0

    if avg_score > 0.3:
        rating = "VERY_POSITIVE"
    elif avg_score > 0.1:
        rating = "POSITIVE"
    elif avg_score > -0.1:
        rating = "NEUTRAL"
    elif avg_score > -0.3:
        rating = "NEGATIVE"
    else:
        rating = "VERY_NEGATIVE"

    pos_count = sum(1 for a in scored_articles if a["sentiment"] == "POSITIVE")
    neg_count = sum(1 for a in scored_articles if a["sentiment"] == "NEGATIVE")
    neutral_count = sum(1 for a in scored_articles if a["sentiment"] == "NEUTRAL")

    summary_parts = [
        f"Analyzed {len(scored_articles)} recent articles for {symbol}.",
        f"Positive: {pos_count}, Negative: {neg_count}, Neutral: {neutral_count}.",
        f"Overall sentiment: {rating} (score: {avg_score:.3f}).",
    ]

    return {
        "symbol": symbol,
        "rating": rating,
        "score": round(total_score, 3),
        "normalized_score": round(avg_score, 3),
        "num_articles": len(scored_articles),
        "positive_count": pos_count,
        "negative_count": neg_count,
        "neutral_count": neutral_count,
        "articles": scored_articles,
        "summary": " ".join(summary_parts),
    }
