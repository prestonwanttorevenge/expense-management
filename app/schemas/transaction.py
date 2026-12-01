from datetime import date as Date
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.common import PaginationMeta, strip_optional_text

TransactionType = Literal["income", "expense"]


class TransactionCreate(BaseModel):
    amount: int = Field(gt=0, description="Amount in Vietnamese dong (VND)")
    type: TransactionType
    category_id: int = Field(gt=0)
    date: Date
    note: str | None = Field(default=None, max_length=500)

    @field_validator("note")
    @classmethod
    def normalize_note(cls, value: str | None) -> str | None:
        return strip_optional_text(value)


class TransactionReplace(TransactionCreate):
    pass


class TransactionUpdate(BaseModel):
    amount: int | None = Field(default=None, gt=0)
    type: TransactionType | None = None
    category_id: int | None = Field(default=None, gt=0)
    date: Date | None = None
    note: str | None = Field(default=None, max_length=500)

    @field_validator("note")
    @classmethod
    def normalize_note(cls, value: str | None) -> str | None:
        return strip_optional_text(value)

    @model_validator(mode="after")
    def validate_patch_payload(self):
        if not self.model_fields_set:
            raise ValueError("at least one field must be provided")
        for required_field in ("amount", "type", "category_id", "date"):
            if required_field in self.model_fields_set and getattr(self, required_field) is None:
                raise ValueError(f"{required_field} cannot be null")
        return self


class TransactionOut(BaseModel):
    id: int
    amount: int
    type: TransactionType
    category_id: int
    category_name: str
    date: Date
    note: str | None
    created_at: str
    updated_at: str


class TransactionListOut(BaseModel):
    items: list[TransactionOut]
    pagination: PaginationMeta
