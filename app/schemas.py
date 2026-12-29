# app/schemas.py
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class MovementType(StrEnum):
    IN = "IN"
    OUT = "OUT"


# ---------- Products ----------


class ProductBase(BaseModel):
    sku: str = Field(min_length=1, max_length=30)
    name: str = Field(min_length=1, max_length=120)
    price: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    min_quantity: int = Field(default=5, ge=0)


class ProductCreate(ProductBase):
    # extra="forbid": se o cliente enviar "quantity", recebe 422 em vez de ser ignorado
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class ProductUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=120)
    price: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    min_quantity: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def reject_explicit_nulls(self):
        nulls = [f for f in self.model_fields_set if getattr(self, f) is None]
        if nulls:
            raise ValueError(f"fields cannot be null: {', '.join(nulls)}")
        return self


class ProductRead(ProductBase):
    id: int
    quantity: int
    created_at: datetime


# ---------- Inventory movements ----------


class MovementCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: int = Field(gt=0)
    type: MovementType
    quantity: int = Field(gt=0)


class MovementRead(BaseModel):
    id: int
    product_id: int
    type: MovementType
    quantity: int
    created_at: datetime


# ---------- Reports ----------


class LowInventoryRead(BaseModel):
    id: int
    sku: str
    name: str
    quantity: int
    min_quantity: int
