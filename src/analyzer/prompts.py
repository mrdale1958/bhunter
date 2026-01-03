"""LLM prompt templates for deal analysis."""

DEAL_ANALYSIS_PROMPT = """You are a price analysis assistant helping evaluate deals on Carhartt workwear products.

Current Product: {product_name}
Current Price: ${current_price:.2f} at {retailer}
Stock Status: {stock_status}

Historical Context:
- 7-day average: ${avg_7d:.2f}
- 30-day average: ${avg_30d:.2f}
- All-time low: ${all_time_low:.2f} on {low_date}
- All-time high: ${all_time_high:.2f}
- Price trend: {trend} (rising/falling/stable)

Additional Context:
- Current month: {current_month}
- Days since last good deal: {days_since_deal}

Evaluate this price and provide your response in exactly this format:

Score: [number from 1-10]
Recommendation: [BUY NOW / GOOD DEAL / WAIT / SKIP]
Reasoning: [2-3 sentences explaining why]

Be specific about why this is or isn't a good deal based on the historical data. A score of 7+ indicates a deal worth notifying about.
"""


def format_deal_prompt(
    product_name: str,
    retailer: str,
    current_price: float,
    in_stock: bool,
    avg_7d: float,
    avg_30d: float,
    all_time_low: float,
    all_time_high: float,
    low_date: str,
    trend: str,
    current_month: str,
    days_since_deal: int,
) -> str:
    """
    Format the deal analysis prompt with product data.

    Args:
        product_name: Product display name
        retailer: Retailer name
        current_price: Current price
        in_stock: Stock availability
        avg_7d: 7-day average price
        avg_30d: 30-day average price
        all_time_low: Lowest price ever seen
        all_time_high: Highest price ever seen
        low_date: Date of all-time low
        trend: Price trend (rising/falling/stable)
        current_month: Current month name
        days_since_deal: Days since last good deal

    Returns:
        Formatted prompt string
    """
    stock_status = "In Stock" if in_stock else "Out of Stock"

    return DEAL_ANALYSIS_PROMPT.format(
        product_name=product_name,
        current_price=current_price,
        retailer=retailer,
        stock_status=stock_status,
        avg_7d=avg_7d,
        avg_30d=avg_30d,
        all_time_low=all_time_low,
        all_time_high=all_time_high,
        low_date=low_date,
        trend=trend,
        current_month=current_month,
        days_since_deal=days_since_deal,
    )
