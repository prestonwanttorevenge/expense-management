from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Path, Query, Response, status

from app.api.deps import TransactionServiceDep
from app.core.config import API_V1_PREFIX
from app.schemas.transaction import (
    TransactionCreate,
    TransactionListOut,
    TransactionOut,
    TransactionReplace,
    TransactionType,
    TransactionUpdate,
)

router = APIRouter(prefix="/transactions", tags=["transactions"])

TransactionIdPath = Annotated[
    int, Path(ge=1, description="ID giao dịch (số nguyên dương)")
]


@router.get("", response_model=TransactionListOut, summary="Danh sách giao dịch có lọc & phân trang")
def list_transactions(
    service: TransactionServiceDep,
    category_id: Annotated[int | None, Query(gt=0)] = None,
    type: TransactionType | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    sort_by: Literal["date", "amount", "created_at"] = "date",
    order: Literal["asc", "desc"] = "desc",
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return service.list_transactions(
        category_id=category_id,
        tx_type=type,
        start_date=start_date,
        end_date=end_date,
        q=q,
        sort_by=sort_by,
        order=order,
        limit=limit,
        offset=offset,
    )


@router.post(
    "",
    response_model=TransactionOut,
    status_code=status.HTTP_201_CREATED,
    summary="Tạo giao dịch mới",
)
def create_transaction(
    payload: TransactionCreate,
    response: Response,
    service: TransactionServiceDep,
):
    created = service.create_transaction(payload)
    response.headers["Location"] = f"{API_V1_PREFIX}/transactions/{created['id']}"
    return created


@router.get("/{transaction_id}", response_model=TransactionOut, summary="Chi tiết giao dịch")
def get_transaction(
    transaction_id: TransactionIdPath,
    service: TransactionServiceDep,
):
    return service.get_transaction(transaction_id)


@router.put("/{transaction_id}", response_model=TransactionOut, summary="Thay thế toàn phần giao dịch")
def replace_transaction(
    transaction_id: TransactionIdPath,
    payload: TransactionReplace,
    service: TransactionServiceDep,
):
    return service.replace_transaction(transaction_id, payload)


@router.patch("/{transaction_id}", response_model=TransactionOut, summary="Cập nhật một phần giao dịch")
def update_transaction(
    transaction_id: TransactionIdPath,
    payload: TransactionUpdate,
    service: TransactionServiceDep,
):
    return service.update_transaction(transaction_id, payload)


@router.delete(
    "/{transaction_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Xóa giao dịch",
)
def delete_transaction(
    transaction_id: TransactionIdPath,
    service: TransactionServiceDep,
):
    service.delete_transaction(transaction_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
