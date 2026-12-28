from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

Currency = Literal["IRR", "IRT", "USD", "AED"]


class BusinessProfileBase(BaseModel):
    store_name: str = Field(..., max_length=200)
    currency: Currency = "IRT"
    fiscal_year: int = Field(default_factory=lambda: date.today().year, ge=1900, le=2200)
    phone: str | None = Field(default=None, max_length=50)
    email: str | None = Field(default=None, max_length=200)
    address: str | None = None
    tax_id: str | None = Field(default=None, max_length=100)
    invoice_footer: str | None = None


class BusinessProfileUpdate(BusinessProfileBase):
    # The store name is required on save. The response allows an empty name
    # so the GET endpoint can return defaults before the first save.
    store_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class BusinessProfileResponse(BusinessProfileBase):
    id: int
    # Never return the key itself, only whether one is saved.
    barcodenest_api_key_set: bool = False
    created_at: datetime | None = None
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}


class BarcodeIntegrationUpdate(BaseModel):
    barcodenest_api_key: str | None = Field(default=None, max_length=255)


class BarcodeIntegrationResponse(BaseModel):
    barcodenest_api_key_set: bool
