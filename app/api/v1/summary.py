from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Query

from app.api.deps import TransactionServiceDep
from app.schemas.summary import SummaryOut
from app.schemas.transaction import TransactionType

router = APIRouter(prefix="/summary", tags=["summary"])


@router.get("", response_model=SummaryOut, summary="Tổng hợp thu chi & phân bổ theo danh mục")
def get_summary(
    service: TransactionServiceDep,
    start_date: date | None = None,
    end_date: date | None = None,
    category_id: Annotated[int | None, Query(gt=0)] = None,
    type: TransactionType | None = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    group_by: Literal["day", "month"] = "day",
):
    return service.get_summary(
        start_date=start_date,
        end_date=end_date,
        category_id=category_id,
        tx_type=type,
        q=q,
        group_by=group_by,
    )
