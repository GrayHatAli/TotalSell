from datetime import datetime

from pydantic import BaseModel, Field


class ProductBase(BaseModel):
    name: str = Field(..., max_length=255)
    brand: str | None = Field(default=None, max_length=120)
    sku: str | None = Field(default=None, max_length=100)
    barcode: str | None = Field(default=None, max_length=100)
    category_id: int | None = Field(default=None, ge=1)
    product_type: str = Field(default="physical", max_length=20)
    unit: str | None = Field(default=None, max_length=50)
    cost_price: float | None = Field(default=None, ge=0)
    sale_price: float | None = Field(default=None, ge=0)
    min_stock: float | None = Field(default=None, ge=0)
    custom_attributes: dict | None = None
    active: bool = True


class ProductBatchCreate(BaseModel):
    """A received batch entered on the product form (saved as a purchase)."""
    batch_number: str | None = Field(default=None, max_length=100)
    expiry_date: datetime | None = None
    purchase_date: datetime | None = None
    quantity: float = Field(..., gt=0)
    unit_cost: float = Field(default=0, ge=0)


class ProductCreate(ProductBase):
    tag_ids: list[int] = Field(default_factory=list)
    batches: list[ProductBatchCreate] = Field(default_factory=list)


class ProductUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=255)
    brand: str | None = Field(default=None, max_length=120)
    sku: str | None = Field(default=None, max_length=100)
    barcode: str | None = Field(default=None, max_length=100)
    category_id: int | None = Field(default=None, ge=1)
    product_type: str | None = Field(default=None, max_length=20)
    unit: str | None = Field(default=None, max_length=50)
    cost_price: float | None = Field(default=None, ge=0)
    sale_price: float | None = Field(default=None, ge=0)
    min_stock: float | None = Field(default=None, ge=0)
    custom_attributes: dict | None = None
    active: bool | None = None
    tag_ids: list[int] | None = None
    batches: list[ProductBatchCreate] | None = None


class ProductResponse(ProductBase):
    id: int
    category_name: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
