"""SQLAlchemy models for products, prices, and deals."""

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    Index,
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()


class Product(Base):
    """Product model representing a specific Carhartt product variant."""

    __tablename__ = "products"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(200), nullable=False)
    style_number = Column(String(50), nullable=False)
    color = Column(String(100), nullable=False)
    size = Column(String(20), nullable=False)
    sleeve_length = Column(String(20), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    # Relationships
    prices = relationship("Price", back_populates="product", cascade="all, delete-orphan")
    deals = relationship("Deal", back_populates="product", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return (
            f"<Product(id={self.id}, name='{self.name}', "
            f"color='{self.color}', size='{self.size}', sleeve='{self.sleeve_length}')>"
        )

    @property
    def display_name(self) -> str:
        """Return a human-readable product name."""
        return f"{self.name} - {self.color} - {self.size} - {self.sleeve_length}"


class Price(Base):
    """Price record for a product at a specific retailer and time."""

    __tablename__ = "prices"

    id = Column(Integer, primary_key=True, autoincrement=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    retailer = Column(String(100), nullable=False)
    price = Column(Float, nullable=False)
    original_price = Column(Float, nullable=True)
    in_stock = Column(Boolean, default=True, nullable=False)
    url = Column(Text, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    # Relationships
    product = relationship("Product", back_populates="prices")

    # Index for fast timestamp queries
    __table_args__ = (Index("idx_price_timestamp", "timestamp"),)

    def __repr__(self) -> str:
        return (
            f"<Price(id={self.id}, product_id={self.product_id}, "
            f"retailer='{self.retailer}', price=${self.price}, timestamp={self.timestamp})>"
        )

    @property
    def has_sale(self) -> bool:
        """Check if this price represents a sale."""
        return self.original_price is not None and self.original_price > self.price

    @property
    def discount_percent(self) -> Optional[float]:
        """Calculate discount percentage if on sale."""
        if not self.has_sale:
            return None
        return ((self.original_price - self.price) / self.original_price) * 100


class Deal(Base):
    """Deal analysis record with LLM evaluation."""

    __tablename__ = "deals"

    id = Column(Integer, primary_key=True, autoincrement=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    retailer = Column(String(100), nullable=False)
    price = Column(Float, nullable=False)
    analysis = Column(Text, nullable=False)
    quality_score = Column(Integer, nullable=False)
    notified = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    product = relationship("Product", back_populates="deals")

    def __repr__(self) -> str:
        return (
            f"<Deal(id={self.id}, product_id={self.product_id}, "
            f"retailer='{self.retailer}', score={self.quality_score}, "
            f"notified={self.notified})>"
        )

    @property
    def is_good_deal(self) -> bool:
        """Check if this is a good deal (score >= 7)."""
        return self.quality_score >= 7
