import os
import sqlite3
from collections.abc import Iterator
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.database import connect_db, init_db
from app.schemas import (
    CategoryCreate,
    CategoryOut,
    CategoryTotal,
    CategoryUpdate,
    SummaryOut,
    TransactionCreate,
    TransactionOut,
    TransactionUpdate,
)

DATABASE_PATH = Path(os.environ.get("DATABASE_PATH", "data/expenses.db"))
TRANSACTION_SELECT = """
    SELECT t.id, t.amount, t.type, t.category_id, c.name AS category_name,
           t.date, t.note, t.created_at
    FROM transactions AS t
    JOIN categories AS c ON c.id = t.category_id
"""


def get_db(request: Request) -> Iterator[sqlite3.Connection]:
    connection = connect_db(request.app.state.database_path)
    try:
        yield connection
    finally:
        connection.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db(app.state.database_path)
    yield


def create_app(database_path: Path = DATABASE_PATH) -> FastAPI:
    app = FastAPI(
        title="Personal Expense Tracker API",
        version="1.0.0",
        description="REST API for tracking income, expenses, and spending summaries.",
        lifespan=lifespan,
    )
    app.state.database_path = database_path
    app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")

    @app.get("/", include_in_schema=False)
    def dashboard():
        return FileResponse(Path(__file__).parent / "static" / "index.html")

    @app.get("/health", tags=["health"])
    def health():
        return {"status": "ok"}

    @app.get("/categories", response_model=list[CategoryOut], tags=["categories"])
    def list_categories(db: sqlite3.Connection = Depends(get_db)):
        return [dict(row) for row in db.execute(
            "SELECT id, name, description FROM categories ORDER BY name"
        )]

    @app.post(
        "/categories",
        response_model=CategoryOut,
        status_code=status.HTTP_201_CREATED,
        tags=["categories"],
    )
    def create_category(payload: CategoryCreate, db: sqlite3.Connection = Depends(get_db)):
        try:
            cursor = db.execute(
                "INSERT INTO categories (name, description) VALUES (?, ?)",
                (payload.name, payload.description),
            )
            db.commit()
        except sqlite3.IntegrityError as exc:
            raise HTTPException(status_code=409, detail="Category name already exists") from exc
        return dict(db.execute(
            "SELECT id, name, description FROM categories WHERE id = ?", (cursor.lastrowid,)
        ).fetchone())

    @app.get("/categories/{category_id}", response_model=CategoryOut, tags=["categories"])
    def get_category(category_id: int, db: sqlite3.Connection = Depends(get_db)):
        row = db.execute(
            "SELECT id, name, description FROM categories WHERE id = ?", (category_id,)
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Category not found")
        return dict(row)

    @app.patch("/categories/{category_id}", response_model=CategoryOut, tags=["categories"])
    def update_category(
        category_id: int,
        payload: CategoryUpdate,
        db: sqlite3.Connection = Depends(get_db),
    ):
        values = payload.model_dump(exclude_unset=True)
        if "name" in values and values["name"] is None:
            raise HTTPException(status_code=422, detail="name cannot be null")
        if db.execute("SELECT 1 FROM categories WHERE id = ?", (category_id,)).fetchone() is None:
            raise HTTPException(status_code=404, detail="Category not found")
        assignments = ", ".join(f"{key} = ?" for key in values)
        try:
            db.execute(
                f"UPDATE categories SET {assignments} WHERE id = ?",
                (*values.values(), category_id),
            )
            db.commit()
        except sqlite3.IntegrityError as exc:
            raise HTTPException(status_code=409, detail="Category name already exists") from exc
        return dict(db.execute(
            "SELECT id, name, description FROM categories WHERE id = ?", (category_id,)
        ).fetchone())

    @app.delete(
        "/categories/{category_id}",
        status_code=status.HTTP_204_NO_CONTENT,
        tags=["categories"],
    )
    def delete_category(category_id: int, db: sqlite3.Connection = Depends(get_db)):
        try:
            cursor = db.execute("DELETE FROM categories WHERE id = ?", (category_id,))
            db.commit()
        except sqlite3.IntegrityError as exc:
            db.rollback()
            raise HTTPException(
                status_code=409, detail="Category is used by one or more transactions"
            ) from exc
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Category not found")
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @app.get("/transactions", response_model=list[TransactionOut], tags=["transactions"])
    def list_transactions(
        category_id: int | None = Query(default=None, gt=0),
        type: Literal["income", "expense"] | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        db: sqlite3.Connection = Depends(get_db),
    ):
        validate_date_range(start_date, end_date)
        clauses = []
        params: list[object] = []
        if category_id is not None:
            clauses.append("t.category_id = ?")
            params.append(category_id)
        if type is not None:
            clauses.append("t.type = ?")
            params.append(type)
        if start_date is not None:
            clauses.append("t.date >= ?")
            params.append(start_date.isoformat())
        if end_date is not None:
            clauses.append("t.date <= ?")
            params.append(end_date.isoformat())
        where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = db.execute(
            f"{TRANSACTION_SELECT}{where} ORDER BY t.date DESC, t.id DESC LIMIT ? OFFSET ?",
            (*params, limit, offset),
        )
        return [dict(row) for row in rows]

    @app.post(
        "/transactions",
        response_model=TransactionOut,
        status_code=status.HTTP_201_CREATED,
        tags=["transactions"],
    )
    def create_transaction(
        payload: TransactionCreate,
        db: sqlite3.Connection = Depends(get_db),
    ):
        ensure_category_exists(db, payload.category_id)
        cursor = db.execute(
            """
            INSERT INTO transactions (amount, type, category_id, date, note)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                payload.amount,
                payload.type,
                payload.category_id,
                payload.date.isoformat(),
                payload.note,
            ),
        )
        db.commit()
        return dict(db.execute(
            f"{TRANSACTION_SELECT} WHERE t.id = ?", (cursor.lastrowid,)
        ).fetchone())

    @app.get("/transactions/{transaction_id}", response_model=TransactionOut, tags=["transactions"])
    def get_transaction(transaction_id: int, db: sqlite3.Connection = Depends(get_db)):
        return transaction_or_404(db, transaction_id)

    @app.patch(
        "/transactions/{transaction_id}",
        response_model=TransactionOut,
        tags=["transactions"],
    )
    def update_transaction(
        transaction_id: int,
        payload: TransactionUpdate,
        db: sqlite3.Connection = Depends(get_db),
    ):
        values = payload.model_dump(exclude_unset=True)
        for field in ("amount", "type", "category_id", "date"):
            if field in values and values[field] is None:
                raise HTTPException(status_code=422, detail=f"{field} cannot be null")
        if "category_id" in values:
            ensure_category_exists(db, values["category_id"])
        if "date" in values:
            values["date"] = values["date"].isoformat()
        if not db.execute(
            "SELECT 1 FROM transactions WHERE id = ?", (transaction_id,)
        ).fetchone():
            raise HTTPException(status_code=404, detail="Transaction not found")
        assignments = ", ".join(f"{key} = ?" for key in values)
        db.execute(
            f"UPDATE transactions SET {assignments} WHERE id = ?",
            (*values.values(), transaction_id),
        )
        db.commit()
        return transaction_or_404(db, transaction_id)

    @app.delete(
        "/transactions/{transaction_id}",
        status_code=status.HTTP_204_NO_CONTENT,
        tags=["transactions"],
    )
    def delete_transaction(transaction_id: int, db: sqlite3.Connection = Depends(get_db)):
        cursor = db.execute("DELETE FROM transactions WHERE id = ?", (transaction_id,))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Transaction not found")
        db.commit()
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @app.get("/summary", response_model=SummaryOut, tags=["summary"])
    def get_summary(
        start_date: date | None = None,
        end_date: date | None = None,
        category_id: int | None = Query(default=None, gt=0),
        type: Literal["income", "expense"] | None = None,
        db: sqlite3.Connection = Depends(get_db),
    ):
        validate_date_range(start_date, end_date)
        clauses = []
        params: list[object] = []
        if start_date is not None:
            clauses.append("date >= ?")
            params.append(start_date.isoformat())
        if end_date is not None:
            clauses.append("date <= ?")
            params.append(end_date.isoformat())
        if category_id is not None:
            clauses.append("category_id = ?")
            params.append(category_id)
        if type is not None:
            clauses.append("type = ?")
            params.append(type)
        where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        totals = {
            row["type"]: row["total"]
            for row in db.execute(
                f"SELECT type, COALESCE(SUM(amount), 0) AS total FROM transactions{where} GROUP BY type",
                params,
            )
        }
        category_conditions = [f"t.{clause}" for clause in clauses]
        category_conditions.append("t.type = 'expense'")
        category_where = f" WHERE {' AND '.join(category_conditions)}"
        category_rows = db.execute(
            f"""
            SELECT t.category_id, c.name AS category_name, SUM(t.amount) AS amount
            FROM transactions AS t
            JOIN categories AS c ON c.id = t.category_id
            {category_where}
            GROUP BY t.category_id, c.name
            ORDER BY amount DESC
            """,
            params,
        )
        income_total = totals.get("income", 0)
        expense_total = totals.get("expense", 0)
        return {
            "income_total": income_total,
            "expense_total": expense_total,
            "balance": income_total - expense_total,
            "by_category": [dict(row) for row in category_rows],
        }

    return app


def validate_date_range(start_date: date | None, end_date: date | None) -> None:
    if start_date is not None and end_date is not None and start_date > end_date:
        raise HTTPException(status_code=422, detail="start_date must be on or before end_date")


def ensure_category_exists(db: sqlite3.Connection, category_id: int) -> None:
    if db.execute("SELECT 1 FROM categories WHERE id = ?", (category_id,)).fetchone() is None:
        raise HTTPException(status_code=404, detail="Category not found")


def transaction_or_404(db: sqlite3.Connection, transaction_id: int) -> dict:
    row = db.execute(
        f"{TRANSACTION_SELECT} WHERE t.id = ?", (transaction_id,)
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return dict(row)


app = create_app()
