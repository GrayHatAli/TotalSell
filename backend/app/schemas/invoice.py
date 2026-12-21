from datetime import datetime

from pydantic import BaseModel, Field


class LineItemBase(BaseModel):
    product_id: int | None = None
    quantity: float
    discount_pct: float = 0
    tax_pct: float = 0
    note: str | None = None


class PurchaseItemCreate(LineItemBase):
    unit_cost: float
    batch_number: str | None = Field(default=None, max_length=100)
    expiry_date: datetime | None = None


class PurchaseItemResponse(LineItemBase):
    id: int
    unit_cost: float
    line_total: float
    note: str | None = None
    batch_number: str | None = None
    expiry_date: datetime | None = None

    model_config = {"from_attributes": True}


class SaleItemCreate(LineItemBase):
    unit_price: float


class SaleItemLot(BaseModel):
    batch_number: str | None = None
    expiry_date: datetime | None = None


class SaleItemResponse(LineItemBase):
    id: int
    unit_price: float
    line_total: float
    unit_cost: float | None = None
    note: str | None = None
    lots: list[SaleItemLot] = Field(default_factory=list)

    model_config = {"from_attributes": True}
