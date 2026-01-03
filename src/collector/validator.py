"""Collector validator - interactive selector testing tool."""

import logging
from typing import List, Optional

from playwright.sync_api import sync_playwright, Page

logger = logging.getLogger(__name__)


class CollectorValidator:
    """Interactive tool for testing and validating collector selectors."""

    def __init__(self, url: str, headless: bool = False):
        """
        Initialize validator.

        Args:
            url: URL to test against
            headless: Run browser in headless mode
        """
        self.url = url
        self.headless = headless
        self.playwright = None
        self.browser = None
        self.page: Optional[Page] = None

    def __enter__(self):
        """Context manager entry."""
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(headless=self.headless)
        self.page = self.browser.new_page()

        # Set a reasonable timeout
        self.page.set_default_timeout(30000)  # 30 seconds

        # Use 'domcontentloaded' instead of 'networkidle' for faster/more reliable loading
        try:
            self.page.goto(self.url, wait_until="domcontentloaded", timeout=30000)
        except Exception as e:
            print(f"Warning: Page load timeout, but continuing anyway: {e}")
            # Page might be partially loaded but usable

        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        if self.browser:
            self.browser.close()
        if self.playwright:
            self.playwright.stop()

    def test_selector(self, selector: str, method: str = "query_selector") -> dict:
        """
        Test a CSS selector and return results.

        Args:
            selector: CSS selector to test
            method: 'query_selector', 'query_selector_all', or 'text_content'

        Returns:
            Dictionary with results
        """
        if not self.page:
            return {"error": "Page not initialized"}

        try:
            if method == "query_selector":
                element = self.page.query_selector(selector)
                if element:
                    return {
                        "found": True,
                        "count": 1,
                        "text": element.text_content()[:200] if element.text_content() else "",
                        "html": element.inner_html()[:200],
                        "tag": element.evaluate("el => el.tagName"),
                    }
                else:
                    return {"found": False, "count": 0}

            elif method == "query_selector_all":
                elements = self.page.query_selector_all(selector)
                return {
                    "found": len(elements) > 0,
                    "count": len(elements),
                    "samples": [
                        {
                            "text": el.text_content()[:100] if el.text_content() else "",
                            "tag": el.evaluate("el => el.tagName"),
                        }
                        for el in elements[:5]  # First 5 samples
                    ],
                }

            elif method == "text_content":
                text = self.page.text_content(selector)
                return {
                    "found": text is not None,
                    "text": text[:500] if text else "",
                }

        except Exception as e:
            return {"error": str(e)}

    def find_potential_selectors(self, keyword: str) -> List[str]:
        """
        Find potential selectors containing a keyword.

        Args:
            keyword: Keyword to search for (e.g., 'price', 'product')

        Returns:
            List of potential selectors
        """
        if not self.page:
            return []

        selectors = []

        # Search by class name
        try:
            elements = self.page.query_selector_all(f"[class*='{keyword}' i]")
            for el in elements[:10]:
                class_name = el.get_attribute("class")
                if class_name:
                    selectors.append(f".{class_name.split()[0]}")
        except:
            pass

        # Search by data attributes
        try:
            elements = self.page.query_selector_all(f"[data-*='{keyword}' i]")
            for el in elements[:10]:
                attrs = el.evaluate("el => Array.from(el.attributes).map(a => a.name)")
                for attr in attrs:
                    if keyword.lower() in attr.lower():
                        selectors.append(f"[{attr}]")
        except:
            pass

        # Search by id
        try:
            elements = self.page.query_selector_all(f"[id*='{keyword}' i]")
            for el in elements[:10]:
                id_val = el.get_attribute("id")
                if id_val:
                    selectors.append(f"#{id_val}")
        except:
            pass

        return list(set(selectors))  # Remove duplicates

    def get_page_info(self) -> dict:
        """Get basic information about the current page."""
        if not self.page:
            return {}

        return {
            "url": self.page.url,
            "title": self.page.title(),
            "has_products": len(self.page.query_selector_all("[class*='product' i]")) > 0,
            "has_prices": len(self.page.query_selector_all("[class*='price' i]")) > 0,
        }

    def interactive_test(self):
        """Run interactive selector testing."""
        if not self.page:
            print("Error: Page not initialized")
            return

        print("\n" + "=" * 80)
        print("COLLECTOR VALIDATOR - Interactive Mode")
        print("=" * 80)

        # Try to get page info, handle destroyed context
        try:
            url = self.page.url
            title = self.page.title()
            print(f"\nPage: {url}")
            print(f"Title: {title}\n")

            # Page info
            info = self.get_page_info()
            print(f"Products found: {info.get('has_products', False)}")
            print(f"Prices found: {info.get('has_prices', False)}\n")
        except Exception as e:
            print(f"\n⚠️  Warning: Page failed to load properly: {e}")
            print("You can still try testing selectors, but results may be limited.\n")

        print("Commands:")
        print("  test <selector>       - Test a CSS selector")
        print("  find <keyword>        - Find selectors containing keyword")
        print("  all <selector>        - Find all elements matching selector")
        print("  text <selector>       - Get text content of selector")
        print("  screenshot <filename> - Take a screenshot")
        print("  quit                  - Exit")
        print()

        while True:
            try:
                cmd = input("validator> ").strip()

                if not cmd:
                    continue

                if cmd == "quit":
                    break

                parts = cmd.split(maxsplit=1)
                action = parts[0]

                if action == "test" and len(parts) == 2:
                    result = self.test_selector(parts[1], "query_selector")
                    self._print_result(result)

                elif action == "all" and len(parts) == 2:
                    result = self.test_selector(parts[1], "query_selector_all")
                    self._print_result(result)

                elif action == "text" and len(parts) == 2:
                    result = self.test_selector(parts[1], "text_content")
                    self._print_result(result)

                elif action == "find" and len(parts) == 2:
                    selectors = self.find_potential_selectors(parts[1])
                    if selectors:
                        print(f"\nFound {len(selectors)} potential selectors:")
                        for sel in selectors[:20]:
                            print(f"  {sel}")
                    else:
                        print("No selectors found")

                elif action == "screenshot" and len(parts) == 2:
                    self.page.screenshot(path=parts[1])
                    print(f"Screenshot saved to {parts[1]}")

                else:
                    print("Unknown command. Type 'quit' to exit.")

            except KeyboardInterrupt:
                print("\nExiting...")
                break
            except Exception as e:
                print(f"Error: {e}")

    def _print_result(self, result: dict):
        """Print test result in a readable format."""
        if "error" in result:
            print(f"❌ Error: {result['error']}")
        elif not result.get("found", False):
            print("❌ No elements found")
        else:
            print(f"✓ Found: {result.get('count', 1)} element(s)")
            if "text" in result:
                print(f"  Text: {result['text']}")
            if "html" in result:
                print(f"  HTML: {result['html']}")
            if "samples" in result:
                for i, sample in enumerate(result["samples"], 1):
                    print(f"  [{i}] {sample.get('tag', '?')}: {sample.get('text', '')[:80]}")


def main():
    """CLI entry point for validator."""
    import sys
    import argparse

    parser = argparse.ArgumentParser(description="Test collector selectors interactively")
    parser.add_argument("url", help="URL to test")
    parser.add_argument("--headless", action="store_true", help="Run in headless mode")
    args = parser.parse_args()

    print(f"\nOpening {args.url}...")
    print("Browser will open - wait for page to load...\n")

    with CollectorValidator(args.url, headless=args.headless) as validator:
        validator.interactive_test()


if __name__ == "__main__":
    main()
