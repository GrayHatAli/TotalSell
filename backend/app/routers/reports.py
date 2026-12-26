import csv
import io
from datetime import UTC, datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.common import ok
from app.services.auth import get_current_user
from app.services.date_parse import parse_date, parse_date_or_400
from app.services.rate_limit import export_rate_limit
from app.services.reports import (
    get_aging_report,
    get_stock_movements_report,
    get_cash_flow_report,
    get_expiry_report,
    get_inventory_report,
    get_purchase_report,
    get_customer_history_report,
    get_sales_by_category_report,
    get_sales_report,
    get_tax_summary_report,
    get_product_price_history_report,
    get_product_stock_history_report,
)
from app.models.customer import Customer
from app.models.product import Product
from app.models.purchase import PurchaseInvoice
from app.models.sale import SaleInvoice

router = APIRouter(prefix="/reports", tags=["reports"])


def _slice(items: list, page: int, page_size: int) -> tuple[list, int]:
    """Return one page of a report collection and the full collection size."""
    start = (page - 1) * page_size
    return items[start:start + page_size], len(items)


def _report_meta(page: int, page_size: int, totals: dict[str, int]) -> dict:
    return {
        "page": page,
        "page_size": page_size,
        "total": sum(totals.values()),
        "collections": totals,
    }


@router.get("/sales")
def sales_report(db: Session = Depends(get_db), _user=Depends(get_current_user), from_date: str | None = None, to_date: str | None = None, page: int = Query(1, ge=1), page_size: int = Query(200, ge=1, le=200)):
    if not from_date or not to_date:
        raise HTTPException(status_code=400, detail="from_date and to_date are required")
    f = parse_date(from_date)
    t = parse_date(to_date, end_of_day=True)
    if f is None or t is None:
        raise HTTPException(status_code=400, detail="Invalid date format")
    data = get_sales_report(db, f, t)
    data["by_customer"], customers_total = _slice(data["by_customer"], page, page_size)
    data["by_product"], products_total = _slice(data["by_product"], page, page_size)
    return ok(data, meta=_report_meta(page, page_size, {"by_customer": customers_total, "by_product": products_total}))


@router.get("/purchases")
def purchase_report(db: Session = Depends(get_db), _user=Depends(get_current_user), from_date: str | None = None, to_date: str | None = None, page: int = Query(1, ge=1), page_size: int = Query(200, ge=1, le=200)):
    if not from_date or not to_date:
        raise HTTPException(status_code=400, detail="from_date and to_date are required")
    f = parse_date(from_date)
    t = parse_date(to_date, end_of_day=True)
    if f is None or t is None:
        raise HTTPException(status_code=400, detail="Invalid date format")
    data = get_purchase_report(db, f, t)
    data["by_supplier"], suppliers_total = _slice(data["by_supplier"], page, page_size)
    return ok(data, meta=_report_meta(page, page_size, {"by_supplier": suppliers_total}))


@router.get("/inventory")
def inventory_report(db: Session = Depends(get_db), _user=Depends(get_current_user), page: int = Query(1, ge=1), page_size: int = Query(200, ge=1, le=200)):
    data = get_inventory_report(db)
    data["items"], items_total = _slice(data["items"], page, page_size)
    return ok(data, meta=_report_meta(page, page_size, {"items": items_total}))


@router.get("/expiry")
def expiry_report(db: Session = Depends(get_db), _user=Depends(get_current_user), days: int = Query(30, ge=0, le=365), page: int = Query(1, ge=1), page_size: int = Query(200, ge=1, le=200)):
    data = get_expiry_report(db, days)
    data["items"], items_total = _slice(data["items"], page, page_size)
    return ok(data, meta=_report_meta(page, page_size, {"items": items_total}))


@router.get("/aging")
def aging_report(db: Session = Depends(get_db), _user=Depends(get_current_user), as_of: str | None = None, page: int = Query(1, ge=1), page_size: int = Query(200, ge=1, le=200)):
    data = get_aging_report(db, parse_date_or_400(as_of, end_of_day=True) or datetime.now(UTC))
    data["receivable"]["parties"], receivable_total = _slice(data["receivable"]["parties"], page, page_size)
    data["payable"]["parties"], payable_total = _slice(data["payable"]["parties"], page, page_size)
    return ok(data, meta=_report_meta(page, page_size, {"receivable.parties": receivable_total, "payable.parties": payable_total}))


@router.get("/cash-flow")
def cash_flow_report(db: Session = Depends(get_db), _user=Depends(get_current_user), from_date: str | None = None, to_date: str | None = None, page: int = Query(1, ge=1), page_size: int = Query(200, ge=1, le=200)):
    if not from_date or not to_date:
        raise HTTPException(status_code=400, detail="from_date and to_date are required")
    f = parse_date(from_date)
    t = parse_date(to_date, end_of_day=True)
    if f is None or t is None:
        raise HTTPException(status_code=400, detail="Invalid date format")
    data = get_cash_flow_report(db, f, t)
    data["accounts"], accounts_total = _slice(data["accounts"], page, page_size)
    data["by_source"], sources_total = _slice(data["by_source"], page, page_size)
    return ok(data, meta=_report_meta(page, page_size, {"accounts": accounts_total, "by_source": sources_total}))



@router.get("/customer-history")
def customer_history_report(customer_id: int | None = None, db: Session = Depends(get_db), _user=Depends(get_current_user), from_date: str | None = None, to_date: str | None = None, page: int = Query(1, ge=1), page_size: int = Query(200, ge=1, le=200)):
    if customer_id is None:
        raise HTTPException(status_code=400, detail="customer_id is required")
    if not from_date or not to_date:
        raise HTTPException(status_code=400, detail="from_date and to_date are required")
    f = parse_date(from_date)
    t = parse_date(to_date, end_of_day=True)
    if f is None or t is None:
        raise HTTPException(status_code=400, detail="Invalid date format")
    customer = db.get(Customer, customer_id)
    if customer is None or customer.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Customer not found")
    data = get_customer_history_report(db, customer, f, t)
    data["invoices"], invoices_total = _slice(data["invoices"], page, page_size)
    data["out_of_range_returns"], outside_total = _slice(data["out_of_range_returns"], page, page_size)
    return ok(data, meta=_report_meta(page, page_size, {"invoices": invoices_total, "out_of_range_returns": outside_total}))


@router.get("/sales-by-category")
def sales_by_category_report(db: Session = Depends(get_db), _user=Depends(get_current_user), from_date: str | None = None, to_date: str | None = None, page: int = Query(1, ge=1), page_size: int = Query(200, ge=1, le=200)):
    if not from_date or not to_date:
        raise HTTPException(status_code=400, detail="from_date and to_date are required")
    f = parse_date(from_date)
    t = parse_date(to_date, end_of_day=True)
    if f is None or t is None:
        raise HTTPException(status_code=400, detail="Invalid date format")
    data = get_sales_by_category_report(db, f, t)
    data["by_category"], categories_total = _slice(data["by_category"], page, page_size)
    return ok(data, meta=_report_meta(page, page_size, {"by_category": categories_total}))


@router.get("/tax-summary")
def tax_summary_report(db: Session = Depends(get_db), _user=Depends(get_current_user), from_date: str | None = None, to_date: str | None = None, page: int = Query(1, ge=1), page_size: int = Query(200, ge=1, le=200)):
    if not from_date or not to_date:
        raise HTTPException(status_code=400, detail="from_date and to_date are required")
    f = parse_date(from_date)
    t = parse_date(to_date, end_of_day=True)
    if f is None or t is None:
        raise HTTPException(status_code=400, detail="Invalid date format")
    data = get_tax_summary_report(db, f, t)
    data["accounts"], accounts_total = _slice(data["accounts"], page, page_size)
    return ok(data, meta=_report_meta(page, page_size, {"accounts": accounts_total}))


@router.get("/product-prices")
def product_price_history_report(db: Session = Depends(get_db), _user=Depends(get_current_user), product_id: int | None = None, from_date: str | None = None, to_date: str | None = None):
    if product_id is None:
        raise HTTPException(status_code=400, detail="product_id is required")
    f = parse_date_or_400(from_date) if from_date else None
    t = parse_date_or_400(to_date, end_of_day=True) if to_date else None
    product = db.get(Product, product_id)
    if product is None or product.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Product not found")
    return ok(get_product_price_history_report(db, product, f, t))


@router.get("/product-inventory-history")
def product_inventory_history_report(db: Session = Depends(get_db), _user=Depends(get_current_user), product_id: int | None = None, from_date: str | None = None, to_date: str | None = None):
    if product_id is None:
        raise HTTPException(status_code=400, detail="product_id is required")
    f = parse_date_or_400(from_date) if from_date else None
    t = parse_date_or_400(to_date, end_of_day=True) if to_date else None
    product = db.get(Product, product_id)
    if product is None or product.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Product not found")
    return ok(get_product_stock_history_report(db, product, f, t))


@router.get("/stock-movements")
def stock_movements_report(db: Session = Depends(get_db), _user=Depends(get_current_user), from_date: str | None = None, to_date: str | None = None, product_id: int | None = None, page: int = Query(1, ge=1), page_size: int = Query(200, ge=1, le=200)):
    if not from_date or not to_date:
        raise HTTPException(status_code=400, detail="from_date and to_date are required")
    f = parse_date_or_400(from_date)
    t = parse_date_or_400(to_date, end_of_day=True)
    data = get_stock_movements_report(db, f, t, product_id)
    data["movements"], movements_total = _slice(data["movements"], page, page_size)
    return ok(data, meta=_report_meta(page, page_size, {"movements": movements_total}))


@router.get("/invoices/{invoice_id}/pdf")
def invoice_pdf(invoice_id: int, db: Session = Depends(get_db), _user=Depends(export_rate_limit), type: str = Query(default="sale", pattern="^(sale|purchase)$"), locale: str = Query(default="en", pattern="^(en|fa)$")):
    from weasyprint import HTML
    from app.models.customer import Customer
    from app.models.supplier import Supplier
    from app.models.business_profile import BusinessProfile
    from app.services.invoice_pdf import render_invoice_html
    from app.services.payment import _settled_amount

    invoice: SaleInvoice | PurchaseInvoice
    party: Customer | Supplier | None = None
    if type == "sale":
        found = db.query(SaleInvoice).filter(SaleInvoice.id == invoice_id).first()
        if not found:
            raise HTTPException(status_code=404, detail="Invoice not found")
        invoice = found
        if invoice.customer_id:
            party = db.get(Customer, invoice.customer_id)
    else:
        found = db.query(PurchaseInvoice).filter(PurchaseInvoice.id == invoice_id).first()
        if not found:
            raise HTTPException(status_code=404, detail="Invoice not found")
        invoice = found
        if invoice.supplier_id:
            party = db.get(Supplier, invoice.supplier_id)

    paid = _settled_amount(db, "SALE" if type == "sale" else "PURCHASE", invoice.id)
    profile = db.get(BusinessProfile, 1)
    html = render_invoice_html(
        invoice, party, doc_type=type, paid=paid, locale=locale,
        store_name=profile.store_name if profile else None,
    )
    pdf = HTML(string=html).write_pdf()
    filename = f"{'purchase' if type == 'purchase' else 'sale'}-invoice-{invoice.number}.pdf"
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _report_table(
    report_type: str, db: Session, from_date: str | None, to_date: str | None
) -> tuple[list[str], list[list]]:
    """Header and rows shared by the Excel and CSV exports."""
    if report_type in ("sales", "purchases"):
        f = parse_date(from_date)
        t = parse_date(to_date, end_of_day=True)
        if not f or not t:
            raise HTTPException(status_code=400, detail="from_date and to_date are required")
        if report_type == "sales":
            data = get_sales_report(db, f, t)
            return ["Product", "Total", "Quantity"], [
                [row["name"], row["total"], row["quantity"]] for row in data["by_product"]
            ]
        data = get_purchase_report(db, f, t)
        return ["Supplier", "Total", "Count"], [
            [row["name"], row["total"], row["count"]] for row in data["by_supplier"]
        ]
    if report_type == "inventory":
        data = get_inventory_report(db)
        return ["Product", "SKU", "Stock", "Min Stock", "Low Stock"], [
            [row["name"], row["sku"], row["stock"], row["min_stock"], "Yes" if row["low_stock"] else "No"]
            for row in data["items"]
        ]
    raise HTTPException(status_code=400, detail="Invalid report type")


@router.get("/{report_type}/excel")
def report_excel(report_type: str, db: Session = Depends(get_db), _user=Depends(export_rate_limit), from_date: str | None = None, to_date: str | None = None):
    from openpyxl import Workbook
    from io import BytesIO

    header, rows = _report_table(report_type, db, from_date, to_date)
    wb = Workbook()
    ws = wb.active if wb.active is not None else wb.create_sheet()
    ws.title = report_type.capitalize()
    ws.append(header)
    for row in rows:
        ws.append(row)

    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return Response(
        content=buf.read(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{report_type}-report.xlsx"'},
    )


@router.get("/{report_type}/csv")
def report_csv(report_type: str, db: Session = Depends(get_db), _user=Depends(export_rate_limit), from_date: str | None = None, to_date: str | None = None):
    header, rows = _report_table(report_type, db, from_date, to_date)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(header)
    writer.writerows(rows)
    # BOM so Excel opens Persian text as UTF-8 instead of mojibake.
    return Response(
        content="\ufeff" + buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{report_type}-report.csv"'},
    )
