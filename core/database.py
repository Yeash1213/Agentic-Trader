"""
SQLite database layer for persistent storage of accounts, logs, and market data.
"""

import sqlite3
import json
from datetime import datetime
from config import DB_PATH


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def initialize_db():
    """Create all tables if they don't exist."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS accounts (
            id TEXT PRIMARY KEY,
            data TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            source TEXT NOT NULL,
            log_type TEXT NOT NULL,
            message TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS market_cache (
            symbol TEXT NOT NULL,
            date TEXT NOT NULL,
            price REAL NOT NULL,
            PRIMARY KEY (symbol, date)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS trades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            symbol TEXT NOT NULL,
            action TEXT NOT NULL,
            shares REAL NOT NULL,
            price REAL NOT NULL,
            total REAL NOT NULL,
            reasoning TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS portfolio_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            total_value REAL NOT NULL,
            cash REAL NOT NULL,
            holdings_json TEXT NOT NULL,
            short_positions_json TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()


# ─── Account Operations ────────────────────────────────────────────────────

def save_account(account_id: str, data: dict):
    conn = get_connection()
    now = datetime.now().isoformat()
    conn.execute(
        "INSERT OR REPLACE INTO accounts (id, data, updated_at) VALUES (?, ?, ?)",
        (account_id, json.dumps(data), now)
    )
    conn.commit()
    conn.close()


def load_account(account_id: str) -> dict | None:
    conn = get_connection()
    row = conn.execute("SELECT data FROM accounts WHERE id = ?", (account_id,)).fetchone()
    conn.close()
    if row:
        return json.loads(row["data"])
    return None


# ─── Logging ────────────────────────────────────────────────────────────────

def add_log(source: str, log_type: str, message: str):
    conn = get_connection()
    now = datetime.now().isoformat()
    conn.execute(
        "INSERT INTO logs (timestamp, source, log_type, message) VALUES (?, ?, ?, ?)",
        (now, source, log_type, message)
    )
    conn.commit()
    conn.close()


def get_logs(source: str = None, limit: int = 50) -> list[dict]:
    conn = get_connection()
    if source:
        rows = conn.execute(
            "SELECT * FROM logs WHERE source = ? ORDER BY id DESC LIMIT ?",
            (source, limit)
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM logs ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ─── Trade History ──────────────────────────────────────────────────────────

def record_trade(symbol: str, action: str, shares: float, price: float, total: float, reasoning: str = ""):
    conn = get_connection()
    now = datetime.now().isoformat()
    conn.execute(
        "INSERT INTO trades (timestamp, symbol, action, shares, price, total, reasoning) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (now, symbol, action, shares, price, total, reasoning)
    )
    conn.commit()
    conn.close()


def get_trades(limit: int = 50) -> list[dict]:
    conn = get_connection()
    rows = conn.execute("SELECT * FROM trades ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ─── Portfolio Snapshots ────────────────────────────────────────────────────

def save_snapshot(total_value: float, cash: float, holdings: dict, short_positions: dict):
    conn = get_connection()
    now = datetime.now().isoformat()
    conn.execute(
        "INSERT INTO portfolio_snapshots (timestamp, total_value, cash, holdings_json, short_positions_json) VALUES (?, ?, ?, ?, ?)",
        (now, total_value, cash, json.dumps(holdings), json.dumps(short_positions))
    )
    conn.commit()
    conn.close()


def get_snapshots(limit: int = 500) -> list[dict]:
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM portfolio_snapshots ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    results = []
    for r in rows:
        d = dict(r)
        d["holdings"] = json.loads(d["holdings_json"])
        d["short_positions"] = json.loads(d["short_positions_json"])
        results.append(d)
    return list(reversed(results))


# ─── Market Cache ───────────────────────────────────────────────────────────

def cache_price(symbol: str, date: str, price: float):
    conn = get_connection()
    conn.execute(
        "INSERT OR REPLACE INTO market_cache (symbol, date, price) VALUES (?, ?, ?)",
        (symbol, date, price)
    )
    conn.commit()
    conn.close()


def get_cached_price(symbol: str, date: str) -> float | None:
    conn = get_connection()
    row = conn.execute(
        "SELECT price FROM market_cache WHERE symbol = ? AND date = ?",
        (symbol, date)
    ).fetchone()
    conn.close()
    return row["price"] if row else None


# Initialize on import
initialize_db()
