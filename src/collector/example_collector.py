"""Example collector - Template for building new collectors.

This is a well-documented template showing best practices for creating collectors.
Copy this file and adapt it for your target retailer.
"""

import logging
from typing import Optional
from urllib.parse import quote

from playwright.sync_api import Page

from src.collector.base_collector import BaseCollector, ProductPrice

logger = logging.getLogger(__name__)


class ExampleCollector(BaseCollector):
    """
    Example collector template.

    Replace 'Example' with your retailer name throughout this file.

    HOW TO USE THIS TEMPLATE:
    1. Copy this file to <retailer>_collector.py
    2. Replace 'Example' with retailer name in class name
    3. Update BASE_URL and SEARCH_URL
    4. Update _search_product() to match their search
    5. Update selector lists to match their HTML
    6. Test with: python main.py --validate-selectors <url>
    """

    # Update these URLs for your target retailer
    BASE_URL = "https://www.example.com"
    SEARCH_URL = "https://www.example.com/search"

    def __init__(
        self,
        user_agent: str,
        timeout: int = 60,
        max_retries: int = 3,
        headless: bool = True,
    ):
        """Initialize collector."""
        super().__init__(
            retailer_name="Example",  # Change this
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
        Collect price from retailer.

        Implementation steps:
        1. Search for product
        2. Find product page URL
        3. Navigate to product page
        4. Select variant (color, size, etc.)
        5. Extract price and availability

        Args:
            product_name: Product name
            style_number: Style/SKU number
            color: Color variant
            size: Size
            sleeve_length: Sleeve length

        Returns:
            ProductPrice if found, None otherwise
        """
        page = self._create_page()

        try:
            # Step 1: Search for product
            product_url = self._search_product(page, style_number, color)

            if not product_url:
                logger.warning(f"Product {style_number} not found in search")
                return None

            # Step 2: Navigate to product page
            logger.debug(f"Navigating to: {product_url}")
            page.goto(product_url, wait_until="networkidle")

            # Step 3: Select variant
            if not self._select_variant(page, color, size, sleeve_length):
                logger.warning(f"Could not select variant")
                # Continue anyway - might still get price

            # Step 4: Extract price data
            price_data = self._extract_price_data(page)

            if not price_data:
                logger.warning("Could not extract price data")
                return None

            # Step 5: Return structured data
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

    def _search_product(
        self, page: Page, style_number: str, color: str
    ) -> Optional[str]:
        """
        Search for product and return URL.

        CUSTOMIZATION NEEDED:
        - Update search_url format
        - Update selectors for product links
        - Test with: python main.py --validate-selectors <search_url>

        Args:
            page: Playwright page
            style_number: Style number to search
            color: Color for filtering

        Returns:
            Product URL if found
        """
        # Build search query - customize this for your site
        search_query = f"{style_number} {color}"
        search_url = f"{self.SEARCH_URL}?q={quote(search_query)}"

        logger.debug(f"Searching: {search_url}")
        page.goto(search_url, wait_until="networkidle")

        # Wait for results - customize selector
        try:
            page.wait_for_selector(".product-tile, .product-card", timeout=5000)
        except:
            logger.debug("No product tiles found")
            return None

        # Try multiple selectors (most specific → least specific)
        # CUSTOMIZE THESE FOR YOUR SITE
        product_link_selectors = [
            # Try data attributes first (most stable)
            f"[data-product-id*='{style_number}'] a",
            # Try specific classes
            f".product-tile a[href*='{style_number.lower()}']",
            # Try general product links
            f".product-card a[href*='/p/']",
            # Last resort - any link with style number
            f"a[href*='{style_number.lower()}']",
        ]

        for selector in product_link_selectors:
            try:
                elements = page.query_selector_all(selector)
                for element in elements:
                    href = element.get_attribute("href")
                    if href:
                        # Make absolute URL
                        if href.startswith("/"):
                            return f"{self.BASE_URL}{href}"
                        elif href.startswith("http"):
                            return href
            except Exception as e:
                logger.debug(f"Selector '{selector}' failed: {e}")

        return None

    def _select_variant(
        self, page: Page, color: str, size: str, sleeve_length: str
    ) -> bool:
        """
        Select product variant.

        CUSTOMIZATION NEEDED:
        - Update selectors for color/size/sleeve options
        - Test each selector independently with validator

        Args:
            page: Playwright page
            color: Color to select
            size: Size to select
            sleeve_length: Sleeve length

        Returns:
            True if successful, False otherwise
        """
        try:
            page.wait_for_load_state("networkidle")

            # Select color - try multiple selector strategies
            color_selectors = [
                f"button[aria-label*='{color}' i]",
                f"[data-color='{color}' i]",
                f".color-swatch:has-text('{color}')",
            ]
            if self._select_option(page, color, color_selectors):
                logger.debug(f"Selected color: {color}")
                page.wait_for_timeout(500)

            # Select size
            size_selectors = [
                f"button[aria-label*='Size {size}']",
                f"select[name*='size'] option[value='{size}']",
                f".size-button:has-text('{size}')",
            ]
            if self._select_option(page, size, size_selectors):
                logger.debug(f"Selected size: {size}")
                page.wait_for_timeout(500)

            return True

        except Exception as e:
            logger.warning(f"Error selecting variant: {e}")
            return False

    def _select_option(self, page: Page, value: str, selectors: list) -> bool:
        """
        Try multiple selectors to select an option.

        Args:
            page: Playwright page
            value: Value to select
            selectors: List of selectors to try

        Returns:
            True if option selected
        """
        for selector in selectors:
            try:
                element = page.query_selector(selector)
                if element:
                    element.click()
                    return True
            except Exception as e:
                logger.debug(f"Selector '{selector}' failed: {e}")

        return False

    def _extract_price_data(self, page: Page) -> Optional[dict]:
        """
        Extract price and availability.

        CUSTOMIZATION NEEDED:
        - Test selectors with: python main.py --validate-selectors <product_url>
        - Use validator: test .price-container
        - Update selectors to match actual HTML

        Args:
            page: Playwright page

        Returns:
            Dict with price, original_price, in_stock
        """
        try:
            # Try multiple selectors for current price (priority order)
            price_selectors = [
                # Data attributes (most reliable)
                "[data-testid='product-price']",
                "meta[property='product:price:amount']",  # Open Graph
                # Specific classes
                ".product-price .current-price",
                ".price-container .final-price",
                # Generic
                "[class*='price' i] span",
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
                return None

            # Try to find original price (sale items)
            original_price_selectors = [
                ".price-was",
                ".original-price",
                "[data-testid='original-price']",
                ".strikethrough",
            ]

            original_price = None
            for selector in original_price_selectors:
                try:
                    text = page.text_content(selector)
                    if text:
                        original_price = self._parse_price(text)
                        if original_price and original_price > price:
                            break
                except:
                    continue

            # Check availability
            in_stock = True
            page_text = page.text_content("body").lower()
            out_of_stock_indicators = [
                "out of stock",
                "sold out",
                "unavailable",
                "not available",
            ]

            for indicator in out_of_stock_indicators:
                if indicator in page_text:
                    in_stock = False
                    break

            return {
                "price": price,
                "original_price": original_price,
                "in_stock": in_stock,
            }

        except Exception as e:
            logger.error(f"Error extracting price: {e}", exc_info=True)
            return None
