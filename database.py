import os
import sqlite3
from contextlib import closing

# Anchored to this file so the app finds the same database no matter which
# folder it is launched from. Set MEALMATE_DB to use a different file (tests).
DB_NAME = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mealmate.db")


def get_db_path():
    return os.environ.get("MEALMATE_DB", DB_NAME)


def connect():
    """Open a connection with foreign keys enforced and dict-like rows."""
    conn = sqlite3.connect(get_db_path())
    conn.execute("PRAGMA foreign_keys = ON")   # must be set on every connection
    conn.row_factory = sqlite3.Row
    return conn


def _ensure_column(conn, table, column, ddl):
    """Add a column to an existing table if it is not there yet."""
    # table_xinfo (unlike table_info) also lists generated columns
    existing = {row[1] for row in conn.execute(f"PRAGMA table_xinfo({table})")}
    if column not in existing:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


# 1. USERS TABLE
def create_users_table():
    with closing(connect()) as conn, conn:
        conn.execute("""
        --sql
        CREATE TABLE IF NOT EXISTS users(
                    user_id               INTEGER PRIMARY KEY AUTOINCREMENT,
                    username              TEXT UNIQUE NOT NULL,
                    daily_budget          INTEGER DEFAULT 300,
                    monthly_budget        INTEGER GENERATED ALWAYS AS (daily_budget*30),
                    current_daily_balance REAL NOT NULL,
                    savings_balance       REAL NOT NULL DEFAULT 0,
                    last_weekly_reset     DATE DEFAULT CURRENT_DATE,
                    last_mothly_reset     DATE DEFAULT CURRENT_DATE,
                    last_daily_reset      DATE
                )
        ;
        """)
        # Older databases were created before last_daily_reset existed.
        # (No DEFAULT: SQLite refuses ALTER TABLE ... DEFAULT CURRENT_DATE.)
        _ensure_column(conn, "users", "last_daily_reset", "DATE")


# 2. MENU ITEMS TABLE
def create_menu_items_table():
    with closing(connect()) as conn, conn:
        conn.execute("""
        --sql
        CREATE TABLE IF NOT EXISTS menu_items(
                    item_id   INTEGER PRIMARY KEY AUTOINCREMENT,
                    item_name TEXT UNIQUE NOT NULL,
                    cost      REAL NOT NULL
                )
        ;
        """)


# 3. PURCHASE HISTORY TABLE
def create_purchases_table():
    with closing(connect()) as conn, conn:
        conn.execute("""
        --sql
        CREATE TABLE IF NOT EXISTS purchase_history(
                    purchase_id   INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id       INTEGER NOT NULL,
                    meal_name     TEXT NOT NULL,
                    cost          REAL NOT NULL,
                    purchase_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
                )
        ;
        """)
        conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_purchases_user_time
        ON purchase_history(user_id, purchase_time);
        """)


# 4. DAILY SUMMARIES TABLE
def create_daily_summaries_table():
    with closing(connect()) as conn, conn:
        conn.execute("""
        --sql
        CREATE TABLE IF NOT EXISTS daily_summaries(
                    summary_id       INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id          INTEGER NOT NULL,
                    log_date         DATE DEFAULT CURRENT_DATE,
                    allocated_budget REAL NOT NULL,
                    amount_spent     REAL NOT NULL,
                    leftover_saved   REAL NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                    UNIQUE(user_id, log_date)
                )
        ;
        """)


# 5. FOOD FUNDS TABLE (replaces food_funds.json: weekly / monthly tracking)
def create_food_funds_table():
    with closing(connect()) as conn, conn:
        conn.execute("""
        --sql
        CREATE TABLE IF NOT EXISTS food_funds(
                    fund_id            INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id            INTEGER UNIQUE NOT NULL,
                    monthly_budget     REAL NOT NULL DEFAULT 0,
                    monthly_spent      REAL NOT NULL DEFAULT 0,
                    weekly_budget      REAL NOT NULL DEFAULT 0,
                    weekly_spent       REAL NOT NULL DEFAULT 0,
                    last_weekly_reset  DATE,
                    last_monthly_reset DATE,
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
                )
        ;
        """)


# 6. MIGRATION LOG (so the JSON import can never run twice)
def create_schema_migrations_table():
    with closing(connect()) as conn, conn:
        conn.execute("""
        --sql
         CREATE TABLE IF NOT EXISTS schema_migrations(
                    name       TEXT PRIMARY KEY,
                    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
        ;
        """)


# 7. DATABASE INITIALIZATION
def initialize_database():
    create_users_table()
    create_menu_items_table()
    create_purchases_table()
    create_daily_summaries_table()
    create_food_funds_table()
    create_schema_migrations_table()


if __name__ == "__main__":
    initialize_database()
    print(f"[SYSTEM]: Mealmate schema initialized and verified, Hehe: {get_db_path()}")
