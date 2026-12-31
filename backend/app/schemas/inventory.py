from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class WarehouseCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    code: str | None = Field(default=None, max_length=50)
    address: str | None = None
    note: str | None = None
    active: bool = True


class WarehouseUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    code: str | None = Field(default=None, max_length=50)
    address: str | None = None
    note: str | None = None
    active: bool | None = None


class WarehouseResponse(BaseModel):
    id: int
    name: str
    code: str | None = None
    address: str | None = None
    note: str | None = None
    active: bool
    created_at: datetime | None = None
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}


class StockTransferItemCreate(BaseModel):
    product_id: int = Field(..., ge=1)
    quantity: float = Field(..., gt=0)
    unit_cost: float = Field(default=0, ge=0)
    batch_number: str | None = Field(default=None, max_length=100)
    expiry_date: datetime | None = None
    note: str | None = None


class StockTransferCreate(BaseModel):
    transfer_type: Literal["IN", "OUT"]
    warehouse_id: int | None = Field(default=None, ge=1)
    date: datetime | None = None
    reference_number: str | None = Field(default=None, max_length=100)
    note: str | None = None
    items: list[StockTransferItemCreate] = Field(..., min_length=1)


class StockTransferUpdate(BaseModel):
    warehouse_id: int | None = Field(default=None, ge=1)
    date: datetime | None = None
    reference_number: str | None = Field(default=None, max_length=100)
    note: str | None = None
    items: list[StockTransferItemCreate] | None = None


class InventorySettingsUpdate(BaseModel):
    auto_stock_in_from_purchases: bool
    auto_stock_out_from_sales: bool
    auto_stock_in_from_sale_returns: bool
    auto_stock_out_from_purchase_returns: bool
