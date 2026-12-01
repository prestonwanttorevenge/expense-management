import sqlite3
from pathlib import Path

UTC_NOW_EXPR = "strftime('%Y-%m-%dT%H:%M:%SZ', 'now')"


def _py_casefold(value: str | None) -> str | None:
    return value.casefold() if value is not None else None


def connect_db(path: Path) -> sqlite3.Connection:
    """Open a SQLite connection configured with WAL, foreign keys, and busy timeout."""
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.create_function("py_casefold", 1, _py_casefold)
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")
    connection.execute("PRAGMA busy_timeout = 5000")
    connection.execute("PRAGMA synchronous = NORMAL")
    return connection


def _table_columns(connection: sqlite3.Connection, table_name: str) -> set[str]:
    rows = connection.execute(f"PRAGMA table_info({table_name})").fetchall()
    return {row["name"] for row in rows}


def _ensure_timestamp_columns(connection: sqlite3.Connection) -> None:
    """Safely upgrade v1 tables that lack created_at or updated_at columns."""
    cat_cols = _table_columns(connection, "categories")
    if "created_at" not in cat_cols:
        connection.execute("ALTER TABLE categories ADD COLUMN created_at TEXT")
    if "updated_at" not in cat_cols:
        connection.execute("ALTER TABLE categories ADD COLUMN updated_at TEXT")
    connection.execute(
        f"UPDATE categories SET created_at = {UTC_NOW_EXPR} WHERE created_at IS NULL"
    )
    connection.execute(
        f"UPDATE categories SET updated_at = COALESCE(created_at, {UTC_NOW_EXPR}) "
        "WHERE updated_at IS NULL"
    )

    tx_cols = _table_columns(connection, "transactions")
    if "updated_at" not in tx_cols:
        connection.execute("ALTER TABLE transactions ADD COLUMN updated_at TEXT")
    connection.execute(
        f"UPDATE transactions SET updated_at = COALESCE(created_at, {UTC_NOW_EXPR}) "
        "WHERE updated_at IS NULL"
    )


def init_db(path: Path) -> None:
    """Create tables, upgrade legacy columns if present, and ensure composite indexes."""
    connection = connect_db(path)
    try:
        connection.executescript(
            f"""
            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL COLLATE NOCASE UNIQUE,
                description TEXT,
                created_at TEXT NOT NULL DEFAULT ({UTC_NOW_EXPR}),
                updated_at TEXT NOT NULL DEFAULT ({UTC_NOW_EXPR})
            );

            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                amount INTEGER NOT NULL CHECK (amount > 0),
                type TEXT NOT NULL CHECK (type IN ('income', 'expense')),
                category_id INTEGER NOT NULL REFERENCES categories(id) ON DELETE RESTRICT,
                date TEXT NOT NULL,
                note TEXT,
                created_at TEXT NOT NULL DEFAULT ({UTC_NOW_EXPR}),
                updated_at TEXT NOT NULL DEFAULT ({UTC_NOW_EXPR})
            );
            """
        )
        _ensure_timestamp_columns(connection)
        connection.executescript(
            """
            CREATE INDEX IF NOT EXISTS idx_transactions_date_id
                ON transactions(date DESC, id DESC);
            CREATE INDEX IF NOT EXISTS idx_transactions_type_date
                ON transactions(type, date DESC);
            CREATE INDEX IF NOT EXISTS idx_transactions_category_date
                ON transactions(category_id, date DESC);
            """
        )
        connection.commit()
    finally:
        connection.close()
