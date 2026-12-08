"""
Configuration for the Agentic Trader system.
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ─── API Keys ───────────────────────────────────────────────────────────────
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

# ─── Trading Configuration ──────────────────────────────────────────────────
INITIAL_BALANCE = 100_000.00  # Starting paper trading balance
SPREAD_PCT = 0.001  # 0.1% simulated spread on trades
SHORT_MARGIN_REQ = 1.5  # 150% margin requirement for shorts
MAX_POSITION_PCT = 0.20  # Max 20% of portfolio in a single stock (long value + short size)
MIN_CASH_PCT = 0.20  # Buys and shorts must leave at least 20% of portfolio in cash
MIN_TRADE_VALUE = 100.0  # Minimum trade value in dollars

# ─── Stock Universe ─────────────────────────────────────────────────────────
# Diversified across sectors for balanced analysis
STOCK_UNIVERSE = [
    "AAPL",   # Technology - Consumer Electronics
    "MSFT",   # Technology - Software/Cloud
    "NVDA",   # Semiconductors
    "AMZN",   # E-commerce / Cloud
    "GOOGL",  # Technology - Search/Advertising
    "JPM",    # Financials - Banking
    "JNJ",    # Healthcare - Pharmaceuticals
    "XOM",    # Energy - Oil & Gas
]

# ─── Execution Settings ────────────────────────────────────────────────────
RUN_EVERY_N_MINUTES = int(os.getenv("RUN_EVERY_N_MINUTES", "60"))
MAX_AGENT_TURNS = 30
RUN_WHEN_MARKET_CLOSED = os.getenv("RUN_WHEN_MARKET_CLOSED", "true").lower() == "true"

# ─── Database ───────────────────────────────────────────────────────────────
DB_PATH = os.path.join(os.path.dirname(__file__), "trader.db")

# ─── MCP Server Paths ──────────────────────────────────────────────────────
PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
