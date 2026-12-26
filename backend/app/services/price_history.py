from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.product import ProductPriceHistory


def record_price_history(
    db: Session,
    product_id: int | None,
    price_type: str,
    price: Decimal | float | None,
    source_type: str,
    source_id: int | None = None,
    effective_at: datetime | None = None,
) -> ProductPriceHistory | None:
    """Add one price observation. ``price_type`` is ``purchase`` or ``sale``."""
    if product_id is None or price is None:
        return None
    row = ProductPriceHistory(
        product_id=product_id,
        price_type=price_type,
        price=Decimal(str(price)),
        source_type=source_type,
        source_id=source_id,
        effective_at=effective_at or datetime.now(UTC),
    )
    db.add(row)
    return row
