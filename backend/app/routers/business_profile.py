from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.business_profile import BusinessProfile
from app.models.user import User
from app.schemas.business_profile import (
    BarcodeIntegrationResponse,
    BarcodeIntegrationUpdate,
    BusinessProfileResponse,
    BusinessProfileUpdate,
)
from app.schemas.inventory import InventorySettingsUpdate
from app.schemas.common import ok
from app.services.auth import audit_event, get_current_admin, get_current_user

router = APIRouter(prefix="/business-profile", tags=["business-profile"])


def _payload(profile: BusinessProfile) -> dict:
    data = BusinessProfileResponse.model_validate(profile).model_dump(mode="json")
    data["barcodenest_api_key_set"] = bool(profile.barcodenest_api_key)
    return data


def _get_profile(db: Session) -> BusinessProfile | None:
    return db.get(BusinessProfile, 1)


@router.get("")
def get_business_profile(db: Session = Depends(get_db), _user=Depends(get_current_user)):
    profile = _get_profile(db)
    if profile is None:
        # Return defaults before the first save so the form has a stable shape.
        return ok(
            BusinessProfileResponse(
                id=1,
                store_name="",
                currency="IRT",
            ).model_dump(mode="json")
        )
    return ok(_payload(profile))


@router.put("")
def save_business_profile(
    payload: BusinessProfileUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_admin),
):
    profile = _get_profile(db)
    data = payload.model_dump()
    # Store blank optional fields as NULL, but keep store_name trimmed.
    data["store_name"] = data["store_name"].strip()
    for key in ("phone", "email", "address", "tax_id", "invoice_footer"):
        value = data.get(key)
        if isinstance(value, str):
            data[key] = value.strip() or None
    if profile is None:
        profile = BusinessProfile(id=1, **data)
        db.add(profile)
    else:
        for key, value in data.items():
            setattr(profile, key, value)
    db.commit()
    db.refresh(profile)
    audit_event(
        db,
        "business_profile_updated",
        actor_user_id=user.id,
        details=f"store_name={profile.store_name} currency={profile.currency}",
    )
    return ok(_payload(profile))


@router.get("/integrations")
def get_integrations(db: Session = Depends(get_db), _user: User = Depends(get_current_admin)):
    profile = _get_profile(db)
    return ok(BarcodeIntegrationResponse(barcodenest_api_key_set=bool(profile and profile.barcodenest_api_key)).model_dump())


@router.put("/integrations")
def save_integrations(
    payload: BarcodeIntegrationUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_admin),
):
    profile = _get_profile(db)
    if profile is None:
        profile = BusinessProfile(
            id=1,
            store_name="",
            currency="IRT",
        )
        db.add(profile)
    if "barcodenest_api_key" in payload.model_fields_set:
        value = (payload.barcodenest_api_key or "").strip() or None
        profile.barcodenest_api_key = value
    db.commit()
    db.refresh(profile)
    audit_event(
        db,
        "barcode_integration_updated",
        actor_user_id=user.id,
        details=f"barcodenest_api_key_set={bool(profile.barcodenest_api_key)}",
    )
    return ok(BarcodeIntegrationResponse(barcodenest_api_key_set=bool(profile.barcodenest_api_key)).model_dump())


def _inventory_settings(profile: BusinessProfile | None) -> dict:
    if profile is None:
        return {
            "auto_stock_in_from_purchases": True,
            "auto_stock_out_from_sales": True,
            "auto_stock_in_from_sale_returns": True,
            "auto_stock_out_from_purchase_returns": True,
        }
    return {
        "auto_stock_in_from_purchases": bool(profile.auto_stock_in_from_purchases),
        "auto_stock_out_from_sales": bool(profile.auto_stock_out_from_sales),
        "auto_stock_in_from_sale_returns": bool(profile.auto_stock_in_from_sale_returns),
        "auto_stock_out_from_purchase_returns": bool(profile.auto_stock_out_from_purchase_returns),
    }


@router.get("/inventory-settings")
def get_inventory_settings(db: Session = Depends(get_db), _user: User = Depends(get_current_admin)):
    return ok(_inventory_settings(_get_profile(db)))


@router.put("/inventory-settings")
def save_inventory_settings(
    payload: InventorySettingsUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_admin),
):
    profile = _get_profile(db)
    if profile is None:
        profile = BusinessProfile(id=1, store_name="", currency="IRT")
        db.add(profile)
    profile.auto_stock_in_from_purchases = payload.auto_stock_in_from_purchases
    profile.auto_stock_out_from_sales = payload.auto_stock_out_from_sales
    profile.auto_stock_in_from_sale_returns = payload.auto_stock_in_from_sale_returns
    profile.auto_stock_out_from_purchase_returns = payload.auto_stock_out_from_purchase_returns
    db.commit()
    db.refresh(profile)
    audit_event(
        db,
        "inventory_settings_updated",
        actor_user_id=user.id,
        details=(
            f"auto_stock_in_from_purchases={profile.auto_stock_in_from_purchases} "
            f"auto_stock_out_from_sales={profile.auto_stock_out_from_sales} "
            f"auto_stock_in_from_sale_returns={profile.auto_stock_in_from_sale_returns} "
            f"auto_stock_out_from_purchase_returns={profile.auto_stock_out_from_purchase_returns}"
        ),
    )
    return ok(_inventory_settings(profile))
