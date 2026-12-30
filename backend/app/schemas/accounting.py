from datetime import date, datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints


class OpeningBalanceLine(BaseModel):
    account_id: int = Field(..., ge=1)
    debit: float = Field(default=0, ge=0)
    credit: float = Field(default=0, ge=0)


class OpeningBalanceCreate(BaseModel):
    fiscal_year_id: int | None = None
    # Kept for older clients that send a Gregorian year instead of a fiscal year.
    year: int | None = Field(default=None, ge=2000, le=2100)
    date: datetime | None = None
    lines: list[OpeningBalanceLine] = Field(..., min_length=2)


class FiscalYearCreate(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    start_date: date | None = None
    end_date: date | None = None
