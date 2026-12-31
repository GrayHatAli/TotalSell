from sqlalchemy import Boolean, Integer, String, Text, true
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin

class BusinessProfile(TimestampMixin, Base):
    """Store-level base information. A single row (id=1) holds the profile."""

    __tablename__ = "business_profile"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    store_name: Mapped[str] = mapped_column(String(200), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="IRT")
    # Stored as a Gregorian year. Persian users see the Solar Hijri form of it.
    fiscal_year: Mapped[int] = mapped_column(Integer, nullable=False, default=2026, server_default="2026")
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    email: Mapped[str | None] = mapped_column(String(200), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    tax_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    invoice_footer: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Optional BarcodeNest API key, editable by an admin in Settings.
    barcodenest_api_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # Separate switches for automatic warehouse entry/exit transfers from invoices.
    auto_stock_in_from_purchases: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
    auto_stock_out_from_sales: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
    auto_stock_in_from_sale_returns: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
    auto_stock_out_from_purchase_returns: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
