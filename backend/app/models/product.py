from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.category import Category
    from app.models.tag import Tag


class Product(TimestampMixin, Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    brand: Mapped[str | None] = mapped_column(String(120), nullable=True)
    sku: Mapped[str | None] = mapped_column(String(100), unique=True, nullable=True, index=True)
    barcode: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True)
    product_type: Mapped[str] = mapped_column(String(20), nullable=False, default="physical", index=True)
    unit: Mapped[str | None] = mapped_column(String(50), nullable=True)
    cost_price: Mapped[Decimal | None] = mapped_column(Numeric(15, 2), nullable=True)
    sale_price: Mapped[Decimal | None] = mapped_column(Numeric(15, 2), nullable=True, index=True)
    min_stock: Mapped[Decimal | None] = mapped_column(Numeric(15, 2), nullable=True)
    custom_attributes: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)

    category: Mapped["Category | None"] = relationship("Category")
    tags: Mapped[list["Tag"]] = relationship(secondary="product_tags", back_populates="products")


class ProductPriceHistory(TimestampMixin, Base):
    """One observed purchase or sale price for a product.

    Written when a product price is created or edited, and for every invoice
    line, so the price trend can be rebuilt for any date range.
    """
    __tablename__ = "product_price_history"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    price_type: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    price: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    source_type: Mapped[str] = mapped_column(String(50), nullable=False, default="MANUAL")
    source_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    effective_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
