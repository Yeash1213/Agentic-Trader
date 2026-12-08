"""
Gradio dashboard for the Agentic Trader system.
Displays portfolio performance, trade history, agent activity, and analytics.
"""

import sys
import os
import asyncio
from datetime import datetime

# Ensure project root is on the path when running this file directly
PROJECT_ROOT = os.path.dirname(os.path.dirname(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import pandas as pd
import gradio as gr
from dashboard.util import DASHBOARD_CSS, format_currency, format_pnl, format_pct
from config import STOCK_UNIVERSE, INITIAL_BALANCE
from core import database as db
from core.market_data import get_bulk_prices, get_current_price, is_market_open
from core.accounts import Account


def get_portfolio_data() -> dict:
    """Gather all portfolio data for the dashboard."""
    account = Account("main")
    prices = get_bulk_prices(STOCK_UNIVERSE)

    for symbol in list(account.holdings.keys()) + [s for s in account.short_positions.keys()]:
        if symbol not in prices:
            p = get_current_price(symbol)
            if p:
                prices[symbol] = p

    portfolio_value = account.get_portfolio_value(prices)
    pnl = portfolio_value - INITIAL_BALANCE
    pnl_pct = ((portfolio_value / INITIAL_BALANCE) - 1) * 100

    return {
        "account": account,
        "prices": prices,
        "portfolio_value": portfolio_value,
        "pnl": pnl,
        "pnl_pct": pnl_pct,
        "cash": account.balance,
    }


def build_holdings_table(account: Account, prices: dict) -> pd.DataFrame:
    """Build a DataFrame of current holdings."""
    rows = []
    for symbol, shares in account.holdings.items():
        price = prices.get(symbol, 0)
        value = shares * price
        rows.append({
            "Symbol": symbol,
            "Type": "LONG",
            "Shares": shares,
            "Price": f"${price:.2f}",
            "Value": f"${value:,.2f}",
        })

    for symbol, pos in account.short_positions.items():
        price = prices.get(symbol, pos["entry_price"])
        pnl = (pos["entry_price"] - price) * pos["shares"]
        rows.append({
            "Symbol": symbol,
            "Type": "SHORT",
            "Shares": pos["shares"],
            "Price": f"${price:.2f}",
            "Value": f"${pnl:+,.2f} (P&L)",
        })

    if not rows:
        return pd.DataFrame({"Status": ["No open positions"]})

    return pd.DataFrame(rows)


def build_trades_table() -> pd.DataFrame:
    """Build a DataFrame of recent trades."""
    trades = db.get_trades(limit=20)
    if not trades:
        return pd.DataFrame({"Status": ["No trades yet"]})

    rows = []
    for t in trades:
        rows.append({
            "Time": t["timestamp"][:19].replace("T", " "),
            "Action": t["action"],
            "Symbol": t["symbol"],
            "Shares": int(t["shares"]),
            "Price": f"${t['price']:.2f}",
            "Total": f"${t['total']:,.2f}",
            "Reasoning": (t.get("reasoning") or "")[:80],
        })

    return pd.DataFrame(rows)


def build_activity_log() -> str:
    """Build recent agent activity log."""
    logs = db.get_logs(limit=20)
    if not logs:
        return "No activity yet. Run a trading session to see agent activity."

    lines = []
    for log in logs:
        time_str = log["timestamp"][:19].replace("T", " ")
        source = log["source"].upper()
        lines.append(f"[{time_str}] [{source}] {log['message'][:150]}")

    return "\n".join(lines)


def refresh_dashboard():
    """Refresh all dashboard components."""
    data = get_portfolio_data()
    account = data["account"]
    prices = data["prices"]

    portfolio_str = format_currency(data["portfolio_value"])
    pnl_str = f"{format_pnl(data['pnl'])} ({format_pct(data['pnl_pct'])})"
    cash_str = format_currency(data["cash"])
    market_status = "OPEN" if is_market_open() else "CLOSED"

    holdings_df = build_holdings_table(account, prices)
    trades_df = build_trades_table()
    activity = build_activity_log()

    chart_data = db.get_snapshots(limit=200)
    if chart_data and len(chart_data) > 1:
        chart_df = pd.DataFrame({
            "Time": [s["timestamp"][:19].replace("T", " ") for s in chart_data],
            "Portfolio Value ($)": [s["total_value"] for s in chart_data],
        })
    else:
        chart_df = pd.DataFrame({
            "Time": [datetime.now().strftime("%Y-%m-%d %H:%M")],
            "Portfolio Value ($)": [data["portfolio_value"]],
        })

    return (
        portfolio_str,
        pnl_str,
        cash_str,
        market_status,
        holdings_df,
        trades_df,
        activity,
        chart_df,
    )


def trigger_trading_session():
    """Manually trigger a trading session from the dashboard."""
    from trading_agents.orchestrator import run_trading_session

    yield "Running trading session... This may take a few minutes."

    try:
        result = asyncio.run(run_trading_session())
        summary = result.get("trading_summary", "Session complete.")
        yield f"Session complete!\n\n{summary}"
    except Exception as e:
        yield f"Error during trading session: {e}"


def create_dashboard():
    """Create and return the Gradio dashboard."""
    with gr.Blocks(
        title="Agentic Trader Dashboard",
    ) as app:

        gr.Markdown("# Agentic Trader Dashboard")
        gr.Markdown(
            "Autonomous multi-agent trading system with fundamental, technical, and sentiment analysis.")

        # ─── Top Metrics ────────────────────────────────────────────────
        with gr.Row():
            portfolio_val = gr.Textbox(
                label="Portfolio Value", interactive=False)
            pnl_display = gr.Textbox(label="P&L", interactive=False)
            cash_display = gr.Textbox(label="Cash Balance", interactive=False)
            market_status = gr.Textbox(
                label="Market Status", interactive=False)

        # ─── Chart ──────────────────────────────────────────────────────
        with gr.Row():
            chart = gr.LinePlot(
                x="Time",
                y="Portfolio Value ($)",
                title="Portfolio Value Over Time",
            )

        # ─── Holdings & Trades ──────────────────────────────────────────
        with gr.Row():
            with gr.Column():
                gr.Markdown("### Current Positions")
                holdings_table = gr.Dataframe(label="Holdings")
            with gr.Column():
                gr.Markdown("### Recent Trades")
                trades_table = gr.Dataframe(label="Trade History")

        # ─── Activity Log ───────────────────────────────────────────────
        with gr.Row():
            activity_log = gr.Textbox(
                label="Agent Activity Log",
                lines=12,
                interactive=False,
                max_lines=20,
            )

        # ─── Controls ──────────────────────────────────────────────────
        with gr.Row():
            refresh_btn = gr.Button("Refresh Dashboard", variant="secondary")
            trade_btn = gr.Button("Run Trading Session", variant="primary")
            trade_output = gr.Textbox(
                label="Session Status", lines=3, interactive=False)

        # ─── Event Handlers ─────────────────────────────────────────────
        refresh_btn.click(
            fn=refresh_dashboard,
            outputs=[
                portfolio_val, pnl_display, cash_display, market_status,
                holdings_table, trades_table, activity_log, chart,
            ],
        )

        trade_btn.click(
            fn=trigger_trading_session,
            outputs=[trade_output],
        )

        app.load(
            fn=refresh_dashboard,
            outputs=[
                portfolio_val, pnl_display, cash_display, market_status,
                holdings_table, trades_table, activity_log, chart,
            ],
        )

    return app


if __name__ == "__main__":
    app = create_dashboard()
    app.launch(
        server_name="0.0.0.0",
        server_port=7860,
        css=DASHBOARD_CSS,
        theme=gr.themes.Soft(primary_hue="blue"),
    )
