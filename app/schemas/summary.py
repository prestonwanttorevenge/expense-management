from pydantic import BaseModel, Field


class CategoryBreakdown(BaseModel):
    category_id: int
    category_name: str
    amount: int = Field(ge=0)
    count: int = Field(ge=0)
    percentage: float = Field(ge=0.0)


class TimelinePoint(BaseModel):
    period: str
    income: int = Field(ge=0)
    expense: int = Field(ge=0)
    balance: int
    count: int = Field(ge=0)


class SummaryOut(BaseModel):
    income_total: int = Field(ge=0)
    expense_total: int = Field(ge=0)
    balance: int
    transaction_count: int = Field(ge=0)
    expense_ratio: float | None = None
    by_category: list[CategoryBreakdown]
    expense_by_category: list[CategoryBreakdown]
    income_by_category: list[CategoryBreakdown]
    timeline: list[TimelinePoint]
