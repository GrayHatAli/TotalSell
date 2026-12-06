from datetime import UTC, datetime

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import JSONResponse, Response
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.customer import Customer
from app.models.payment import Payment
from app.models.sale import SaleInvoice
from app.services.reports import _d
from app.schemas.common import fail, ok
from app.schemas.customer import CustomerCreate, CustomerResponse, CustomerUpdate
from app.schemas.payment import PaymentResponse
from app.schemas.sale import SaleInvoiceResponse
from app.services.auth import audit_event, get_current_user
from app.services.excel import XLSX_MEDIA_TYPE, build_template, parse_active, parse_decimal, read_spreadsheet_rows

router = APIRouter(prefix="/customers", tags=["customers"])


def _invoice_dict(invoice: SaleInvoice) -> dict:
    base = {c.name: getattr(invoice, c.name) for c in SaleInvoice.__table__.columns}
    return SaleInvoiceResponse(**base).model_dump(mode="json")


@router.get("")
def list_customers(
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = Query(default=None),
    sort_by: str | None = Query(default="name"),
    sort_dir: str | None = Query(default="asc"),
):
    query = db.query(Customer).filter(Customer.deleted_at.is_(None))
    if search:
        like = f"%{search}%"
        query = query.filter(or_(Customer.name.ilike(like), Customer.phone.ilike(like), Customer.email.ilike(like)))
    sort_col = Customer.__table__.columns.get(sort_by or "name", Customer.__table__.columns["name"])
    query = query.order_by(sort_col.desc() if sort_dir == "desc" else sort_col.asc())
    total = query.count()
    items = query.offset((page - 1) * page_size).limit(page_size).all()
    return ok([CustomerResponse.model_validate(i).model_dump(mode="json") for i in items], meta={"page": page, "page_size": page_size, "total": total})


@router.post("")
def create_customer(payload: CustomerCreate, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    customer = Customer(**payload.model_dump())
    db.add(customer)
    db.commit()
    db.refresh(customer)
    audit_event(db, "customer_created", actor_user_id=getattr(_user, "id", None), details=f"customer_id={customer.id} name={customer.name}")
    return ok(CustomerResponse.model_validate(customer).model_dump(mode="json"), meta={"id": customer.id})


@router.get("/import-template")
def customer_import_template(_user=Depends(get_current_user)):
    rows = [
        ["name", "phone", "email", "national_id", "customer_group", "credit_limit", "address", "notes", "active"],
        ["Example customer", "+1 555 0100", "customer@example.com", "", "retail", 1000, "1 Main St", "", "yes"],
    ]
    return Response(
        content=build_template(rows),
        media_type=XLSX_MEDIA_TYPE,
        headers={"Content-Disposition": 'attachment; filename="customers-template.xlsx"'},
    )


@router.post("/import")
def import_customers(file: UploadFile = File(...), dry_run: bool = Query(default=False), db: Session = Depends(get_db), _user=Depends(get_current_user)):
    """Import customers from an Excel file (see /customers/import-template).

    The whole file is validated before anything is written: any invalid row
    rejects the import with per-row errors and writes nothing. Rows whose
    phone (or email, when there is no phone) already belongs to an active
    customer are reported as skipped. ``dry_run=true`` validates and counts
    without writing.
    """
    rows = read_spreadsheet_rows(file)
    header = [str(c or "").strip().lower() if c is not None else "" for c in rows[0]]
    columns: dict[str, int] = {}
    for key, names in {
        "name": ("name", "نام"),
        "phone": ("phone", "تلفن"),
        "email": ("email", "ایمیل"),
        "national_id": ("national_id", "national code"),
        "customer_group": ("customer_group", "group"),
        "credit_limit": ("credit_limit", "credit"),
        "address": ("address", "آدرس"),
        "notes": ("notes", "توضیحات"),
        "active": ("active", "فعال"),
    }.items():
        for i, h in enumerate(header):
            if h in names:
                columns[key] = i
                break
    if "name" not in columns:
        raise HTTPException(status_code=400, detail='Missing required column "name"')

    def cell(row: tuple, key: str) -> str | None:
        i = columns.get(key)
        if i is None or row[i] is None:
            return None
        return str(row[i]).strip() or None

    created, skipped, errors = 0, 0, []
    for row_num, row in enumerate(rows[1:], start=2):
        name = cell(row, "name")
        if not name:
            errors.append({"row": row_num, "reason": "name is required"})
            continue
        phone = cell(row, "phone")
        email = cell(row, "email")
        existing = None
        if phone:
            existing = db.query(Customer.id).filter(Customer.phone == phone, Customer.deleted_at.is_(None)).first()
        elif email:
            existing = db.query(Customer.id).filter(Customer.email == email, Customer.deleted_at.is_(None)).first()
        if existing:
            skipped += 1
            continue
        try:
            credit_limit = parse_decimal(cell(row, "credit_limit"), "credit_limit")
        except ValueError as exc:
            errors.append({"row": row_num, "reason": str(exc)})
            continue
        db.add(Customer(
            name=name,
            phone=phone,
            email=email,
            national_id=cell(row, "national_id"),
            customer_group=cell(row, "customer_group"),
            credit_limit=credit_limit,
            address=cell(row, "address"),
            notes=cell(row, "notes"),
            active=parse_active(cell(row, "active")),
        ))
        # Flush so duplicate checks see earlier rows in this file.
        db.flush()
        created += 1

    if errors:
        db.rollback()
        return JSONResponse(
            status_code=400,
            content=fail(
                code="import_rejected",
                message=f"{len(errors)} row(s) failed validation; nothing was imported",
                details={"errors": errors, "total_rows": len(rows) - 1},
            ),
        )
    if dry_run:
        db.rollback()
    else:
        db.commit()
        audit_event(db, "customers_imported", actor_user_id=getattr(_user, "id", None), details=f"created={created} skipped={skipped}")
    return ok(
        {"created": created, "skipped": skipped, "failed": 0},
        meta={"total_rows": len(rows) - 1, "dry_run": dry_run},
    )


@router.get("/{customer_id}")
def get_customer(customer_id: int, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    customer = db.get(Customer, customer_id)
    if customer is None or customer.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return ok(CustomerResponse.model_validate(customer).model_dump(mode="json"))


@router.get("/{customer_id}/statement")
def get_customer_statement(customer_id: int, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    """Get customer statement showing all invoices, payments, and outstanding balance"""
    customer = db.get(Customer, customer_id)
    if customer is None or customer.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Customer not found")
    
    # Get all sale invoices for this customer
    invoices = (db.query(SaleInvoice)
                .filter(SaleInvoice.customer_id == customer_id)
                .order_by(SaleInvoice.date.desc()).all())
    
    # Payments point at invoices (reference_id), not at the customer.
    invoice_ids = [invoice.id for invoice in invoices]
    payments = (db.query(Payment)
                .filter(Payment.reference_type == "SALE", Payment.reference_id.in_(invoice_ids))
                .order_by(Payment.date.desc()).all()) if invoice_ids else []
    
    # Calculate totals
    total_billed = sum(_d(inv.total) for inv in invoices)
    total_paid = sum(_d(p.amount) for p in payments)
    outstanding = float(total_billed - total_paid)
    
    return ok({
        "customer_id": customer.id,
        "name": customer.name,
        "phone": customer.phone,
        "email": customer.email,
        "total_billed": float(total_billed),
        "total_paid": float(total_paid),
        "outstanding_balance": outstanding,
        "invoice_count": len(invoices),
        "payment_count": len(payments),
        "invoices": [_invoice_dict(i) for i in invoices],
        "payments": [PaymentResponse.model_validate(p).model_dump(mode="json") for p in payments],
    })


@router.patch("/{customer_id}")
def update_customer(customer_id: int, payload: CustomerUpdate, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    customer = db.get(Customer, customer_id)
    if customer is None or customer.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Customer not found")
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(customer, key, value)
    db.commit()
    db.refresh(customer)
    audit_event(db, "customer_updated", actor_user_id=getattr(_user, "id", None), details=f"customer_id={customer.id} fields={','.join(sorted(data))}")
    return ok(CustomerResponse.model_validate(customer).model_dump(mode="json"))


@router.delete("/{customer_id}")
def delete_customer(customer_id: int, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    customer = db.get(Customer, customer_id)
    if customer is None or customer.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Customer not found")
    customer.deleted_at = datetime.now(UTC)
    db.add(customer)
    db.commit()
    audit_event(db, "customer_deleted", actor_user_id=getattr(_user, "id", None), details=f"customer_id={customer_id} name={customer.name}")
    return ok({"status": "deleted"})
