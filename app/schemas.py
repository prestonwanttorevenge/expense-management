from datetime import date as Date
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    description: str | None = Field(default=None, max_length=255)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("name must not be blank")
        return value


class CategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=50)
    description: str | None = Field(default=None, max_length=255)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip()
        if not value:
            raise ValueError("name must not be blank")
        return value

    @model_validator(mode="after")
    def require_a_change(self):
        if not self.model_fields_set:
            raise ValueError("at least one field must be provided")
        return self


class CategoryOut(BaseModel):
    id: int
    name: str
    description: str | None


class TransactionCreate(BaseModel):
    amount: int = Field(gt=0, description="Amount in Vietnamese dong (VND)")
    type: Literal["income", "expense"]
    category_id: int = Field(gt=0)
    date: Date
    note: str | None = Field(default=None, max_length=500)


class TransactionUpdate(BaseModel):
    amount: int | None = Field(default=None, gt=0)
    type: Literal["income", "expense"] | None = None
    category_id: int | None = Field(default=None, gt=0)
    date: Date | None = None
    note: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def require_a_change(self):
        if not self.model_fields_set:
            raise ValueError("at least one field must be provided")
        return self


class TransactionOut(BaseModel):
    id: int
    amount: int
    type: Literal["income", "expense"]
    category_id: int
    category_name: str
    date: Date
    note: str | None
    created_at: str


class CategoryTotal(BaseModel):
    category_id: int
    category_name: str
    amount: int


class SummaryOut(BaseModel):
    income_total: int
    expense_total: int
    balance: int
    by_category: list[CategoryTotal]
