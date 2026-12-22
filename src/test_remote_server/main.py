from contextlib import closing
from datetime import datetime, timedelta, timezone
import os
import sqlite3
import tempfile
from pathlib import Path
from fastmcp import FastMCP

CATEGORIES_PATH = Path(__file__).parent / "categories.json"

def default_db_path():
    """Use expenses.db beside this file; fall back to temp if it is read-only."""
    local = os.path.join(os.path.dirname(os.path.abspath(__file__)), "expenses.db")
    try:
        with closing(sqlite3.connect(local)) as conn:
            conn.execute("PRAGMA user_version = 1")  # test write
        return local
    except sqlite3.OperationalError:
        return os.path.join(tempfile.gettempdir(), "expenses.db")


DB_PATH = os.environ.get("DB_PATH") or default_db_path()
IST = timezone(timedelta(hours=5, minutes=30))

mcp = FastMCP("Expense Tracker Server")

SCHEMA = """
CREATE TABLE IF NOT EXISTS expenses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    description TEXT NOT NULL,
    amount REAL NOT NULL,
    category TEXT NOT NULL,
    subcategory TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT ''
)
"""
COLS = "date, timestamp, description, amount, category, subcategory, note"


def run(sql, params=()):
    with closing(sqlite3.connect(DB_PATH)) as conn, conn:
        conn.row_factory = sqlite3.Row
        cur = conn.execute(sql, params)
        return [dict(r) for r in cur.fetchall()], cur.rowcount


def init_db():
    with closing(sqlite3.connect(DB_PATH)) as conn, conn:
        conn.execute("BEGIN")
        info = conn.execute("PRAGMA table_info(expenses)").fetchall()
        old = any(c[1] == "id" and c[2].upper() == "INT" for c in info)
        if old:
            conn.execute("ALTER TABLE expenses RENAME TO expenses_old")
        conn.execute(SCHEMA)
        if old:  # keep old rows and give them real IDs
            conn.execute(
                f"INSERT INTO expenses (id, {COLS}) "
                f"SELECT rowid, {COLS} FROM expenses_old"
            )
            conn.execute("DROP TABLE expenses_old")


@mcp.tool()
def add_expense(date: str, description: str, amount: float, category: str,
                subcategory: str, note: str = "", timestamp: str | None = None):
    """Add an expense. date is YYYY-MM-DD; timestamp defaults to now (IST)."""
    timestamp = timestamp or datetime.now(IST).isoformat(timespec="seconds")
    with closing(sqlite3.connect(DB_PATH)) as conn, conn:
        cur = conn.execute(
            f"INSERT INTO expenses ({COLS}) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (date, timestamp, description, amount, category, subcategory, note),
        )
        return {"id": cur.lastrowid, "timestamp": timestamp}


@mcp.tool()
def list_expenses(start_date: str, end_date: str):
    """List all expenses with their IDs."""
    return run("SELECT * FROM expenses WHERE date BETWEEN ? AND ? ORDER BY timestamp, id",
               (start_date, end_date))[0]


@mcp.tool()
def summarise_expenses():
    """Total spending per category."""
    return run("SELECT category, COUNT(*) AS count, SUM(amount) AS total "
               "FROM expenses GROUP BY category ORDER BY total DESC")[0]


@mcp.tool()
def edit_expense(expense_id: int, date: str | None = None,
                 timestamp: str | None = None, description: str | None = None,
                 amount: float | None = None, category: str | None = None,
                 subcategory: str | None = None, note: str | None = None):
    """Update only the fields provided, for one expense ID."""
    fields = {k: v for k, v in locals().items()
              if k != "expense_id" and v is not None}
    if not fields:
        return "No fields to update"
    sets = ", ".join(f"{k} = ?" for k in fields)
    count = run(f"UPDATE expenses SET {sets} WHERE id = ?",
                (*fields.values(), expense_id))[1]
    return f"{count} rows updated"


@mcp.tool()
def delete_expense(expense_id: int):
    """Delete exactly one expense by ID."""
    count = run("DELETE FROM expenses WHERE id = ?", (expense_id,))[1]
    return f"{count} rows deleted"

@mcp.resource("expenses://categories")
def categories():
    """Return all available expense categories."""
    with open(CATEGORIES_PATH, "r", encoding="utf-8") as f:
        return f.read()

init_db()

if __name__ == "__main__":
    mcp.run (transport="http", host="0.0.0.0", port=8000)