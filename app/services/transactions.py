from datetime import date
from typing import Any

from app.core.exceptions import DomainValidationError, NotFoundError
from app.repositories.categories import CategoryRepository
from app.repositories.transactions import TransactionRepository
from app.schemas.transaction import (
    TransactionCreate,
    TransactionReplace,
    TransactionUpdate,
)


def validate_date_range(start_date: date | None, end_date: date | None) -> None:
    if start_date is not None and end_date is not None and start_date > end_date:
        raise DomainValidationError(
            "Ngày bắt đầu phải trước hoặc bằng ngày kết thúc.",
            code="INVALID_DATE_RANGE",
            errors=[
                {
                    "field": "start_date",
                    "message": "start_date must be on or before end_date",
                }
            ],
        )


class TransactionService:
    """Business logic for transactions and cashflow summaries."""

    def __init__(
        self,
        tx_repo: TransactionRepository,
        cat_repo: CategoryRepository,
    ) -> None:
        self.tx_repo = tx_repo
        self.cat_repo = cat_repo

    def _ensure_category_exists(self, category_id: int) -> None:
        if not self.cat_repo.exists(category_id):
            raise NotFoundError(
                "Không tìm thấy danh mục tương ứng.", code="CATEGORY_NOT_FOUND"
            )

    def list_transactions(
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
    ) -> dict[str, Any]:
        validate_date_range(start_date, end_date)
        cleaned_q = q.strip() if q else None
        items, total = self.tx_repo.list_paginated(
            category_id=category_id,
            tx_type=tx_type,
            start_date=start_date,
            end_date=end_date,
            q=cleaned_q or None,
            sort_by=sort_by,
            order=order,
            limit=limit,
            offset=offset,
        )
        return {
            "items": items,
            "pagination": {
                "total": total,
                "limit": limit,
                "offset": offset,
                "has_more": offset + len(items) < total,
            },
        }

    def get_transaction(self, transaction_id: int) -> dict[str, Any]:
        transaction = self.tx_repo.get_by_id(transaction_id)
        if transaction is None:
            raise NotFoundError(
                "Không tìm thấy giao dịch.", code="TRANSACTION_NOT_FOUND"
            )
        return transaction

    def create_transaction(self, payload: TransactionCreate) -> dict[str, Any]:
        self._ensure_category_exists(payload.category_id)
        return self.tx_repo.create(
            amount=payload.amount,
            tx_type=payload.type,
            category_id=payload.category_id,
            tx_date=payload.date,
            note=payload.note,
        )

    def replace_transaction(
        self, transaction_id: int, payload: TransactionReplace
    ) -> dict[str, Any]:
        self._ensure_category_exists(payload.category_id)
        updated = self.tx_repo.update(
            transaction_id,
            {
                "amount": payload.amount,
                "type": payload.type,
                "category_id": payload.category_id,
                "date": payload.date,
                "note": payload.note,
            },
        )
        if updated is None:
            raise NotFoundError(
                "Không tìm thấy giao dịch.", code="TRANSACTION_NOT_FOUND"
            )
        return updated

    def update_transaction(
        self, transaction_id: int, payload: TransactionUpdate
    ) -> dict[str, Any]:
        values = payload.model_dump(exclude_unset=True)
        if "category_id" in values:
            self._ensure_category_exists(values["category_id"])
        updated = self.tx_repo.update(transaction_id, values)
        if updated is None:
            raise NotFoundError(
                "Không tìm thấy giao dịch.", code="TRANSACTION_NOT_FOUND"
            )
        return updated

    def delete_transaction(self, transaction_id: int) -> None:
        if not self.tx_repo.delete(transaction_id):
            raise NotFoundError(
                "Không tìm thấy giao dịch.", code="TRANSACTION_NOT_FOUND"
            )

    def get_summary(
        self,
        *,
        category_id: int | None = None,
        tx_type: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        q: str | None = None,
        group_by: str = "day",
    ) -> dict[str, Any]:
        validate_date_range(start_date, end_date)
        cleaned_q = q.strip() if q else None
        aggregates = self.tx_repo.get_summary_aggregates(
            category_id=category_id,
            tx_type=tx_type,
            start_date=start_date,
            end_date=end_date,
            q=cleaned_q or None,
            group_by=group_by,
        )
        income_total = aggregates["income_total"]
        expense_total = aggregates["expense_total"]
        expense_ratio = (
            round((expense_total / income_total) * 100, 1)
            if income_total > 0
            else None
        )
        by_category = (
            aggregates["income_by_category"]
            if tx_type == "income"
            else aggregates["expense_by_category"]
        )
        return {
            "income_total": income_total,
            "expense_total": expense_total,
            "balance": income_total - expense_total,
            "transaction_count": aggregates["transaction_count"],
            "expense_ratio": expense_ratio,
            "by_category": by_category,
            "expense_by_category": aggregates["expense_by_category"],
            "income_by_category": aggregates["income_by_category"],
            "timeline": aggregates["timeline"],
        }
