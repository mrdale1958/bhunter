# Finding API Endpoints - Complete Guide

Skip HTML scraping entirely by finding JSON API endpoints that retailers use internally.

## Why APIs Are Better

**HTML Scraping:**
- ❌ Slow (browser overhead)
- ❌ Fragile (page changes break it)
- ❌ Bot detection
- ❌ JavaScript rendering issues

**JSON APIs:**
- ✅ Fast (direct HTTP requests)
- ✅ Stable (structured data)
- ✅ No bot detection
- ✅ Clean data parsing

## Step-by-Step Discovery Process

### Step 1: Open Chrome DevTools

1. Open **Chrome** or **Brave** (don't use Playwright yet)
2. Navigate to the retailer's website
3. Press **F12** (or Right-click → Inspect)
4. Click the **Network** tab
5. Click the **Fetch/XHR** filter button (important!)

### Step 2: Trigger a Search

1. Click the **trash can icon** to clear Network log
2. Search for your product (e.g., "K87")
3. Watch requests appear in the Network tab

### Step 3: Identify API Requests

Look for requests with these characteristics:

**Good Signs:**
- URL contains: `api`, `search`, `catalog`, `products`, `v1`, `v2`
- Type: `xhr` or `fetch`
- Response Preview shows JSON structure
- Contains product/price data

**Examples of API URLs:**
```
https://www.carhartt.com/api/search?q=K87
https://api.carhartt.com/products/search
https://www.carhartt.com/on/demandware.store/Sites-Carhartt-US-Site/...
https://www.carhartt.com/api/catalog/products?styleNumber=K87
```

### Step 4: Inspect the Request

Click on a promising request and check:

**Headers Tab:**
- Request URL (the endpoint)
- Query String Parameters (how to search)
- Request Headers (may need to copy some)

**Preview Tab:**
- JSON structure
- Product data
- Price information
- Stock status

**Response Tab:**
- Raw JSON
- Verify it's valid JSON

### Step 5: Test the Endpoint

Copy the URL and test it with our tool:

```bash
# Interactive mode
python tools/api_discovery.py

# Or direct test
python tools/api_discovery.py "https://api.carhartt.com/search?q=K87"
```

The tool will:
- Make the request
- Show if it's valid JSON
- Display the structure
- Highlight price/product fields

### Step 6: Analyze the Response

Look for these key fields:

**Product Info:**
- `id`, `sku`, `styleNumber`, `productId`
- `name`, `title`, `description`
- `url`, `link`, `href`

**Price Info:**
- `price`, `salePrice`, `listPrice`
- `currentPrice`, `finalPrice`
- `amount`, `value`

**Availability:**
- `inStock`, `available`, `inventory`
- `quantity`, `stock`, `availability`

## Common API Patterns

### Pattern 1: Search API

```
GET /api/search?q=K87&limit=20
```

**Response:**
```json
{
  "results": [
    {
      "id": "12345",
      "name": "K87 Pocket Tee",
      "price": 24.99,
      "url": "/product/12345"
    }
  ]
}
```

### Pattern 2: Product Detail API

```
GET /api/products/12345
```

**Response:**
```json
{
  "id": "12345",
  "sku": "K87-NVY-L",
  "price": {
    "current": 24.99,
    "original": 29.99
  },
  "inventory": {
    "inStock": true
  }
}
```

### Pattern 3: GraphQL

Some sites use GraphQL:

```
POST /graphql
Body: {"query": "query { product(sku: \"K87\") { price inventory } }"}
```

### Pattern 4: Demandware/Salesforce Commerce Cloud

Many retailers use Salesforce Commerce Cloud (formerly Demandware):

```
/on/demandware.store/Sites-{SiteID}/en_US/Search-Show?q=K87
```

Look for JSON in the response.

## Using the Discovery Tool

### Interactive Mode

```bash
python tools/api_discovery.py
```

Then paste URLs from DevTools:

```
api> https://www.carhartt.com/api/search?q=K87

API ENDPOINT TESTER
URL: https://www.carhartt.com/api/search?q=K87

Status Code: 200
✓ Response is valid JSON

INTERESTING FIELDS FOUND:
results[0].price               float          24.99
results[0].name                str            Carhartt K87 Pocket Tee
results[0].inStock             bool           True
```

### Direct Test Mode

```bash
python tools/api_discovery.py "https://api.site.com/search?q=product"
```

### With Parameters

```bash
python tools/api_discovery.py "https://api.site.com/search" --param "q=K87" --param "limit=10"
```

## Building an API-Based Collector

Once you've found a working API, create a simple collector:

```python
import requests
from src.collector.base_collector import ProductPrice

class CarharttAPICollector:
    """Collector using Carhartt's JSON API (if found)."""

    def collect(self, style_number, color, size):
        # Use the API endpoint you discovered
        url = "https://www.carhartt.com/api/search"
        params = {
            "q": style_number,
            "color": color,
            "size": size
        }

        response = requests.get(url, params=params)
        data = response.json()

        # Parse based on structure you found
        for item in data.get("results", []):
            if item["styleNumber"] == style_number:
                return ProductPrice(
                    name=item["name"],
                    style_number=style_number,
                    color=color,
                    size=size,
                    sleeve_length="Long",  # May need to determine
                    price=item["price"]["current"],
                    original_price=item["price"].get("original"),
                    in_stock=item["inventory"]["inStock"],
                    url=item["url"],
                    retailer="Carhartt"
                )

        return None
```

**Benefits:**
- No Playwright needed
- No bot detection
- 10x faster
- More reliable

## Troubleshooting

### Issue: No API Requests Visible

**Solution:** Site might use Server-Side Rendering
- Check "All" tab instead of "Fetch/XHR"
- Look for document requests with JSON embedded
- Try viewing page source, search for `<script>` tags with JSON

### Issue: API Requires Authentication

**Solution:** Copy necessary headers
```python
headers = {
    "Authorization": "Bearer ...",  # If needed
    "X-API-Key": "...",             # If needed
    "User-Agent": "Mozilla/5.0 ..."
}
response = requests.get(url, headers=headers)
```

### Issue: API Returns Empty Results

**Possible causes:**
- Missing required parameters
- Wrong parameter format
- Need to set specific headers
- Geographic restrictions

**Solution:** Compare your request to browser's request:
- Headers
- Cookies (may need session)
- Query parameters

### Issue: CORS Errors (in browser, not Python)

**Solution:** This only affects browser requests
- Python `requests` doesn't have CORS restrictions
- If API works in Python, you're good!

## Real-World Examples

### Example 1: REI

REI uses a clean API:
```
https://www.rei.com/api/product/search?query=carhartt
```

Returns structured JSON with prices, stock, etc.

### Example 2: Dick's Sporting Goods

Uses multiple APIs:
```
/api/search/v1/products?searchTerm=carhartt
/api/v2/products/{productId}
```

### Example 3: Amazon

Complex but has internal APIs:
```
/s/query?k=carhartt  (returns JSON embedded in HTML)
/api/cs/item  (product details)
```

May require specific headers/cookies.

## Success Checklist

- [ ] Found API endpoint URL
- [ ] Tested with api_discovery.py tool
- [ ] Response is valid JSON
- [ ] Contains product name/SKU
- [ ] Contains price data
- [ ] Contains stock status
- [ ] Can filter by color/size
- [ ] No authentication required (or can copy headers)

## Next Steps After Finding API

1. **Document the endpoint**
   - URL pattern
   - Required parameters
   - Response structure

2. **Create simple collector**
   - Use `requests` library
   - Parse JSON response
   - Return ProductPrice object

3. **Test thoroughly**
   - Multiple products
   - Different colors/sizes
   - Out of stock items

4. **Add error handling**
   - API might be rate limited
   - Might return errors
   - Handle missing fields

## When APIs Aren't Available

If you can't find a JSON API:

1. **Check page source** - JSON might be embedded in `<script>` tags
2. **Try Playwright** - Last resort for dynamic content
3. **Manual entry** - For critical retailers
4. **Alternative sites** - Find easier retailers

## Tips for Success

1. **Clear the Network log** before each search (prevents confusion)
2. **Look for patterns** in URL structure (helps predict endpoints)
3. **Check mobile apps** - Often use simpler APIs
4. **Search GitHub** - Others may have documented the API
5. **Be respectful** - Don't hammer APIs, add delays

## Resources

- **Chrome DevTools**: https://developer.chrome.com/docs/devtools/network/
- **Postman**: GUI tool for testing APIs
- **curl**: Command-line tool for testing

## Getting Help

If stuck:
1. Try the `api_discovery.py` tool
2. Check Network tab for ALL requests (not just XHR)
3. Look in page source for JSON
4. Consider if this retailer is worth the effort

Good luck finding APIs! This is the most reliable way to scrape prices. 🎯
