"""Base collector class for price scraping."""

import logging
import time
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

from playwright.sync_api import sync_playwright, Browser, Page, TimeoutError as PlaywrightTimeoutError

logger = logging.getLogger(__name__)


@dataclass
class ProductPrice:
    """Data class for product price information."""

    name: str
    style_number: str
    color: str
    size: str
    sleeve_length: str
    price: float
    original_price: Optional[float]
    in_stock: bool
    url: str
    retailer: str


class BaseCollector(ABC):
    """Abstract base class for price collectors."""

    def __init__(
        self,
        retailer_name: str,
        user_agent: str,
        timeout: int = 30,
        max_retries: int = 3,
        headless: bool = True,
    ):
        """
        Initialize collector.

        Args:
            retailer_name: Name of the retailer
            user_agent: User agent string
            timeout: Page load timeout in seconds
            max_retries: Maximum number of retries on failure
            headless: Run browser in headless mode
        """
        self.retailer_name = retailer_name
        self.user_agent = user_agent
        self.timeout = timeout * 1000  # Convert to milliseconds
        self.max_retries = max_retries
        self.headless = headless
        self.playwright = None
        self.browser: Optional[Browser] = None

    def __enter__(self):
        """Context manager entry."""
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(headless=self.headless)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        if self.browser:
            self.browser.close()
        if self.playwright:
            self.playwright.stop()

    def _create_page(self) -> Page:
        """Create a new browser page with configured settings."""
        if not self.browser:
            raise RuntimeError("Browser not initialized. Use collector as context manager.")

        page = self.browser.new_page(user_agent=self.user_agent)
        page.set_default_timeout(self.timeout)
        return page

    def collect(
        self,
        product_name: str,
        style_number: str,
        color: str,
        size: str,
        sleeve_length: str,
    ) -> Optional[ProductPrice]:
        """
        Collect price for a specific product variant.

        Args:
            product_name: Product name
            style_number: Style number
            color: Color variant
            size: Size
            sleeve_length: Sleeve length

        Returns:
            ProductPrice if found, None if not available or error
        """
        for attempt in range(1, self.max_retries + 1):
            try:
                logger.info(
                    f"[{self.retailer_name}] Collecting price for {product_name} "
                    f"({color}, {size}, {sleeve_length}) - Attempt {attempt}/{self.max_retries}"
                )

                result = self._collect_impl(
                    product_name, style_number, color, size, sleeve_length
                )

                if result:
                    logger.info(
                        f"[{self.retailer_name}] Found: ${result.price} "
                        f"(in stock: {result.in_stock})"
                    )
                else:
                    logger.warning(
                        f"[{self.retailer_name}] Product not found or unavailable"
                    )

                return result

            except PlaywrightTimeoutError as e:
                logger.warning(
                    f"[{self.retailer_name}] Timeout on attempt {attempt}: {e}"
                )
                if attempt < self.max_retries:
                    self._wait_before_retry(attempt)
                else:
                    logger.error(f"[{self.retailer_name}] Max retries exceeded")
                    return None

            except Exception as e:
                logger.error(
                    f"[{self.retailer_name}] Error on attempt {attempt}: {e}",
                    exc_info=True,
                )
                if attempt < self.max_retries:
                    self._wait_before_retry(attempt)
                else:
                    logger.error(f"[{self.retailer_name}] Max retries exceeded")
                    return None

        return None

    @abstractmethod
    def _collect_impl(
        self,
        product_name: str,
        style_number: str,
        color: str,
        size: str,
        sleeve_length: str,
    ) -> Optional[ProductPrice]:
        """
        Implementation-specific price collection logic.

        Must be implemented by subclasses.

        Args:
            product_name: Product name
            style_number: Style number
            color: Color variant
            size: Size
            sleeve_length: Sleeve length

        Returns:
            ProductPrice if found, None otherwise
        """
        pass

    def _wait_before_retry(self, attempt: int) -> None:
        """
        Wait before retrying with exponential backoff.

        Args:
            attempt: Current attempt number
        """
        wait_time = min(2 ** attempt, 30)  # Cap at 30 seconds
        logger.info(f"Waiting {wait_time}s before retry...")
        time.sleep(wait_time)

    def _parse_price(self, price_text: str) -> Optional[float]:
        """
        Parse price from text.

        Args:
            price_text: Price text (e.g., "$19.99", "19.99")

        Returns:
            Price as float, or None if parsing fails
        """
        try:
            # Remove currency symbols, commas, and whitespace
            clean_price = price_text.replace("$", "").replace(",", "").strip()
            return float(clean_price)
        except (ValueError, AttributeError) as e:
            logger.warning(f"Failed to parse price '{price_text}': {e}")
            return None

    def collect_multiple(
        self, product_variants: List[Dict[str, str]]
    ) -> List[ProductPrice]:
        """
        Collect prices for multiple product variants.

        Args:
            product_variants: List of product variant dictionaries

        Returns:
            List of ProductPrice objects (excluding None results)
        """
        results = []

        for variant in product_variants:
            price = self.collect(
                product_name=variant["name"],
                style_number=variant["style_number"],
                color=variant["color"],
                size=variant["size"],
                sleeve_length=variant["sleeve_length"],
            )

            if price:
                results.append(price)

            # Small delay between requests
            time.sleep(2)

        logger.info(
            f"[{self.retailer_name}] Collected {len(results)}/{len(product_variants)} prices"
        )
        return results
