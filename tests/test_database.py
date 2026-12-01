import sqlite3
from concurrent.futures import ThreadPoolExecutor

from app.db.sqlite import connect_db, init_db
from scripts.seed_demo import seed_database


def test_connection_can_be_used_by_a_worker_thread_with_wal(tmp_path):
    connection = connect_db(tmp_path / "test.db")
    try:
        journal_mode = connection.execute("PRAGMA journal_mode").fetchone()[0]
        foreign_keys = connection.execute("PRAGMA foreign_keys").fetchone()[0]
        assert journal_mode.lower() == "wal"
        assert foreign_keys == 1

        with ThreadPoolExecutor(max_workers=1) as worker:
            result = worker.submit(
                lambda: connection.execute("SELECT 1").fetchone()[0]
            ).result()
        assert result == 1
    finally:
        connection.close()


def test_init_db_upgrades_legacy_v1_schema_safely(tmp_path):
    db_path = tmp_path / "legacy.db"
    conn = sqlite3.connect(db_path)
    conn.executescript(
        """
        CREATE TABLE categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL COLLATE NOCASE UNIQUE,
            description TEXT
        );
        CREATE TABLE transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            amount INTEGER NOT NULL CHECK (amount > 0),
            type TEXT NOT NULL CHECK (type IN ('income', 'expense')),
            category_id INTEGER NOT NULL REFERENCES categories(id) ON DELETE RESTRICT,
            date TEXT NOT NULL,
            note TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
        INSERT INTO categories (name, description) VALUES ('Legacy', 'Old row');
        INSERT INTO transactions (amount, type, category_id, date, note)
            VALUES (50000, 'expense', 1, '2026-10-01', 'Legacy tx');
        """
    )
    conn.commit()
    conn.close()

    init_db(db_path)
    upgraded = connect_db(db_path)
    try:
        cat_cols = {
            row["name"]
            for row in upgraded.execute("PRAGMA table_info(categories)").fetchall()
        }
        tx_cols = {
            row["name"]
            for row in upgraded.execute("PRAGMA table_info(transactions)").fetchall()
        }
        assert {"created_at", "updated_at"}.issubset(cat_cols)
        assert {"created_at", "updated_at"}.issubset(tx_cols)

        tx = upgraded.execute("SELECT amount, note, updated_at FROM transactions").fetchone()
        assert tx["amount"] == 50000
        assert tx["note"] == "Legacy tx"
        assert tx["updated_at"] is not None
    finally:
        upgraded.close()

    # Regression: inserting via API into an upgraded legacy v1 DB must still populate timestamps
    from fastapi.testclient import TestClient
    from app.main import create_app

    with TestClient(create_app(db_path)) as client:
        cat_res = client.post("/api/v1/categories", json={"name": "NewAfterUpgrade"})
        assert cat_res.status_code == 201
        tx_res = client.post(
            "/api/v1/transactions",
            json={
                "amount": 25000,
                "type": "expense",
                "category_id": cat_res.json()["id"],
                "date": "2026-11-28",
            },
        )
        assert tx_res.status_code == 201
        assert client.get("/api/v1/categories").status_code == 200
        assert client.get("/api/v1/transactions").status_code == 200


def test_seed_demo_populates_and_is_idempotent(tmp_path):
    db_path = tmp_path / "demo.db"
    cats1, txs1 = seed_database(db_path)
    assert cats1 == 7
    assert txs1 == 18

    cats2, txs2 = seed_database(db_path)
    assert (cats2, txs2) == (cats1, txs1)


def test_query_plan_uses_date_index(tmp_path):
    db_path = tmp_path / "plan.db"
    init_db(db_path)
    conn = connect_db(db_path)
    try:
        plan_rows = conn.execute(
            """
            EXPLAIN QUERY PLAN
            SELECT id, amount FROM transactions
            WHERE date >= '2026-11-01' AND date <= '2026-11-30'
            ORDER BY date DESC, id DESC
            """
        ).fetchall()
        details = " ".join(row["detail"] for row in plan_rows)
        assert "idx_transactions_date_id" in details
    finally:
        conn.close()
