import sqlite3
from datetime import date
from typing import Any

from app.db.sqlite import UTC_NOW_EXPR

TRANSACTION_SELECT = f"""
    SELECT
        t.id,
        t.amount,
        t.type,
        t.category_id,
        c.name AS category_name,
        t.date,
        t.note,
        COALESCE(t.created_at, {UTC_NOW_EXPR}) AS created_at,
        COALESCE(t.updated_at, t.created_at, {UTC_NOW_EXPR}) AS updated_at
    FROM transactions AS t
    JOIN categories AS c ON c.id = t.category_id
"""

ALLOWED_TRANSACTION_COLUMNS = ("amount", "type", "category_id", "date", "note")

SORT_COLUMNS = {
    "date": "t.date",
    "amount": "t.amount",
    "created_at": "t.created_at",
}

SORT_ORDERS = {
    "asc": "ASC",
    "desc": "DESC",
}


def _build_where(
    *,
    category_id: int | None = None,
    tx_type: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    q: str | None = None,
) -> tuple[list[str], list[Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if category_id is not None:
        clauses.append("t.category_id = ?")
        params.append(category_id)
    if tx_type is not None:
        clauses.append("t.type = ?")
        params.append(tx_type)
    if start_date is not None:
        clauses.append("t.date >= ?")
        params.append(start_date.isoformat())
    if end_date is not None:
        clauses.append("t.date <= ?")
        params.append(end_date.isoformat())
    if q:
        pattern = f"%{q.casefold()}%"
        clauses.append("(py_casefold(COALESCE(t.note, '')) LIKE ? OR py_casefold(c.name) LIKE ?)")
        params.extend((pattern, pattern))
    return clauses, params


class TransactionRepository:
    """Data access layer for transactions and aggregated summaries."""

    def __init__(self, db: sqlite3.Connection) -> None:
        self.db = db

    def list_paginated(
        self,
        *,
        category_id: int | None = None,
        tx_type: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        q: str | None = None,
        sort_by: str = "date",
        order: str = "desc",
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], int]:
        clauses, params = _build_where(
            category_id=category_id,
            tx_type=tx_type,
            start_date=start_date,
            end_date=end_date,
            q=q,
        )
        where_sql = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        total_row = self.db.execute(
            f"""
            SELECT COUNT(*) AS total
            FROM transactions AS t
            JOIN categories AS c ON c.id = t.category_id
            {where_sql}
            """,
            params,
        ).fetchone()
        total = int(total_row["total"]) if total_row is not None else 0

        sort_col = SORT_COLUMNS[sort_by]
        sort_dir = SORT_ORDERS[order]
        rows = self.db.execute(
            f"""
            {TRANSACTION_SELECT}
            {where_sql}
            ORDER BY {sort_col} {sort_dir}, t.id {sort_dir}
            LIMIT ? OFFSET ?
            """,
            (*params, limit, offset),
        ).fetchall()
        return [dict(row) for row in rows], total

    def get_by_id(self, transaction_id: int) -> dict[str, Any] | None:
        row = self.db.execute(
            f"{TRANSACTION_SELECT} WHERE t.id = ?",
            (transaction_id,),
        ).fetchone()
        return dict(row) if row is not None else None

    def create(
        self,
        *,
        amount: int,
        tx_type: str,
        category_id: int,
        tx_date: date,
        note: str | None,
    ) -> dict[str, Any]:
        cursor = self.db.execute(
            f"""
            INSERT INTO transactions (amount, type, category_id, date, note, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, {UTC_NOW_EXPR}, {UTC_NOW_EXPR})
            """,
            (amount, tx_type, category_id, tx_date.isoformat(), note),
        )
        self.db.commit()
        created = self.get_by_id(int(cursor.lastrowid))
        assert created is not None
        return created

    def update(self, transaction_id: int, values: dict[str, Any]) -> dict[str, Any] | None:
        filtered = {k: values[k] for k in ALLOWED_TRANSACTION_COLUMNS if k in values}
        if not filtered:
            return self.get_by_id(transaction_id)
        if "date" in filtered and isinstance(filtered["date"], date):
            filtered["date"] = filtered["date"].isoformat()
        assignments = [f"{col} = ?" for col in filtered]
        assignments.append(f"updated_at = {UTC_NOW_EXPR}")
        params = [*filtered.values(), transaction_id]
        cursor = self.db.execute(
            f"UPDATE transactions SET {', '.join(assignments)} WHERE id = ?",
            params,
        )
        if cursor.rowcount == 0:
            return None
        self.db.commit()
        return self.get_by_id(transaction_id)

    def delete(self, transaction_id: int) -> bool:
        cursor = self.db.execute(
            "DELETE FROM transactions WHERE id = ?",
            (transaction_id,),
        )
        if cursor.rowcount == 0:
            return False
        self.db.commit()
        return True

    def get_summary_aggregates(
        self,
        *,
        category_id: int | None = None,
        tx_type: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        q: str | None = None,
        group_by: str = "day",
    ) -> dict[str, Any]:
        clauses, params = _build_where(
            category_id=category_id,
            tx_type=tx_type,
            start_date=start_date,
            end_date=end_date,
            q=q,
        )
        where_sql = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        totals_rows = self.db.execute(
            f"""
            SELECT
                t.type,
                COALESCE(SUM(t.amount), 0) AS total,
                COUNT(t.id) AS count
            FROM transactions AS t
            JOIN categories AS c ON c.id = t.category_id
            {where_sql}
            GROUP BY t.type
            """,
            params,
        ).fetchall()

        income_total = 0
        expense_total = 0
        transaction_count = 0
        for row in totals_rows:
            transaction_count += int(row["count"])
            if row["type"] == "income":
                income_total = int(row["total"])
            elif row["type"] == "expense":
                expense_total = int(row["total"])

        breakdown_rows = self.db.execute(
            f"""
            SELECT
                t.type,
                t.category_id,
                c.name AS category_name,
                SUM(t.amount) AS amount,
                COUNT(t.id) AS count
            FROM transactions AS t
            JOIN categories AS c ON c.id = t.category_id
            {where_sql}
            GROUP BY t.type, t.category_id, c.name
            ORDER BY amount DESC, c.name COLLATE NOCASE ASC
            """,
            params,
        ).fetchall()

        expense_by_category: list[dict[str, Any]] = []
        income_by_category: list[dict[str, Any]] = []
        for row in breakdown_rows:
            amount = int(row["amount"])
            row_type = row["type"]
            denom = expense_total if row_type == "expense" else income_total
            pct = round((amount / denom) * 100, 1) if denom > 0 else 0.0
            entry = {
                "category_id": int(row["category_id"]),
                "category_name": row["category_name"],
                "amount": amount,
                "count": int(row["count"]),
                "percentage": pct,
            }
            if row_type == "expense":
                expense_by_category.append(entry)
            elif row_type == "income":
                income_by_category.append(entry)

        period_expr = (
            "substr(t.date, 1, 7)" if group_by == "month" else "substr(t.date, 1, 10)"
        )
        timeline_rows = self.db.execute(
            f"""
            SELECT
                {period_expr} AS period,
                COALESCE(SUM(CASE WHEN t.type = 'income' THEN t.amount ELSE 0 END), 0) AS income,
                COALESCE(SUM(CASE WHEN t.type = 'expense' THEN t.amount ELSE 0 END), 0) AS expense,
                COUNT(t.id) AS count
            FROM transactions AS t
            JOIN categories AS c ON c.id = t.category_id
            {where_sql}
            GROUP BY period
            ORDER BY period ASC
            """,
            params,
        ).fetchall()

        timeline = [
            {
                "period": row["period"],
                "income": int(row["income"]),
                "expense": int(row["expense"]),
                "balance": int(row["income"]) - int(row["expense"]),
                "count": int(row["count"]),
            }
            for row in timeline_rows
        ]

        return {
            "income_total": income_total,
            "expense_total": expense_total,
            "transaction_count": transaction_count,
            "expense_by_category": expense_by_category,
            "income_by_category": income_by_category,
            "timeline": timeline,
        }
