"""Database manager for handling all database operations."""

import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional, Dict, Any

from sqlalchemy import create_engine, func, desc
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.exc import SQLAlchemyError

from src.database.models import Base, Product, Price, Deal

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Manager for database operations."""

    def __init__(self, database_path: str):
        """
        Initialize database manager.

        Args:
            database_path: Path to SQLite database file
        """
        self.database_path = database_path
        self._ensure_directory_exists()

        # Create engine and session factory
        self.engine = create_engine(
            f"sqlite:///{database_path}",
            echo=False,  # Set to True for SQL debugging
        )
        self.Session = sessionmaker(bind=self.engine)

        logger.info(f"Database manager initialized: {database_path}")

    def _ensure_directory_exists(self) -> None:
        """Ensure the database directory exists."""
        db_path = Path(self.database_path)
        db_path.parent.mkdir(parents=True, exist_ok=True)

    def initialize_database(self) -> None:
        """Create all tables if they don't exist."""
        try:
            Base.metadata.create_all(self.engine)
            logger.info("Database tables created successfully")
        except SQLAlchemyError as e:
            logger.error(f"Failed to initialize database: {e}")
            raise

    def get_session(self) -> Session:
        """Get a new database session."""
        return self.Session()

    # Product operations
    def create_product(
        self,
        name: str,
        style_number: str,
        color: str,
        size: str,
        sleeve_length: str,
    ) -> Product:
        """
        Create a new product.

        Args:
            name: Product name
            style_number: Style number (e.g., K87)
            color: Color variant
            size: Size (e.g., L, XL)
            sleeve_length: Sleeve length (Short, Long)

        Returns:
            Created Product instance
        """
        session = self.get_session()
        try:
            product = Product(
                name=name,
                style_number=style_number,
                color=color,
                size=size,
                sleeve_length=sleeve_length,
            )
            session.add(product)
            session.commit()
            session.refresh(product)
            logger.info(f"Created product: {product.display_name}")
            return product
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Failed to create product: {e}")
            raise
        finally:
            session.close()

    def get_or_create_product(
        self,
        name: str,
        style_number: str,
        color: str,
        size: str,
        sleeve_length: str,
    ) -> Product:
        """
        Get existing product or create if it doesn't exist.

        Args:
            name: Product name
            style_number: Style number
            color: Color variant
            size: Size
            sleeve_length: Sleeve length

        Returns:
            Product instance
        """
        session = self.get_session()
        try:
            product = (
                session.query(Product)
                .filter_by(
                    style_number=style_number,
                    color=color,
                    size=size,
                    sleeve_length=sleeve_length,
                )
                .first()
            )

            if product:
                return product

            # Create new product
            product = Product(
                name=name,
                style_number=style_number,
                color=color,
                size=size,
                sleeve_length=sleeve_length,
            )
            session.add(product)
            session.commit()
            session.refresh(product)
            logger.info(f"Created new product: {product.display_name}")
            return product
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Failed to get or create product: {e}")
            raise
        finally:
            session.close()

    # Price operations
    def add_price(
        self,
        product_id: int,
        retailer: str,
        price: float,
        url: str,
        original_price: Optional[float] = None,
        in_stock: bool = True,
    ) -> Price:
        """
        Add a new price record.

        Args:
            product_id: Product ID
            retailer: Retailer name
            price: Current price
            url: Product URL
            original_price: Original price if on sale
            in_stock: Stock status

        Returns:
            Created Price instance
        """
        session = self.get_session()
        try:
            price_record = Price(
                product_id=product_id,
                retailer=retailer,
                price=price,
                original_price=original_price,
                in_stock=in_stock,
                url=url,
            )
            session.add(price_record)
            session.commit()
            session.refresh(price_record)
            logger.debug(f"Added price: ${price} for product {product_id} at {retailer}")
            return price_record
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Failed to add price: {e}")
            raise
        finally:
            session.close()

    def get_price_history(
        self,
        product_id: int,
        retailer: Optional[str] = None,
        days: Optional[int] = None,
    ) -> List[Price]:
        """
        Get price history for a product.

        Args:
            product_id: Product ID
            retailer: Filter by retailer (optional)
            days: Number of days to look back (optional)

        Returns:
            List of Price records ordered by timestamp descending
        """
        session = self.get_session()
        try:
            query = session.query(Price).filter_by(product_id=product_id)

            if retailer:
                query = query.filter_by(retailer=retailer)

            if days:
                cutoff_date = datetime.utcnow() - timedelta(days=days)
                query = query.filter(Price.timestamp >= cutoff_date)

            prices = query.order_by(desc(Price.timestamp)).all()
            return prices
        finally:
            session.close()

    def get_price_statistics(
        self, product_id: int, retailer: str, days: int = 30
    ) -> Dict[str, Any]:
        """
        Calculate price statistics for a product at a retailer.

        Args:
            product_id: Product ID
            retailer: Retailer name
            days: Number of days to analyze

        Returns:
            Dictionary with price statistics
        """
        prices = self.get_price_history(product_id, retailer, days)

        if not prices:
            return {
                "count": 0,
                "average": None,
                "min": None,
                "max": None,
                "current": None,
            }

        price_values = [p.price for p in prices]

        return {
            "count": len(prices),
            "average": sum(price_values) / len(price_values),
            "min": min(price_values),
            "max": max(price_values),
            "current": prices[0].price if prices else None,
            "min_date": min(prices, key=lambda p: p.price).timestamp if prices else None,
            "max_date": max(prices, key=lambda p: p.price).timestamp if prices else None,
        }

    # Deal operations
    def create_deal(
        self,
        product_id: int,
        retailer: str,
        price: float,
        analysis: str,
        quality_score: int,
    ) -> Deal:
        """
        Create a new deal record.

        Args:
            product_id: Product ID
            retailer: Retailer name
            price: Deal price
            analysis: LLM analysis text
            quality_score: Quality score (1-10)

        Returns:
            Created Deal instance
        """
        session = self.get_session()
        try:
            deal = Deal(
                product_id=product_id,
                retailer=retailer,
                price=price,
                analysis=analysis,
                quality_score=quality_score,
            )
            session.add(deal)
            session.commit()
            session.refresh(deal)
            logger.info(
                f"Created deal: score={quality_score} for product {product_id}"
            )
            return deal
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Failed to create deal: {e}")
            raise
        finally:
            session.close()

    def mark_deal_notified(self, deal_id: int) -> None:
        """
        Mark a deal as notified.

        Args:
            deal_id: Deal ID
        """
        session = self.get_session()
        try:
            deal = session.query(Deal).filter_by(id=deal_id).first()
            if deal:
                deal.notified = True
                session.commit()
                logger.debug(f"Marked deal {deal_id} as notified")
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Failed to mark deal as notified: {e}")
            raise
        finally:
            session.close()

    def get_recent_deal(
        self, product_id: int, retailer: str, hours: int = 24
    ) -> Optional[Deal]:
        """
        Check if there's a recent deal for the product/retailer.

        Args:
            product_id: Product ID
            retailer: Retailer name
            hours: Time window in hours

        Returns:
            Recent Deal if found, None otherwise
        """
        session = self.get_session()
        try:
            cutoff_time = datetime.utcnow() - timedelta(hours=hours)
            deal = (
                session.query(Deal)
                .filter_by(product_id=product_id, retailer=retailer)
                .filter(Deal.created_at >= cutoff_time)
                .order_by(desc(Deal.created_at))
                .first()
            )
            return deal
        finally:
            session.close()

    def cleanup_old_deals(self, days: int = 90) -> int:
        """
        Delete deals older than specified days.

        Args:
            days: Number of days to retain

        Returns:
            Number of deals deleted
        """
        session = self.get_session()
        try:
            cutoff_date = datetime.utcnow() - timedelta(days=days)
            count = (
                session.query(Deal)
                .filter(Deal.created_at < cutoff_date)
                .delete(synchronize_session=False)
            )
            session.commit()
            logger.info(f"Cleaned up {count} old deals (older than {days} days)")
            return count
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Failed to cleanup old deals: {e}")
            raise
        finally:
            session.close()

    # Utility methods
    def get_all_products(self) -> List[Product]:
        """Get all products in the database."""
        session = self.get_session()
        try:
            return session.query(Product).all()
        finally:
            session.close()

    def close(self) -> None:
        """Close the database connection."""
        self.engine.dispose()
        logger.info("Database connection closed")
