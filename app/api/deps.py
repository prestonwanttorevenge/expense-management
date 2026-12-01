import sqlite3
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request

from app.db.sqlite import connect_db
from app.repositories.categories import CategoryRepository
from app.repositories.transactions import TransactionRepository
from app.services.categories import CategoryService
from app.services.transactions import TransactionService


def get_db(request: Request) -> Iterator[sqlite3.Connection]:
    connection = connect_db(request.app.state.database_path)
    try:
        yield connection
    finally:
        connection.close()


DbDep = Annotated[sqlite3.Connection, Depends(get_db)]


def get_category_service(db: DbDep) -> CategoryService:
    return CategoryService(CategoryRepository(db))


def get_transaction_service(db: DbDep) -> TransactionService:
    return TransactionService(
        TransactionRepository(db),
        CategoryRepository(db),
    )


CategoryServiceDep = Annotated[CategoryService, Depends(get_category_service)]
TransactionServiceDep = Annotated[TransactionService, Depends(get_transaction_service)]
