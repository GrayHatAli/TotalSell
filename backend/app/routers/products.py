from datetime import UTC, datetime
from decimal import Decimal
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import JSONResponse, Response
from sqlalchemy import String, cast, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.database import get_db
from app.models.business_profile import BusinessProfile
from app.models.category import Category
from app.models.inventory import InventoryLot, InventoryMovement
from app.models.product import Product
from app.models.purchase import PurchaseInvoice
from app.models.supplier import Supplier
from app.models.tag import Tag
from app.services.invoice import _next_number, _purchase_invoice_data, _round
from app.services.periods import PeriodLockedError, ensure_period_open
from app.services.reports import _d
from app.schemas.common import fail, ok
from app.schemas.product import ProductCreate, ProductResponse, ProductUpdate
from app.services.auth import audit_event, get_current_user
from app.services.barcode_lookup import lookup_barcode_online
from app.services.category_codes import next_product_sku
from app.services.excel import XLSX_MEDIA_TYPE, build_template, parse_active, parse_decimal, read_spreadsheet_rows
from app.services.inventory import serialize_lot
from app.services.price_history import record_price_history

router = APIRouter(prefix="/products", tags=["products"])


def _opening_supplier(db: Session) -> Supplier:
    """Find or create the supplier used by batches entered on the product form."""
    supplier = db.query(Supplier).filter(Supplier.name == "Opening Stock", Supplier.deleted_at.is_(None)).first()
    if supplier is None:
        supplier = Supplier(
            name="Opening Stock",
            notes="Auto-created for batches entered on the product form",
        )
        db.add(supplier)
        db.flush()
    return supplier


def _add_opening_batches(db: Session, product: Product, batches, user_id: int | None) -> None:
    """Create a purchase invoice (with FIFO lot, movement and journal) per batch.

    Each batch typed on the product form is a purchase dated at the batch's
    purchase date, so it appears in the purchases list and stock report.
    """
    if not batches:
        return
    now = datetime.now(UTC)
    supplier = _opening_supplier(db)
    for batch in batches:
        when = getattr(batch, "purchase_date", None) or now
        try:
            ensure_period_open(db, when)
        except PeriodLockedError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        qty = _round(Decimal(str(batch.quantity)))
        cost = _round(Decimal(str(batch.unit_cost or 0)))
        invoice = PurchaseInvoice(
            number=_next_number(db, "purchase"),
            date=when,
            supplier_id=supplier.id,
            payment_method="credit",
            payment_status="unpaid",
            discount_pct=Decimal("0"),
            tax_pct=Decimal("0"),
            shipping=Decimal("0"),
            notes="Batch entered on the product form",
            created_by=user_id,
        )
        db.add(invoice)
        db.flush()
        # Batch number is optional on the form; generate one when it is empty.
        batch_number = (batch.batch_number or "").strip() or f"AUTO-{invoice.number}"
        _purchase_invoice_data(
            db,
            invoice,
            [
                {
                    "product_id": product.id,
                    "quantity": qty,
                    "rate": cost,
                    "discount_pct": Decimal("0"),
                    "tax_pct": Decimal("0"),
                    "note": None,
                    "batch_number": batch_number,
                    "expiry_date": batch.expiry_date,
                }
            ],
            user_id,
        )
    # Opening batch cost becomes the product purchase cost when it was left empty.
    if product.cost_price is None:
        total_qty = sum((_round(Decimal(str(b.quantity))) for b in batches), Decimal("0"))
        total_value = sum(
            (_round(Decimal(str(b.quantity))) * _round(Decimal(str(b.unit_cost or 0))) for b in batches),
            Decimal("0"),
        )
        if total_qty > 0 and total_value > 0:
            product.cost_price = _round(total_value / total_qty)


def _to_response(product: Product) -> dict:
    base = {c.name: getattr(product, c.name) for c in Product.__table__.columns}
    data = ProductResponse(**base).model_dump(mode="json")
    data["category_name"] = product.category.name if product.category else None
    data["tags"] = [{"id": t.id, "name": t.name, "color": t.color} for t in getattr(product, "tags", [])]
    return data


@router.get("/barcode-lookup")
def barcode_lookup(code: str = Query(...), db: Session = Depends(get_db), _user=Depends(get_current_user)):
    product = db.query(Product).filter(
        ((Product.sku == code) | (Product.barcode == code)),
        Product.deleted_at.is_(None),
    ).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return ok({
        "id": product.id,
        "name": product.name,
        "sku": product.sku,
        "barcode": product.barcode,
        "sale_price": float(product.sale_price or 0),
        "cost_price": float(product.cost_price or 0),
        "unit": product.unit,
    })


@router.get("/barcode-lookup-online")
def barcode_lookup_online(code: str = Query(...), db: Session = Depends(get_db), _user=Depends(get_current_user)):
    """Local + online barcode lookup for the "add product" flow.

    Returns a 200 with `{found: false}` when no product is found anywhere, so
    the caller can show a friendly message instead of handling a 404.
    """
    local = db.query(Product).filter(
        ((Product.sku == code) | (Product.barcode == code)),
        Product.deleted_at.is_(None),
    ).first()
    if local:
        return ok({
            "found": True,
            "local": True,
            "source": "local",
            "product": {
                "id": local.id,
                "name": local.name,
                "sku": local.sku,
                "barcode": local.barcode,
                "sale_price": float(local.sale_price or 0),
                "cost_price": float(local.cost_price or 0),
                "unit": local.unit,
            },
        })

    profile = db.get(BusinessProfile, 1)
    api_key = (profile.barcodenest_api_key if profile else None) or None
    info = lookup_barcode_online(code, api_key) if api_key else lookup_barcode_online(code)
    if info:
        return ok({"found": True, "local": False, "product": info})
    return ok({"found": False, "local": False, "source": None, "product": None})


@router.get("")
def list_products(
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = Query(default=None),
    category_id: int | None = Query(default=None),
    product_type: str | None = Query(default=None),
    active: bool | None = Query(default=None),
    sort_by: str | None = Query(default="name"),
    sort_dir: str | None = Query(default="asc"),
):
    query = db.query(Product).options(joinedload(Product.category), selectinload(Product.tags)).filter(Product.deleted_at.is_(None))
    if search and search.strip():
        term = search.strip()
        like = f"%{term}%"
        conditions = [
            Product.name.ilike(like),
            Product.brand.ilike(like),
            Product.sku.ilike(like),
            Product.barcode.ilike(like),
            Product.unit.ilike(like),
            Product.category.has(Category.name.ilike(like)),
            Product.tags.any(Tag.name.ilike(like)),
        ]
        # Numeric search (prices / stock) on columns the user sees in the table.
        numeric = term.replace(",", "").replace("٬", "").replace(" ", "")
        if numeric.replace(".", "", 1).isdigit():
            like_plain = f"%{numeric}%"
            conditions.append(cast(Product.sale_price, String).like(like_plain))
            conditions.append(cast(Product.cost_price, String).like(like_plain))
        query = query.filter(or_(*conditions))
    if category_id is not None:
        query = query.filter(Product.category_id == category_id)
    if product_type is not None:
        query = query.filter(Product.product_type == product_type)
    if active is not None:
        query = query.filter(Product.active.is_(active))
    sort_col = Product.__table__.columns.get(sort_by or "name", Product.__table__.columns["name"])
    query = query.order_by(sort_col.desc() if sort_dir == "desc" else sort_col.asc())
    total = query.count()
    items = query.offset((page - 1) * page_size).limit(page_size).all()
    results = []
    for item in items:
        data = _to_response(item)
        results.append(data)
    return ok(results, meta={"page": page, "page_size": page_size, "total": total})


@router.post("")
def create_product(payload: ProductCreate, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    tag_ids = payload.tag_ids or []
    batches = payload.batches or []
    category = None
    if payload.category_id is not None:
        # SELECT ... FOR UPDATE so concurrent product creations for the same
        # category generate distinct serials (no-op on SQLite, row lock on
        # PostgreSQL). The SKU UNIQUE constraint is the final safety net.
        category = db.execute(
            select(Category).where(Category.id == payload.category_id).with_for_update()
        ).scalar_one_or_none()
        if category is None or category.deleted_at is not None:
            raise HTTPException(status_code=400, detail="Category not found")
    if payload.sku:
        exists = db.query(Product).filter(Product.sku == payload.sku, Product.deleted_at.is_(None)).first()
        if exists:
            raise HTTPException(status_code=400, detail="SKU already exists")
    product_data = payload.model_dump(exclude={"tag_ids", "batches"})
    if not product_data.get("sku") and category is not None:
        # Auto SKU from the category's hierarchical code, e.g. 1210-0001.
        product_data["sku"] = next_product_sku(db, category)
    product = Product(**product_data)
    if tag_ids:
        tags = db.query(Tag).filter(Tag.id.in_(tag_ids)).all()
        product.tags = tags
    db.add(product)
    db.flush()
    _add_opening_batches(db, product, batches, getattr(_user, "id", None))
    record_price_history(db, product.id, "purchase", product.cost_price, "PRODUCT_CREATE", effective_at=product.created_at)
    record_price_history(db, product.id, "sale", product.sale_price, "PRODUCT_CREATE", effective_at=product.created_at)
    db.commit()
    db.refresh(product)
    audit_event(db, "product_created", actor_user_id=getattr(_user, "id", None), details=f"product_id={product.id} sku={product.sku}")
    data = _to_response(product)
    return ok(data, meta={"id": product.id})


@router.get("/import-template")
def product_import_template(_user=Depends(get_current_user)):
    rows = [
        ["name", "sku", "barcode", "brand", "category", "product_type", "unit", "cost_price", "sale_price", "min_stock", "active"],
        ["Example product", "SKU-001", "1234567890123", "Acme", "Beverages", "physical", "pcs", 10, 15, 5, "yes"],
    ]
    return Response(
        content=build_template(rows),
        media_type=XLSX_MEDIA_TYPE,
        headers={"Content-Disposition": 'attachment; filename="products-template.xlsx"'},
    )


@router.post("/import")
def import_products(file: UploadFile = File(...), dry_run: bool = Query(default=False), db: Session = Depends(get_db), _user=Depends(get_current_user)):
    """Import products from an Excel file (see /products/import-template).

    The whole file is validated before anything is written: any invalid row
    rejects the import with per-row errors and writes nothing. Rows whose SKU
    already exists are reported as skipped. ``dry_run=true`` validates and
    counts without writing.
    """
    rows = read_spreadsheet_rows(file)
    header = [str(c or "").strip().lower() if c is not None else "" for c in rows[0]]
    columns: dict[str, int] = {}
    for key, names in {
        "name": ("name", "نام"),
        "sku": ("sku",),
        "barcode": ("barcode",),
        "brand": ("brand",),
        "category": ("category", "category_name", "دسته"),
        "product_type": ("product_type", "type"),
        "unit": ("unit",),
        "cost_price": ("cost_price", "cost"),
        "sale_price": ("sale_price", "price"),
        "min_stock": ("min_stock",),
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
        sku = cell(row, "sku")
        if sku and db.query(Product.id).filter(Product.sku == sku).first():
            skipped += 1
            continue
        category = None
        category_name = cell(row, "category")
        if category_name:
            category = db.query(Category).filter(Category.name == category_name, Category.deleted_at.is_(None)).first()
            if category is None:
                errors.append({"row": row_num, "reason": f'category "{category_name}" not found'})
                continue
        try:
            cost_price = parse_decimal(cell(row, "cost_price"), "cost_price")
            sale_price = parse_decimal(cell(row, "sale_price"), "sale_price")
            min_stock = parse_decimal(cell(row, "min_stock"), "min_stock")
        except ValueError as exc:
            errors.append({"row": row_num, "reason": str(exc)})
            continue
        product = Product(
            name=name,
            sku=sku or (next_product_sku(db, category) if category else None),
            barcode=cell(row, "barcode"),
            brand=cell(row, "brand"),
            category_id=category.id if category else None,
            product_type=cell(row, "product_type") or "physical",
            unit=cell(row, "unit"),
            cost_price=cost_price,
            sale_price=sale_price,
            min_stock=min_stock,
            active=parse_active(cell(row, "active")),
        )
        db.add(product)
        # Flush so auto-SKUs and duplicate checks see earlier rows in this file.
        db.flush()
        record_price_history(db, product.id, "purchase", product.cost_price, "PRODUCT_CREATE", effective_at=product.created_at)
        record_price_history(db, product.id, "sale", product.sale_price, "PRODUCT_CREATE", effective_at=product.created_at)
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
        audit_event(db, "products_imported", actor_user_id=getattr(_user, "id", None), details=f"created={created} skipped={skipped}")
    return ok(
        {"created": created, "skipped": skipped, "failed": 0},
        meta={"total_rows": len(rows) - 1, "dry_run": dry_run},
    )


@router.get("/{product_id}")
def get_product(product_id: int, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    product = db.get(Product, product_id, options=(joinedload(Product.category), joinedload(Product.tags)))
    if product is None or product.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Product not found")
    data = _to_response(product)
    return ok(data)


@router.get("/{product_id}/inventory")
def get_product_inventory(product_id: int, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    """Get product inventory details including stock levels and cost information"""
    product = db.get(Product, product_id)
    if product is None or product.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Product not found")
    
    movements = db.query(InventoryMovement).filter(InventoryMovement.product_id == product_id).all()
    # Lots are authoritative for on-hand quantity and value; IN/OUT movement
    # sums miss ADJ rows and restocked returns.
    lots = (
        db.query(InventoryLot)
        .filter(InventoryLot.product_id == product_id, InventoryLot.remaining_quantity > 0)
        .order_by(InventoryLot.created_at, InventoryLot.id)
        .all()
    )
    stock_on_hand = float(sum(_d(lot.remaining_quantity) for lot in lots))
    total_value = float(sum(_d(lot.remaining_quantity) * _d(lot.unit_cost) for lot in lots))
    
    return ok({
        "product": {
            "id": product.id,
            "name": product.name,
            "sku": product.sku,
            "barcode": product.barcode,
            "category": product.category.name if product.category else None,
            "product_type": product.product_type,
        },
        "stock_levels": {
            "on_hand": stock_on_hand,
            "in_transit": 0,  # Not tracked yet
        },
        "valuation": {
            "unit_cost": float(product.cost_price or 0),
            "total_value": total_value,
        },
        "cost_history": {
            "min_cost": float(min((_d(m.unit_cost) for m in movements), default=0)),
            "max_cost": float(max((_d(m.unit_cost) for m in movements), default=0)),
        },
        "lots": [serialize_lot(lot) for lot in lots],
        "movements": [
            {
                "id": m.id,
                "type": m.movement_type,
                "quantity": float(m.quantity),
                "unit_cost": float(m.unit_cost),
                "reference_type": m.reference_type,
                "reference_id": m.reference_id,
                "created_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m in movements
        ],
    })


@router.patch("/{product_id}")
def update_product(product_id: int, payload: ProductUpdate, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    product = db.get(Product, product_id)
    if product is None or product.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Product not found")
    data = payload.model_dump(exclude_unset=True)
    tag_ids = data.pop("tag_ids", None)
    batches = data.pop("batches", None)
    if "category_id" in data and data["category_id"] is not None:
        category = db.get(Category, data["category_id"])
        if category is None or category.deleted_at is not None:
            raise HTTPException(status_code=400, detail="Category not found")
    if "sku" in data and data["sku"]:
        exists = db.query(Product).filter(Product.sku == data["sku"], Product.id != product_id, Product.deleted_at.is_(None)).first()
        if exists:
            raise HTTPException(status_code=400, detail="SKU already exists")
    old_cost = product.cost_price
    old_sale = product.sale_price
    for key, value in data.items():
        setattr(product, key, value)
    if tag_ids is not None:
        tags = db.query(Tag).filter(Tag.id.in_(tag_ids)).all()
        product.tags = tags

    def _changed(old, new) -> bool:
        if new is None:
            return False
        return old is None or _d(old) != _d(new)

    if "cost_price" in data and _changed(old_cost, data["cost_price"]):
        record_price_history(db, product.id, "purchase", data["cost_price"], "PRODUCT_UPDATE")
    if "sale_price" in data and _changed(old_sale, data["sale_price"]):
        record_price_history(db, product.id, "sale", data["sale_price"], "PRODUCT_UPDATE")
    if batches:
        _add_opening_batches(db, product, batches, getattr(_user, "id", None))
    db.commit()
    db.refresh(product)
    audit_event(db, "product_updated", actor_user_id=getattr(_user, "id", None), details=f"product_id={product_id} fields={','.join(sorted(data))}")
    resp = _to_response(product)
    return ok(resp)


@router.delete("/{product_id}")
def delete_product(product_id: int, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    product = db.get(Product, product_id)
    if product is None or product.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Product not found")
    product.deleted_at = datetime.now(UTC)
    db.add(product)
    db.commit()
    audit_event(db, "product_deleted", actor_user_id=getattr(_user, "id", None), details=f"product_id={product_id} sku={product.sku}")
    return ok({"status": "deleted"})
