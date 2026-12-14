from datetime import datetime

from pydantic import BaseModel, Field


class OpeningBalanceLine(BaseModel):
    account_id: int = Field(..., ge=1)
    debit: float = Field(default=0, ge=0)
    credit: float = Field(default=0, ge=0)


class OpeningBalanceCreate(BaseModel):
    year: int = Field(..., ge=2000, le=2100)
    date: datetime | None = None
    lines: list[OpeningBalanceLine] = Field(..., min_length=2)
