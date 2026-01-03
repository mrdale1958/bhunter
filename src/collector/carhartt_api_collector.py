"""Carhartt API Collector - Fast, reliable price collection using Carhartt's JSON API.

This collector uses Carhartt's Oracle Commerce Cloud API instead of web scraping.
Benefits:
- 10x faster (no browser overhead)
- No bot detection issues
- More reliable (APIs change less than HTML)
- Cleaner data extraction

Note: Tracks minimum price across all color variants for a given style number.
"""

import logging
import time
from typing import Optional, List
from urllib.parse import quote

import requests

from src.collector.base_collector import ProductPrice

logger = logging.getLogger(__name__)


class CarharttAPICollector:
    """
    Collector for Carhartt using their JSON API.

    This collector tracks the minimum price across all variants (colors/sizes)
    for a given style number, which is perfect for deal hunting.
    """

    BASE_URL = "https://api-c4prd1.carhartt.com"
    SEARCH_ENDPOINT = "/ws/v2/carhartt/products/search"

    def __init__(
        self,
        user_agent: str,
        timeout: int = 30,
        max_retries: int = 3,
    ):
        """
        Initialize API collector.

        Args:
            user_agent: User agent string for requests
            timeout: Request timeout in seconds
            max_retries: Maximum retry attempts
        """
        self.retailer_name = "Carhartt"
        self.user_agent = user_agent
        self.timeout = timeout
        self.max_retries = max_retries

        # Session for connection pooling
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": user_agent,
            "Accept": "application/json",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Referer": "https://www.carhartt.com/",
            "Origin": "https://www.carhartt.com",
            "DNT": "1",
            "Connection": "keep-alive",
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-site",
        })

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.session.close()

    def collect(
        self,
        product_name: str,
        style_number: str,
        color: str,
        size: str,
        sleeve_length: str,
    ) -> Optional[ProductPrice]:
        """
        Collect minimum price for a style number.

        Note: This returns the MINIMUM price across all color/size variants.
        The color/size parameters are stored for reference but not used for filtering.

        Args:
            product_name: Product name (e.g., "Carhartt K87 Pocket Tee")
            style_number: Style number (e.g., "K87")
            color: Color (stored but not used for filtering)
            size: Size (stored but not used for filtering)
            sleeve_length: Sleeve length (stored but not used for filtering)

        Returns:
            ProductPrice with minimum price across all variants, or None if not found
        """
        for attempt in range(1, self.max_retries + 1):
            try:
                logger.info(f"Collecting {style_number} from {self.retailer_name} (attempt {attempt}/{self.max_retries})")

                # Search for product
                data = self._search_product(style_number)

                if not data:
                    logger.warning(f"No data returned for {style_number}")
                    return None

                # Extract price info
                price_data = self._extract_price_data(data, style_number)

                if not price_data:
                    logger.warning(f"Could not extract price data for {style_number}")
                    return None

                # Build product URL
                product_url = self._build_product_url(price_data.get("url_path", ""))

                return ProductPrice(
                    name=price_data["name"],
                    style_number=style_number,
                    color=f"Best Price (any color)",  # Indicate this is min across all colors
                    size=size,
                    sleeve_length=sleeve_length,
                    price=price_data["price"],
                    original_price=price_data.get("original_price"),
                    in_stock=price_data["in_stock"],
                    url=product_url,
                    retailer=self.retailer_name,
                )

            except requests.RequestException as e:
                logger.warning(f"Request error on attempt {attempt}: {e}")
                if attempt < self.max_retries:
                    self._wait_before_retry(attempt)
                else:
                    logger.error(f"Failed after {self.max_retries} attempts")
                    return None

            except Exception as e:
                logger.error(f"Unexpected error: {e}", exc_info=True)
                return None

        return None

    def collect_multiple(
        self,
        products: List[dict]
    ) -> List[ProductPrice]:
        """
        Collect prices for multiple products.

        Args:
            products: List of product dicts with keys: name, style_number, color, size, sleeve_length

        Returns:
            List of ProductPrice objects
        """
        results = []

        for i, product in enumerate(products):
            logger.info(f"Collecting product {i+1}/{len(products)}: {product['style_number']}")

            result = self.collect(
                product_name=product["name"],
                style_number=product["style_number"],
                color=product.get("color", ""),
                size=product.get("size", ""),
                sleeve_length=product.get("sleeve_length", ""),
            )

            if result:
                results.append(result)

            # Rate limiting - be nice to the API
            if i < len(products) - 1:
                time.sleep(1)  # 1 second between requests

        return results

    def _search_product(self, style_number: str) -> Optional[dict]:
        """
        Search for product by style number.

        Args:
            style_number: Product style number (e.g., "K87")

        Returns:
            API response data or None
        """
        params = {
            "defaultPageSizeConfigured": "1",
            "fields": "products(FULL,badges(FULL),priceRange(minPrice(FULL),maxPrice(FULL)),msrpRange(minPrice(FULL),maxPrice(FULL)))",
            "query": style_number,
            "pageSize": "12",
            "lang": "en",
            "curr": "USD",
            "countryIsoCode": "US",
        }

        url = f"{self.BASE_URL}{self.SEARCH_ENDPOINT}"

        logger.debug(f"Searching API: {url}")
        logger.debug(f"Query: {style_number}")

        response = self.session.get(url, params=params, timeout=self.timeout)
        response.raise_for_status()

        data = response.json()

        # Check if we got results
        if not data.get("products"):
            logger.warning(f"No products found for {style_number}")
            return None

        logger.debug(f"Found {len(data['products'])} product(s)")
        return data

    def _extract_price_data(self, data: dict, style_number: str) -> Optional[dict]:
        """
        Extract price information from API response.

        Args:
            data: API response data
            style_number: Style number we're looking for

        Returns:
            Dict with price data or None
        """
        products = data.get("products", [])

        if not products:
            return None

        # Find matching product (should be first one)
        product = None
        for p in products:
            if p.get("baseProduct") == style_number or p.get("manufacturerAID") == style_number:
                product = p
                break

        if not product:
            # Just use first product if no exact match
            product = products[0]
            logger.debug(f"Using first product: {product.get('name')}")

        # Extract price range
        price_range = product.get("priceRange", {})
        msrp_range = product.get("msrpRange", {})

        # Get minimum price (best current deal)
        min_price = price_range.get("minPrice", {}).get("value")

        if min_price is None:
            logger.warning("No price found in response")
            return None

        # Get MSRP (original price) for comparison
        msrp_min = msrp_range.get("minPrice", {}).get("value")

        # Check stock status
        stock = product.get("stock", {})
        stock_status = stock.get("stockLevelStatus", "outOfStock")
        in_stock = stock_status.lower() == "instock" and product.get("buyable", False)

        return {
            "name": product.get("name", "Unknown Product"),
            "price": float(min_price),
            "original_price": float(msrp_min) if msrp_min else None,
            "in_stock": in_stock,
            "url_path": product.get("url", ""),
            "color_count": product.get("colorsQuantity", 1),
        }

    def _build_product_url(self, url_path: str) -> str:
        """
        Build full product URL from path.

        Args:
            url_path: URL path from API response

        Returns:
            Full product URL
        """
        if not url_path:
            return "https://www.carhartt.com"

        if url_path.startswith("http"):
            return url_path

        # Remove leading slash if present
        path = url_path.lstrip("/")
        return f"https://www.carhartt.com/{path}"

    def _wait_before_retry(self, attempt: int):
        """
        Wait before retrying (exponential backoff).

        Args:
            attempt: Current attempt number
        """
        wait_time = min(2 ** attempt, 30)  # Cap at 30 seconds
        logger.info(f"Waiting {wait_time}s before retry...")
        time.sleep(wait_time)
