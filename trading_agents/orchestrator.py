"""
Agent definitions and MCP integration using the OpenAI Agents SDK.
Defines the four agents: Fundamental Analyst, Technical Analyst,
Sentiment Analyst, and Head Trader.
"""

import asyncio
import os
import sys

# The openai-agents SDK uses the package name "agents"
from agents import Agent, Runner
from agents.mcp import MCPServerStdio

from config import OPENAI_MODEL, PROJECT_DIR, MAX_AGENT_TURNS, STOCK_UNIVERSE
from trading_agents.templates import (
    fundamental_analyst_instructions,
    technical_analyst_instructions,
    sentiment_analyst_instructions,
    head_trader_instructions,
    analysis_request_message,
    trading_decision_message,
)
from core.accounts import Account
from core.market_data import get_bulk_prices
from core import database as db


SERVERS_DIR = os.path.join(PROJECT_DIR, "servers")


def _mcp_server(script_name: str) -> MCPServerStdio:
    """Create an MCP server connection to one of our servers."""
    return MCPServerStdio(
        params={
            "command": sys.executable,
            "args": [os.path.join(SERVERS_DIR, script_name)],
            "cwd": PROJECT_DIR,
        },
        name=script_name.replace("_server.py", "").replace("_", " ").title(),
        cache_tools_list=True,
        # The SDK default is 5s; the scan_all_* tools make 8+ Yahoo requests and can take longer.
        client_session_timeout_seconds=60,
    )


async def run_fundamental_analyst() -> str:
    """Run the fundamental analyst agent and return its analysis."""
    db.add_log("fundamental_analyst", "agent", "Starting fundamental analysis...")

    server = _mcp_server("fundamental_server.py")

    async with server:
        tools = await server.list_tools()
        agent = Agent(
            name="Fundamental Analyst",
            instructions=fundamental_analyst_instructions(),
            mcp_servers=[server],
            model=OPENAI_MODEL,
        )

        result = await Runner.run(
            agent,
            analysis_request_message(),
            max_turns=MAX_AGENT_TURNS,
        )

        analysis = result.final_output
        db.add_log("fundamental_analyst", "result", analysis[:500])
        return analysis


async def run_technical_analyst() -> str:
    """Run the technical analyst agent and return its analysis."""
    db.add_log("technical_analyst", "agent", "Starting technical analysis...")

    server = _mcp_server("technical_server.py")

    async with server:
        tools = await server.list_tools()
        agent = Agent(
            name="Technical Analyst",
            instructions=technical_analyst_instructions(),
            mcp_servers=[server],
            model=OPENAI_MODEL,
        )

        result = await Runner.run(
            agent,
            analysis_request_message(),
            max_turns=MAX_AGENT_TURNS,
        )

        analysis = result.final_output
        db.add_log("technical_analyst", "result", analysis[:500])
        return analysis


async def run_sentiment_analyst() -> str:
    """Run the sentiment analyst agent and return its analysis."""
    db.add_log("sentiment_analyst", "agent", "Starting sentiment analysis...")

    server = _mcp_server("sentiment_server.py")

    async with server:
        tools = await server.list_tools()
        agent = Agent(
            name="Sentiment Analyst",
            instructions=sentiment_analyst_instructions(),
            mcp_servers=[server],
            model=OPENAI_MODEL,
        )

        result = await Runner.run(
            agent,
            analysis_request_message(),
            max_turns=MAX_AGENT_TURNS,
        )

        analysis = result.final_output
        db.add_log("sentiment_analyst", "result", analysis[:500])
        return analysis


async def run_head_trader(
    fundamental_analysis: str,
    technical_analysis: str,
    sentiment_analysis: str,
) -> str:
    """
    Run the head trader agent with all three analyses.
    This agent makes final trading decisions and executes trades.
    """
    account = Account("main")
    prices = get_bulk_prices(STOCK_UNIVERSE)
    portfolio_report = account.report(prices)

    db.add_log("head_trader", "agent", "Starting trading session with all analyses...")

    accounts_srv = _mcp_server("accounts_server.py")
    market_srv = _mcp_server("market_server.py")

    async with accounts_srv, market_srv:
        agent = Agent(
            name="Head Trader",
            instructions=head_trader_instructions(portfolio_report),
            mcp_servers=[accounts_srv, market_srv],
            model=OPENAI_MODEL,
        )

        message = trading_decision_message(
            fundamental_analysis,
            technical_analysis,
            sentiment_analysis,
        )

        result = await Runner.run(
            agent,
            message,
            max_turns=MAX_AGENT_TURNS,
        )

        summary = result.final_output
        db.add_log("head_trader", "result", summary[:500])

        # Take portfolio snapshot after trading
        account = Account("main")
        prices = get_bulk_prices(STOCK_UNIVERSE)
        portfolio_value = account.get_portfolio_value(prices)
        db.save_snapshot(
            portfolio_value,
            account.balance,
            account.holdings,
            {k: {"shares": v["shares"], "entry_price": v["entry_price"]}
             for k, v in account.short_positions.items()},
        )

        return summary


async def run_trading_session() -> dict:
    """
    Run a complete trading session:
    1. Run all three analysts in parallel
    2. Feed their analyses to the head trader
    3. Return a summary of everything
    """
    db.add_log("system", "session", "=== New Trading Session Started ===")

    # Phase 1: Run all analysts in parallel
    print("Phase 1: Running analysts in parallel...")
    fundamental_task = asyncio.create_task(run_fundamental_analyst())
    technical_task = asyncio.create_task(run_technical_analyst())
    sentiment_task = asyncio.create_task(run_sentiment_analyst())

    fundamental_analysis, technical_analysis, sentiment_analysis = await asyncio.gather(
        fundamental_task, technical_task, sentiment_task
    )

    print("Phase 1 complete. All analyses received.")

    # Phase 2: Head trader makes decisions
    print("Phase 2: Head trader making decisions...")
    trading_summary = await run_head_trader(
        fundamental_analysis,
        technical_analysis,
        sentiment_analysis,
    )

    print("Phase 2 complete. Trading session finished.")
    db.add_log("system", "session", "=== Trading Session Complete ===")

    return {
        "fundamental_analysis": fundamental_analysis,
        "technical_analysis": technical_analysis,
        "sentiment_analysis": sentiment_analysis,
        "trading_summary": trading_summary,
    }
