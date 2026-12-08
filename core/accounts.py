"""
Paper trading account management with support for long positions, short selling,
and portfolio tracking.
"""

from datetime import datetime
import math
from config import INITIAL_BALANCE, SPREAD_PCT, SHORT_MARGIN_REQ, MAX_POSITION_PCT, MIN_CASH_PCT, MIN_TRADE_VALUE
from core import database as db


class Account:
    """
    Simulated brokerage account with support for:
    - Buying/selling stocks (long positions)
    - Short selling with margin requirements
    - Portfolio valuation
    - Transaction history
    """

    def __init__(self, account_id: str = "main"):
        self.account_id = account_id
        self.balance = INITIAL_BALANCE
        self.holdings: dict[str, float] = {}
        self.short_positions: dict[str, dict] = {}
        self.transactions: list[dict] = []
        self._load()

    def _load(self):
        data = db.load_account(self.account_id)
        if data:
            self.balance = data.get("balance", INITIAL_BALANCE)
            self.holdings = data.get("holdings", {})
            self.short_positions = data.get("short_positions", {})
            self.transactions = data.get("transactions", [])

    def _save(self):
        db.save_account(self.account_id, {
            "balance": self.balance,
            "holdings": self.holdings,
            "short_positions": self.short_positions,
            "transactions": self.transactions,
        })

    def _apply_spread(self, price: float, is_buy: bool) -> float:
        if is_buy:
            return price * (1 + SPREAD_PCT)
        return price * (1 - SPREAD_PCT)

    def _risk_limit_error(self, symbol: str, shares: int, current_price: float,
                          cash_per_share: float, prices: dict[str, float]) -> str | None:
        """
        Check a new BUY or SHORT against the risk limits, measured against
        portfolio value before the trade:
        - exposure to one stock (long value + short size) <= MAX_POSITION_PCT
        - cash left after the trade >= MIN_CASH_PCT
        Returns why the trade is blocked, or None if it is allowed.
        """
        portfolio_value = self.get_portfolio_value({**prices, symbol: current_price})
        if portfolio_value <= 0:
            return "Trade blocked by risk limits: portfolio value is not positive."

        existing = self.holdings.get(symbol, 0) + self.short_positions.get(symbol, {}).get("shares", 0)
        max_by_position = max(0, math.floor(MAX_POSITION_PCT * portfolio_value / current_price - existing))
        max_by_cash = max(0, math.floor((self.balance - MIN_CASH_PCT * portfolio_value) / cash_per_share))
        allowed = min(max_by_position, max_by_cash)
        if shares <= allowed:
            return None

        reasons = []
        if shares > max_by_position:
            exposure_pct = (existing + shares) * current_price / portfolio_value
            reasons.append(f"{symbol} would be {exposure_pct:.1%} of the portfolio (limit {MAX_POSITION_PCT:.0%})")
        if shares > max_by_cash:
            cash_pct = (self.balance - shares * cash_per_share) / portfolio_value
            reasons.append(f"cash would fall to {cash_pct:.1%} of the portfolio (minimum {MIN_CASH_PCT:.0%})")
        return f"Trade blocked by risk limits: {'; '.join(reasons)}. Max shares allowed now: {allowed}."

    def buy(self, symbol: str, shares: int, current_price: float, reasoning: str = "", *,
            prices: dict[str, float]) -> str:
        """prices: current prices of the symbols held or shorted, used to value the portfolio for the risk limits."""
        symbol = symbol.upper()
        if shares <= 0:
            return f"Shares must be a positive number, got {shares}."
        exec_price = self._apply_spread(current_price, is_buy=True)
        total_cost = exec_price * shares

        if total_cost < MIN_TRADE_VALUE:
            return f"Trade value ${total_cost:.2f} is below minimum ${MIN_TRADE_VALUE:.2f}"

        # Before the funds check, so the agent is told the size it can actually trade.
        blocked = self._risk_limit_error(symbol, shares, current_price, exec_price, prices)
        if blocked:
            return blocked

        if total_cost > self.balance:
            max_shares = int(self.balance / exec_price)
            return f"Insufficient funds. Balance: ${self.balance:.2f}, Cost: ${total_cost:.2f}. Max affordable: {max_shares} shares."

        self.balance -= total_cost
        self.holdings[symbol] = self.holdings.get(symbol, 0) + shares

        tx = {
            "timestamp": datetime.now().isoformat(),
            "action": "BUY",
            "symbol": symbol,
            "shares": shares,
            "price": exec_price,
            "total": total_cost,
            "reasoning": reasoning,
        }
        self.transactions.append(tx)
        self._save()

        db.record_trade(symbol, "BUY", shares, exec_price, total_cost, reasoning)
        db.add_log("account", "trade", f"BUY {shares} {symbol} @ ${exec_price:.2f} = ${total_cost:.2f}")

        return f"Bought {shares} shares of {symbol} at ${exec_price:.2f}. Total cost: ${total_cost:.2f}. Remaining balance: ${self.balance:.2f}"

    def sell(self, symbol: str, shares: int, current_price: float, reasoning: str = "") -> str:
        symbol = symbol.upper()
        if shares <= 0:
            return f"Shares must be a positive number, got {shares}."

        if symbol not in self.holdings or self.holdings[symbol] < shares:
            available = self.holdings.get(symbol, 0)
            return f"Cannot sell {shares} shares of {symbol}. You only hold {available} shares."

        exec_price = self._apply_spread(current_price, is_buy=False)
        total_proceeds = exec_price * shares

        self.balance += total_proceeds
        self.holdings[symbol] -= shares
        if self.holdings[symbol] == 0:
            del self.holdings[symbol]

        tx = {
            "timestamp": datetime.now().isoformat(),
            "action": "SELL",
            "symbol": symbol,
            "shares": shares,
            "price": exec_price,
            "total": total_proceeds,
            "reasoning": reasoning,
        }
        self.transactions.append(tx)
        self._save()

        db.record_trade(symbol, "SELL", shares, exec_price, total_proceeds, reasoning)
        db.add_log("account", "trade", f"SELL {shares} {symbol} @ ${exec_price:.2f} = ${total_proceeds:.2f}")

        return f"Sold {shares} shares of {symbol} at ${exec_price:.2f}. Proceeds: ${total_proceeds:.2f}. Balance: ${self.balance:.2f}"

    def short(self, symbol: str, shares: int, current_price: float, reasoning: str = "", *,
              prices: dict[str, float]) -> str:
        """prices: current prices of the symbols held or shorted, used to value the portfolio for the risk limits."""
        symbol = symbol.upper()
        if shares <= 0:
            return f"Shares must be a positive number, got {shares}."
        exec_price = self._apply_spread(current_price, is_buy=False)
        margin_required = exec_price * shares * SHORT_MARGIN_REQ

        blocked = self._risk_limit_error(symbol, shares, current_price, exec_price * SHORT_MARGIN_REQ, prices)
        if blocked:
            return blocked

        if margin_required > self.balance:
            max_shares = int(self.balance / (exec_price * SHORT_MARGIN_REQ))
            return f"Insufficient margin. Required: ${margin_required:.2f}, Balance: ${self.balance:.2f}. Max: {max_shares} shares."

        self.balance -= margin_required

        if symbol in self.short_positions:
            existing = self.short_positions[symbol]
            total_shares = existing["shares"] + shares
            avg_price = (existing["entry_price"] * existing["shares"] + exec_price * shares) / total_shares
            self.short_positions[symbol] = {
                "shares": total_shares,
                "entry_price": avg_price,
                "margin_held": existing.get("margin_held", 0) + margin_required,
            }
        else:
            self.short_positions[symbol] = {
                "shares": shares,
                "entry_price": exec_price,
                "margin_held": margin_required,
            }

        tx = {
            "timestamp": datetime.now().isoformat(),
            "action": "SHORT",
            "symbol": symbol,
            "shares": shares,
            "price": exec_price,
            "total": margin_required,
            "reasoning": reasoning,
        }
        self.transactions.append(tx)
        self._save()

        db.record_trade(symbol, "SHORT", shares, exec_price, margin_required, reasoning)
        db.add_log("account", "trade", f"SHORT {shares} {symbol} @ ${exec_price:.2f} (margin: ${margin_required:.2f})")

        return f"Shorted {shares} shares of {symbol} at ${exec_price:.2f}. Margin held: ${margin_required:.2f}. Balance: ${self.balance:.2f}"

    def cover_short(self, symbol: str, shares: int, current_price: float, reasoning: str = "") -> str:
        symbol = symbol.upper()
        if shares <= 0:
            return f"Shares must be a positive number, got {shares}."

        if symbol not in self.short_positions:
            return f"No short position in {symbol} to cover."

        position = self.short_positions[symbol]
        if shares > position["shares"]:
            return f"Cannot cover {shares} shares. Short position is only {position['shares']} shares."

        exec_price = self._apply_spread(current_price, is_buy=True)
        cover_cost = exec_price * shares

        entry_value = position["entry_price"] * shares
        pnl = entry_value - cover_cost

        margin_return = position["margin_held"] * (shares / position["shares"])
        self.balance += margin_return - cover_cost + entry_value

        remaining = position["shares"] - shares
        if remaining == 0:
            del self.short_positions[symbol]
        else:
            self.short_positions[symbol] = {
                "shares": remaining,
                "entry_price": position["entry_price"],
                "margin_held": position["margin_held"] - margin_return,
            }

        tx = {
            "timestamp": datetime.now().isoformat(),
            "action": "COVER",
            "symbol": symbol,
            "shares": shares,
            "price": exec_price,
            "total": cover_cost,
            "pnl": pnl,
            "reasoning": reasoning,
        }
        self.transactions.append(tx)
        self._save()

        db.record_trade(symbol, "COVER", shares, exec_price, cover_cost, reasoning)
        pnl_str = f"+${pnl:.2f}" if pnl >= 0 else f"-${abs(pnl):.2f}"
        db.add_log("account", "trade", f"COVER {shares} {symbol} @ ${exec_price:.2f} P&L: {pnl_str}")

        return f"Covered {shares} shares of {symbol} at ${exec_price:.2f}. P&L: {pnl_str}. Balance: ${self.balance:.2f}"

    def get_portfolio_value(self, prices: dict[str, float]) -> float:
        total = self.balance
        for symbol, shares in self.holdings.items():
            price = prices.get(symbol, 0)
            total += shares * price
        for symbol, pos in self.short_positions.items():
            price = prices.get(symbol, pos["entry_price"])
            unrealized_pnl = (pos["entry_price"] - price) * pos["shares"]
            total += unrealized_pnl
        return total

    def get_summary(self, prices: dict[str, float] = None) -> dict:
        prices = prices or {}
        portfolio_value = self.get_portfolio_value(prices) if prices else self.balance

        holdings_detail = {}
        for symbol, shares in self.holdings.items():
            price = prices.get(symbol, 0)
            holdings_detail[symbol] = {
                "shares": shares,
                "current_price": price,
                "market_value": shares * price,
            }

        shorts_detail = {}
        for symbol, pos in self.short_positions.items():
            price = prices.get(symbol, pos["entry_price"])
            unrealized = (pos["entry_price"] - price) * pos["shares"]
            shorts_detail[symbol] = {
                "shares": pos["shares"],
                "entry_price": pos["entry_price"],
                "current_price": price,
                "unrealized_pnl": unrealized,
            }

        return {
            "balance": self.balance,
            "portfolio_value": portfolio_value,
            "pnl": portfolio_value - INITIAL_BALANCE,
            "pnl_pct": ((portfolio_value / INITIAL_BALANCE) - 1) * 100,
            "holdings": holdings_detail,
            "short_positions": shorts_detail,
            "num_transactions": len(self.transactions),
        }

    def report(self, prices: dict[str, float] = None) -> str:
        s = self.get_summary(prices)
        lines = [
            f"=== Portfolio Report ===",
            f"Cash Balance: ${s['balance']:,.2f}",
            f"Total Portfolio Value: ${s['portfolio_value']:,.2f}",
            f"P&L: ${s['pnl']:,.2f} ({s['pnl_pct']:+.2f}%)",
            "",
        ]

        if s["holdings"]:
            lines.append("Long Positions:")
            for sym, info in s["holdings"].items():
                lines.append(f"  {sym}: {info['shares']} shares @ ${info['current_price']:.2f} = ${info['market_value']:,.2f}")

        if s["short_positions"]:
            lines.append("\nShort Positions:")
            for sym, info in s["short_positions"].items():
                pnl_str = f"+${info['unrealized_pnl']:.2f}" if info["unrealized_pnl"] >= 0 else f"-${abs(info['unrealized_pnl']):.2f}"
                lines.append(f"  {sym}: {info['shares']} shares (entry ${info['entry_price']:.2f}, now ${info['current_price']:.2f}) P&L: {pnl_str}")

        if not s["holdings"] and not s["short_positions"]:
            lines.append("No open positions.")

        lines.append(f"\nTotal Transactions: {s['num_transactions']}")
        return "\n".join(lines)
