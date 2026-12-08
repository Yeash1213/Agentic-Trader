"""
Initialize or reset the trading system.
Creates a fresh account with the starting balance.
"""

import os
from config import DB_PATH, INITIAL_BALANCE
from core import database as db
from core.accounts import Account


def reset_system():
    """Reset the entire system: delete database and start fresh."""
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
        print(f"Deleted existing database: {DB_PATH}")

    # Re-initialize database
    db.initialize_db()
    print("Database initialized with fresh tables.")

    # Create account with starting balance
    account = Account("main")
    account.balance = INITIAL_BALANCE
    account.holdings = {}
    account.short_positions = {}
    account.transactions = []
    account._save()

    print(f"Account created with ${INITIAL_BALANCE:,.2f} starting balance.")
    print("\nSystem reset complete. Ready to trade!")


if __name__ == "__main__":
    confirm = input(f"This will DELETE all trading data and reset to ${INITIAL_BALANCE:,.2f}. Continue? (yes/no): ")
    if confirm.lower() == "yes":
        reset_system()
    else:
        print("Reset cancelled.")
