import sqlite3

# This is the file where all data will be saved.
# SQLite creates this file automatically — no database server needed.
DB_FILE = "activities.db"


def get_connection():
    """Open a connection to the database."""
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row  # lets us access columns by name, e.g. row["agent_id"]
    return conn


def create_table():
    """
    Create the agent_activities table if it doesn't exist yet.
    Each row = one trade action by one agent.
    """
    conn = get_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS agent_activities (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            agent_id      TEXT    NOT NULL,
            agent_name    TEXT    NOT NULL,
            trade_type    TEXT    NOT NULL,
            symbol        TEXT    NOT NULL,
            position_size REAL    NOT NULL,
            pnl           REAL,
            timestamp     TEXT    NOT NULL
        )
    """)
    conn.commit()
    conn.close()
