from datetime import datetime

from pydantic import BaseModel, Field


class SupplierBankAccountBase(BaseModel):
    name: str = Field(..., max_length=255)
    bank_name: str | None = Field(default=None, max_length=255)
    account_number: str | None = Field(default=None, max_length=50)
    iban: str | None = Field(default=None, max_length=34)
    card_number: str | None = Field(default=None, max_length=50)
    notes: str | None = None
    active: bool = True


class SupplierBankAccountCreate(SupplierBankAccountBase):
    supplier_id: int = Field(..., ge=1)


class SupplierBankAccountUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=255)
    bank_name: str | None = Field(default=None, max_length=255)
    account_number: str | None = Field(default=None, max_length=50)
    iban: str | None = Field(default=None, max_length=34)
    card_number: str | None = Field(default=None, max_length=50)
    notes: str | None = None
    active: bool | None = None


class SupplierBankAccountResponse(SupplierBankAccountBase):
    id: int
    supplier_id: int
    supplier_name: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
