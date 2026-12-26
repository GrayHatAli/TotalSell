from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.business_profile import BusinessProfile
from app.models.user import User
from app.schemas.business_profile import BusinessProfileResponse, BusinessProfileUpdate
from app.schemas.common import ok
from app.services.auth import audit_event, get_current_admin, get_current_user

router = APIRouter(prefix="/business-profile", tags=["business-profile"])


def _payload(profile: BusinessProfile) -> dict:
    return BusinessProfileResponse.model_validate(profile).model_dump(mode="json")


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
                fiscal_year=date.today().year,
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
