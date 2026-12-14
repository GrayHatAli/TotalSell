from typing import Literal

from pydantic import BaseModel, Field

AccountType = Literal["ASSET", "LIABILITY", "EQUITY", "REVENUE", "EXPENSE"]


class AccountResponse(BaseModel):
    id: int
    code: str
    name: str
    account_type: str
    parent_id: int | None = None
    is_active: bool

    model_config = {"from_attributes": True}


class AccountCreate(BaseModel):
    code: str = Field(..., min_length=1, max_length=20)
    name: str = Field(..., min_length=1, max_length=255)
    account_type: AccountType
    parent_id: int | None = Field(default=None, ge=1)


class AccountUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    parent_id: int | None = Field(default=None, ge=1)
    is_active: bool | None = None
