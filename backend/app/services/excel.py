"""Shared helper for reading uploaded Excel files.

Encapsulates the openpyxl read_only quirk: worksheets stream cells lazily
from the workbook's underlying ZIP archive, so every row must be
materialized BEFORE wb.close(). All import endpoints go through this
helper so that bug class cannot reappear in one of them.
"""
from decimal import Decimal, InvalidOperation
from io import BytesIO
from typing import Any

from fastapi import HTTPException, UploadFile
from openpyxl import Workbook, load_workbook

ALLOWED_EXTS = (".xlsx", ".xlsm")
XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def read_spreadsheet_rows(file: UploadFile) -> list[tuple]:
    """Read all data rows (including the header) from an uploaded Excel file.

    Raises HTTPException(400) for a wrong file type, an unreadable file,
    a workbook without an active sheet, or an empty file.
    """
    filename = file.filename or ""
    if not filename.lower().endswith(ALLOWED_EXTS):
        raise HTTPException(status_code=400, detail="Only .xlsx and .xlsm files are supported")
    try:
        wb = load_workbook(BytesIO(file.file.read()), read_only=True, data_only=True)
    except Exception:
        raise HTTPException(status_code=400, detail="Could not read the Excel file")
    ws = wb.active
    if ws is None:
        wb.close()
        raise HTTPException(status_code=400, detail="Excel workbook has no active sheet")
    rows = list(ws.iter_rows(values_only=True))
    wb.close()
    if not rows:
        raise HTTPException(status_code=400, detail="Excel file is empty")
    return rows


def build_template(rows: list[list[Any]]) -> bytes:
    """Header plus example rows as an .xlsx body; pair with ``XLSX_MEDIA_TYPE``."""
    wb = Workbook()
    ws = wb.active
    for row in rows:
        ws.append(row)
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def parse_active(value: Any) -> bool:
    """Blank means active; accepts 1/0, true/false, yes/no and the Persian words."""
    if value is None or str(value).strip() == "":
        return True
    return str(value).strip().lower() in ("1", "true", "yes", "بله", "فعال")


def parse_decimal(value: Any, field: str) -> Decimal | None:
    """Optional non-negative number from a spreadsheet cell; raises ValueError."""
    if value is None or str(value).strip() == "":
        return None
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        raise ValueError(f"{field} must be a number") from None
    if number < 0:
        raise ValueError(f"{field} must be zero or greater")
    return number
