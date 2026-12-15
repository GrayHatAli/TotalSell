"""Shared inventory response helpers."""

from app.models.inventory import InventoryLot


def serialize_lot(lot: InventoryLot) -> dict:
    return {
        "id": lot.id,
        "product_id": lot.product_id,
        "source_type": lot.source_type,
        "source_id": lot.source_id,
        "batch_number": lot.batch_number,
        "expiry_date": lot.expiry_date.isoformat() if lot.expiry_date else None,
        "received_quantity": float(lot.received_quantity),
        "remaining_quantity": float(lot.remaining_quantity),
        "unit_cost": float(lot.unit_cost),
    }
