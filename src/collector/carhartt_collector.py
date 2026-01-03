"""Carhartt.com price collector."""

import logging
from typing import Optional
from urllib.parse import quote

from playwright.sync_api import Page

from src.collector.base_collector import BaseCollector, ProductPrice

logger = logging.getLogger(__name__)


class CarharttCollector(BaseCollector):
    """Collector for Carhartt.com official website."""

    BASE_URL = "https://www.carhartt.com"
    SEARCH_URL = "https://www.carhartt.com/search"

    def __init__(self, user_agent: str, timeout: int = 30, max_retries: int = 3, headless: bool = True):
        """
        Initialize Carhartt collector.

        Args:
            user_agent: User agent string
            timeout: Page load timeout in seconds
            max_retries: Maximum number of retries
            headless: Run browser in headless mode
        """
        super().__init__(
            retailer_name="Carhartt",
            user_agent=user_agent,
            timeout=timeout,
            max_retries=max_retries,
            headless=headless,
        )

    def _collect_impl(
        self,
        product_name: str,
        style_number: str,
        color: str,
        size: str,
        sleeve_length: str,
    ) -> Optional[ProductPrice]:
        """
        Collect price from Carhartt.com.

        Strategy:
        1. Search for product by style number
        2. Find the matching product link
        3. Navigate to product page
        4. Select color, size, and sleeve length
        5. Extract price and availability

        Args:
            product_name: Product name
            style_number: Style number (e.g., K87)
            color: Color variant
            size: Size
            sleeve_length: Sleeve length

        Returns:
            ProductPrice if found, None otherwise
        """
        page = self._create_page()

        try:
            # Search for product
            product_url = self._search_product(page, style_number, color, sleeve_length)

            if not product_url:
                logger.warning(f"Product {style_number} not found in search results")
                return None

            # Navigate to product page
            logger.debug(f"Navigating to product page: {product_url}")
            page.goto(product_url, wait_until="networkidle")

            # Select variant (color, size, sleeve)
            if not self._select_variant(page, color, size, sleeve_length):
                logger.warning(f"Could not select variant: {color}, {size}, {sleeve_length}")
                return None

            # Extract price and availability
            price_data = self._extract_price_data(page)

            if not price_data:
                logger.warning("Could not extract price data")
                return None

            return ProductPrice(
                name=product_name,
                style_number=style_number,
                color=color,
                size=size,
                sleeve_length=sleeve_length,
                price=price_data["price"],
                original_price=price_data.get("original_price"),
                in_stock=price_data["in_stock"],
                url=page.url,
                retailer=self.retailer_name,
            )

        finally:
            page.close()

    def _search_product(self, page: Page, style_number: str, color: str, sleeve_length: str) -> Optional[str]:
        """
        Search for product and return product page URL.

        Args:
            page: Playwright page
            style_number: Style number to search for
            color: Color for filtering
            sleeve_length: Sleeve length for filtering

        Returns:
            Product URL if found, None otherwise
        """
        search_query = f"{style_number} {color}"
        if "long" in sleeve_length.lower():
            search_query += " long sleeve"
        elif "short" in sleeve_length.lower():
            search_query += " short sleeve"

        search_url = f"{self.SEARCH_URL}?q={quote(search_query)}"
        logger.debug(f"Searching: {search_url}")

        page.goto(search_url, wait_until="networkidle")

        # Wait for search results to load
        try:
            page.wait_for_selector(".product-tile, .product-card, [data-testid='product-tile']", timeout=5000)
        except:
            logger.warning("No product tiles found on search page")
            return None

        # Try multiple selectors for product links
        selectors = [
            f"a[href*='{style_number.lower()}']",
            f".product-tile a[href*='/p/{style_number.lower()}']",
            f".product-card a",
            "[data-testid='product-tile'] a",
        ]

        for selector in selectors:
            try:
                elements = page.query_selector_all(selector)
                for element in elements:
                    href = element.get_attribute("href")
                    if href and style_number.lower() in href.lower():
                        # Make absolute URL
                        if href.startswith("/"):
                            return f"{self.BASE_URL}{href}"
                        elif href.startswith("http"):
                            return href
            except Exception as e:
                logger.debug(f"Selector '{selector}' failed: {e}")
                continue

        return None

    def _select_variant(self, page: Page, color: str, size: str, sleeve_length: str) -> bool:
        """
        Select product variant (color, size, sleeve length).

        Args:
            page: Playwright page
            color: Color to select
            size: Size to select
            sleeve_length: Sleeve length to select

        Returns:
            True if variant selected successfully, False otherwise
        """
        try:
            # Wait for product details to load
            page.wait_for_load_state("networkidle")

            # Try to select color
            color_selected = self._select_option(page, color, [
                f"button[aria-label*='{color}' i]",
                f"[data-color*='{color}' i]",
                f"label:has-text('{color}')",
                f".color-swatch:has-text('{color}')",
            ])

            if color_selected:
                logger.debug(f"Selected color: {color}")
                page.wait_for_timeout(500)  # Wait for page to update

            # Try to select size
            size_selected = self._select_option(page, size, [
                f"button[aria-label*='Size {size}']",
                f"select[name*='size' i] option[value='{size}']",
                f"label:has-text('{size}')",
                f".size-selector:has-text('{size}')",
            ])

            if size_selected:
                logger.debug(f"Selected size: {size}")
                page.wait_for_timeout(500)

            # Some sites might not have separate sleeve selectors if it's in the product name
            # This is optional
            sleeve_keywords = "long" if "long" in sleeve_length.lower() else "short"
            self._select_option(page, sleeve_keywords, [
                f"button:has-text('{sleeve_keywords} sleeve')",
                f"select option:has-text('{sleeve_keywords}')",
            ])

            return True

        except Exception as e:
            logger.warning(f"Error selecting variant: {e}")
            return False

    def _select_option(self, page: Page, value: str, selectors: list) -> bool:
        """
        Try to select an option using multiple selectors.

        Args:
            page: Playwright page
            value: Value to select
            selectors: List of CSS selectors to try

        Returns:
            True if option selected, False otherwise
        """
        for selector in selectors:
            try:
                element = page.query_selector(selector)
                if element:
                    # Check if it's a select element
                    if element.evaluate("el => el.tagName") == "SELECT":
                        element.select_option(value)
                    else:
                        element.click()
                    return True
            except Exception as e:
                logger.debug(f"Selector '{selector}' failed: {e}")
                continue

        logger.debug(f"Could not select value '{value}' with any selector")
        return False

    def _extract_price_data(self, page: Page) -> Optional[dict]:
        """
        Extract price and availability from product page.

        Args:
            page: Playwright page

        Returns:
            Dictionary with price, original_price, in_stock, or None
        """
        try:
            # Try multiple selectors for price
            price_selectors = [
                ".product-price .price",
                "[data-testid='product-price']",
                ".price-sales",
                "span[itemprop='price']",
                ".product-detail__price",
                "meta[property='product:price:amount']",
            ]

            price = None
            for selector in price_selectors:
                try:
                    if selector.startswith("meta"):
                        element = page.query_selector(selector)
                        if element:
                            price_text = element.get_attribute("content")
                            price = self._parse_price(price_text)
                            if price:
                                break
                    else:
                        price_text = page.text_content(selector)
                        if price_text:
                            price = self._parse_price(price_text)
                            if price:
                                break
                except:
                    continue

            if not price:
                logger.warning("Could not find price on page")
                return None

            # Try to find original price (for sales)
            original_price = None
            original_price_selectors = [
                ".price-standard",
                ".price-original",
                "[data-testid='original-price']",
                "span.strikethrough",
                ".was-price",
            ]

            for selector in original_price_selectors:
                try:
                    original_text = page.text_content(selector)
                    if original_text:
                        original_price = self._parse_price(original_text)
                        if original_price and original_price > price:
                            break
                except:
                    continue

            # Check availability
            in_stock = True
            out_of_stock_indicators = [
                "out of stock",
                "sold out",
                "unavailable",
                "not available",
            ]

            page_text = page.text_content("body").lower()
            for indicator in out_of_stock_indicators:
                if indicator in page_text:
                    in_stock = False
                    break

            # Also check for "Add to Cart" button
            try:
                add_to_cart = page.query_selector("button[data-testid='add-to-cart'], button:has-text('Add to Cart')")
                if add_to_cart and add_to_cart.is_disabled():
                    in_stock = False
            except:
                pass

            return {
                "price": price,
                "original_price": original_price,
                "in_stock": in_stock,
            }

        except Exception as e:
            logger.error(f"Error extracting price data: {e}", exc_info=True)
            return None
