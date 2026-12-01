import sqlite3
from typing import Any

from app.db.sqlite import UTC_NOW_EXPR

CATEGORY_SELECT = f"""
    SELECT
        c.id,
        c.name,
        c.description,
        COUNT(t.id) AS transaction_count,
        COALESCE(c.created_at, {UTC_NOW_EXPR}) AS created_at,
        COALESCE(c.updated_at, c.created_at, {UTC_NOW_EXPR}) AS updated_at
    FROM categories AS c
    LEFT JOIN transactions AS t ON t.category_id = c.id
"""

ALLOWED_CATEGORY_COLUMNS = ("name", "description")


class CategoryRepository:
    """Data access layer for categories in SQLite."""

    def __init__(self, db: sqlite3.Connection) -> None:
        self.db = db

    def list_all(self) -> list[dict[str, Any]]:
        rows = self.db.execute(
            f"{CATEGORY_SELECT} GROUP BY c.id ORDER BY c.name COLLATE NOCASE ASC"
        ).fetchall()
        return [dict(row) for row in rows]

    def get_by_id(self, category_id: int) -> dict[str, Any] | None:
        row = self.db.execute(
            f"{CATEGORY_SELECT} WHERE c.id = ? GROUP BY c.id",
            (category_id,),
        ).fetchone()
        return dict(row) if row is not None else None

    def exists(self, category_id: int) -> bool:
        row = self.db.execute(
            "SELECT 1 FROM categories WHERE id = ?",
            (category_id,),
        ).fetchone()
        return row is not None

    def exists_by_name(self, name: str, *, exclude_id: int | None = None) -> bool:
        folded = name.casefold()
        if exclude_id is None:
            row = self.db.execute(
                "SELECT 1 FROM categories WHERE py_casefold(name) = ?",
                (folded,),
            ).fetchone()
        else:
            row = self.db.execute(
                "SELECT 1 FROM categories WHERE py_casefold(name) = ? AND id != ?",
                (folded, exclude_id),
            ).fetchone()
        return row is not None

    def create(self, name: str, description: str | None) -> dict[str, Any]:
        cursor = self.db.execute(
            f"""
            INSERT INTO categories (name, description, created_at, updated_at)
            VALUES (?, ?, {UTC_NOW_EXPR}, {UTC_NOW_EXPR})
            """,
            (name, description),
        )
        self.db.commit()
        created = self.get_by_id(int(cursor.lastrowid))
        assert created is not None
        return created

    def update(self, category_id: int, values: dict[str, Any]) -> dict[str, Any] | None:
        filtered = {k: values[k] for k in ALLOWED_CATEGORY_COLUMNS if k in values}
        if not filtered:
            return self.get_by_id(category_id)
        assignments = [f"{col} = ?" for col in filtered]
        assignments.append(f"updated_at = {UTC_NOW_EXPR}")
        params = [*filtered.values(), category_id]
        cursor = self.db.execute(
            f"UPDATE categories SET {', '.join(assignments)} WHERE id = ?",
            params,
        )
        if cursor.rowcount == 0:
            return None
        self.db.commit()
        return self.get_by_id(category_id)

    def delete(self, category_id: int) -> bool:
        cursor = self.db.execute(
            "DELETE FROM categories WHERE id = ?",
            (category_id,),
        )
        if cursor.rowcount == 0:
            return False
        self.db.commit()
        return True
