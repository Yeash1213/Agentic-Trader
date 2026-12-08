"""
Trading floor orchestrator.
Supports both manual (one-shot) and continuous (loop) execution modes.
"""

import asyncio
import argparse
from datetime import datetime

from config import RUN_EVERY_N_MINUTES, RUN_WHEN_MARKET_CLOSED
from core.market_data import is_market_open
from trading_agents.orchestrator import run_trading_session
from core import database as db


async def run_once():
    """Run a single trading session."""
    print(f"\n{'='*60}")
    print(f"  TRADING SESSION - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*60}\n")

    if not RUN_WHEN_MARKET_CLOSED and not is_market_open():
        print("Market is closed. Skipping this session.")
        print("(Set RUN_WHEN_MARKET_CLOSED=true to trade anyway)")
        return None

    try:
        result = await run_trading_session()

        print(f"\n{'='*60}")
        print("  SESSION RESULTS")
        print(f"{'='*60}")
        print("\n--- FUNDAMENTAL ANALYSIS ---")
        print(result["fundamental_analysis"][:1000])
        print("\n--- TECHNICAL ANALYSIS ---")
        print(result["technical_analysis"][:1000])
        print("\n--- SENTIMENT ANALYSIS ---")
        print(result["sentiment_analysis"][:1000])
        print("\n--- TRADING DECISIONS ---")
        print(result["trading_summary"])
        print(f"\n{'='*60}\n")

        return result

    except Exception as e:
        error_msg = f"Trading session error: {e}"
        print(error_msg)
        db.add_log("system", "error", error_msg)
        import traceback
        traceback.print_exc()
        return None


async def run_loop(interval_minutes: int):
    """Run trading sessions continuously, waiting interval_minutes between them."""
    print(f"\nStarting continuous trading mode.")
    print(f"Running every {interval_minutes} minutes.")
    print(f"Market-closed trading: {'enabled' if RUN_WHEN_MARKET_CLOSED else 'disabled'}")
    print("Press Ctrl+C to stop.\n")

    while True:
        await run_once()
        print(f"\nNext session in {interval_minutes} minutes...")
        await asyncio.sleep(interval_minutes * 60)


def main():
    parser = argparse.ArgumentParser(description="Agentic Trader - Autonomous Trading System")
    parser.add_argument(
        "--mode",
        choices=["once", "loop"],
        default="once",
        help="Execution mode: 'once' for a single session, 'loop' for continuous trading",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=None,
        help=f"Minutes between trading sessions in loop mode (default: {RUN_EVERY_N_MINUTES})",
    )
    args = parser.parse_args()

    if args.mode == "loop":
        interval = RUN_EVERY_N_MINUTES if args.interval is None else args.interval
        if interval <= 0:
            parser.error(f"--interval must be a positive number of minutes, got {interval}")
        asyncio.run(run_loop(interval))
    else:
        asyncio.run(run_once())


if __name__ == "__main__":
    main()
