# Building Price Collectors

A step-by-step guide to creating reliable price collectors for Bargain Hunter.

## Overview

Price collectors scrape product data from retail websites. Web scraping is inherently fragile, so this guide focuses on building maintainable, debuggable collectors using best practices.

## Quick Start

### 1. Use the Validator Tool

Before writing code, explore the target site with the interactive validator:

```bash
# Open a product page in the validator
python main.py --validate-selectors "https://retailer.com/product/12345"
```

The validator lets you test CSS selectors interactively:

```
validator> find price
Found 5 potential selectors:
  .product-price
  [data-testid="price"]
  #price-display

validator> test .product-price
✓ Found: 1 element(s)
  Text: $24.99

validator> all .product-tile
✓ Found: 12 element(s)
  [1] DIV: Carhartt K87 Pocket Tee - Navy
  [2] DIV: Carhartt K87 Pocket Tee - Black
  ...
```

**Validator Commands:**
- `test <selector>` - Test a CSS selector
- `all <selector>` - Find all matching elements
- `text <selector>` - Get text content
- `find <keyword>` - Search for selectors by keyword
- `screenshot <file>` - Save a screenshot
- `quit` - Exit

### 2. Copy the Template

```bash
cp src/collector/example_collector.py src/collector/myretailer_collector.py
```

### 3. Customize Step-by-Step

Follow the customization points marked in the template.

## Collector Development Process

### Step 1: Reconnaissance

**Identify the Data Flow:**

1. Open Chrome DevTools (F12) → Network tab
2. Search for a product on the retailer site
3. Look for XHR/Fetch requests

**Option A: JSON API (Best Case)**
If you see JSON responses with product data:
```
https://api.retailer.com/search?q=K87&format=json
```

Use `requests` instead of Playwright! Much faster and more reliable.

**Option B: HTML Scraping (Common)**
If data is in HTML, proceed with Playwright.

### Step 2: Find Stable Selectors

**Selector Stability Hierarchy** (use in this order):

1. **Data attributes** - Most stable
   ```css
   [data-testid="product-price"]
   [data-product-id="12345"]
   ```

2. **ARIA labels** - Accessibility attributes
   ```css
   [aria-label="Product price"]
   button[aria-label="Add to cart"]
   ```

3. **IDs** - Usually stable
   ```css
   #product-price
   #add-to-cart-button
   ```

4. **Specific classes** - Change frequently
   ```css
   .product-card__price--final
   ```

5. **Generic classes** - Very fragile
   ```css
   .price
   ```

**Use the Validator:**
```bash
python main.py --validate-selectors "https://retailer.com/product/12345"
```

```
validator> find price
# Shows potential price selectors

validator> test [data-testid="price"]
# Test if it works

validator> text [data-testid="price"]
# Get the actual text
```

### Step 3: Implement Search

**Update `_search_product()`:**

```python
def _search_product(self, page, style_number, color):
    # Build search URL
    search_url = f"{self.BASE_URL}/search?q={quote(style_number)}"
    page.goto(search_url, wait_until="networkidle")

    # Wait for results (adjust selector)
    page.wait_for_selector(".product-tile", timeout=5000)

    # Try selectors in priority order
    selectors = [
        f"[data-product-sku='{style_number}'] a",  # Most specific
        f".product-tile a[href*='{style_number}']", # Specific
        "a[href*='/product/']",                      # Generic
    ]

    for selector in selectors:
        element = page.query_selector(selector)
        if element:
            href = element.get_attribute("href")
            return self._make_absolute_url(href)

    return None
```

**Test with validator:**
```
validator> all .product-tile a
# Should show product links
```

### Step 4: Implement Variant Selection

**Update `_select_variant()`:**

```python
def _select_variant(self, page, color, size, sleeve_length):
    # Select color
    color_selectors = [
        f"button[data-color='{color}']",
        f"[aria-label='{color}']",
        f".swatch-{color.lower()}",
    ]

    for selector in color_selectors:
        element = page.query_selector(selector)
        if element:
            element.click()
            page.wait_for_timeout(500)  # Wait for page update
            break

    # Similar for size...
```

**Test manually:**
1. Open page in validator
2. Use `test` command to find working selectors
3. Update code with working selectors

### Step 5: Implement Price Extraction

**Update `_extract_price_data()`:**

```python
def _extract_price_data(self, page):
    # Try multiple price selectors
    price_selectors = [
        "meta[property='product:price:amount']",  # Open Graph
        "[data-testid='product-price']",
        ".price-final",
    ]

    price = None
    for selector in price_selectors:
        text = page.text_content(selector)
        if text:
            price = self._parse_price(text)  # Inherited method
            if price:
                break

    if not price:
        return None

    # Check stock
    in_stock = "out of stock" not in page.text_content("body").lower()

    return {
        "price": price,
        "original_price": None,  # Add sale price logic if needed
        "in_stock": in_stock,
    }
```

### Step 6: Test the Collector

```bash
# Test your new collector
python main.py --test-collectors
```

If it fails, run with verbose logging:
```bash
python main.py --test-collectors -v
```

## Common Patterns

### Pattern 1: Direct Product URL

If you know the product URL format:

```python
def _search_product(self, page, style_number, color):
    # Direct URL construction (fastest)
    url = f"{self.BASE_URL}/p/{style_number}"
    page.goto(url)
    return url
```

### Pattern 2: API Endpoints

If the site uses JSON APIs:

```python
import requests

def _collect_impl(self, product_name, style_number, color, size, sleeve_length):
    # Skip Playwright, use direct API
    url = f"{self.BASE_URL}/api/product/{style_number}"
    response = requests.get(url)
    data = response.json()

    return ProductPrice(
        name=product_name,
        style_number=style_number,
        color=color,
        size=size,
        sleeve_length=sleeve_length,
        price=data['price'],
        original_price=data.get('salePrice'),
        in_stock=data['available'],
        url=data['url'],
        retailer=self.retailer_name,
    )
```

### Pattern 3: Pagination

If search results are paginated:

```python
def _search_product(self, page, style_number, color):
    page.goto(f"{self.BASE_URL}/search?q={style_number}")

    # Check multiple pages
    for page_num in range(1, 4):  # Check first 3 pages
        products = page.query_selector_all(".product-tile a")

        for product in products:
            href = product.get_attribute("href")
            if style_number in href:
                return href

        # Go to next page
        next_button = page.query_selector("a.next-page")
        if next_button:
            next_button.click()
            page.wait_for_load_state("networkidle")
        else:
            break

    return None
```

## Debugging Tips

### Issue: Selectors Not Found

**Solution:** Use the validator to find current selectors

```bash
python main.py --validate-selectors "https://site.com/product"
```

```
validator> find price
validator> test .new-price-class
```

### Issue: Page Timeouts

**Solutions:**
1. Increase timeout in config.yaml
2. Use `wait_for_selector` instead of `networkidle`
3. Check if site blocks bots (try different user agent)

```python
# Instead of:
page.goto(url, wait_until="networkidle")  # Slow

# Try:
page.goto(url)
page.wait_for_selector(".product-info", timeout=10000)
```

### Issue: Bot Detection

**Solutions:**
1. Better user agent (update config.yaml)
2. Add random delays
3. Use stealth mode

```python
# Add in __init__
self.page.add_init_script("""
    Object.defineProperty(navigator, 'webdriver', {
        get: () => undefined
    })
""")
```

### Issue: Dynamic Content

**Solution:** Wait for JavaScript to render

```python
# Wait for specific element
page.wait_for_selector(".price-loaded", timeout=5000)

# Or wait for network to be idle
page.wait_for_load_state("networkidle")
```

## Testing Checklist

Before deploying a collector:

- [ ] Test with multiple products (different colors/sizes)
- [ ] Test with out-of-stock products
- [ ] Test with sale items (original price extraction)
- [ ] Run 3 times consecutively (check for rate limiting)
- [ ] Check logs for errors/warnings
- [ ] Verify prices match website manually
- [ ] Test error handling (invalid product)

## Maintenance

Collectors need periodic updates when sites change.

### Health Monitoring

Add to your monitoring schedule:

```python
# Check collector success rate
python main.py --health-check
```

### Update Process

1. Run validator on failing URL
2. Find new selectors
3. Update collector code
4. Test with `--test-collectors`
5. Deploy

## Example: Building a Walmart Collector

Let's walk through a real example:

### 1. Reconnaissance

```bash
python main.py --validate-selectors "https://www.walmart.com/search?q=carhartt+k87"
```

### 2. Find Selectors

```
validator> find product
# Shows: .search-result-gridview-item

validator> all .search-result-gridview-item a
# Shows product links

validator> find price
# Shows: [data-automation-id="product-price"]
```

### 3. Write Collector

```python
class WalmartCollector(BaseCollector):
    BASE_URL = "https://www.walmart.com"
    SEARCH_URL = "https://www.walmart.com/search"

    def _search_product(self, page, style_number, color):
        url = f"{self.SEARCH_URL}?q={quote(f'carhartt {style_number}')}"
        page.goto(url)
        page.wait_for_selector("[data-automation-id='product-title']")

        links = page.query_selector_all("[data-item-id] a")
        for link in links:
            href = link.get_attribute("href")
            if href:
                return f"{self.BASE_URL}{href}"
        return None

    def _extract_price_data(self, page):
        price_text = page.text_content("[data-automation-id='product-price']")
        price = self._parse_price(price_text)

        in_stock = "out of stock" not in page.text_content("body").lower()

        return {
            "price": price,
            "original_price": None,
            "in_stock": in_stock,
        }
```

### 4. Test

```bash
python main.py --test-collectors
```

## Resources

- **Playwright Selectors**: https://playwright.dev/python/docs/selectors
- **CSS Selectors Reference**: https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_Selectors
- **Chrome DevTools Guide**: https://developer.chrome.com/docs/devtools/

## Best Practices Summary

1. **Always use the validator first** - Don't guess selectors
2. **Use stable selectors** - data-* and aria-* attributes
3. **Provide fallbacks** - Try multiple selectors in priority order
4. **Log everything** - Makes debugging easier
5. **Handle errors gracefully** - Sites change, collectors fail
6. **Test thoroughly** - Multiple products, edge cases
7. **Keep it simple** - Don't over-engineer
8. **Document assumptions** - What you expected vs. what you got

## Getting Help

If stuck:
1. Use the validator tool
2. Check browser DevTools
3. Look for JSON APIs (much better than HTML)
4. Consider if this retailer is worth the effort

Good luck building collectors! 🎯
