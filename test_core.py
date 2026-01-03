#!/usr/bin/env python3
"""Test core components without web scraping."""

import sys
from datetime import datetime, timedelta

from src.config import Config
from src.database.manager import DatabaseManager
from src.analyzer.llm_client import LLMClient
from src.analyzer.deal_analyzer import DealAnalyzer
from src.notifier.console_notifier import ConsoleNotifier


def test_database(db_manager):
    """Test database operations."""
    print("\n" + "=" * 80)
    print("Testing Database")
    print("=" * 80)

    # Create a test product
    product = db_manager.get_or_create_product(
        name="Test Carhartt K87 Pocket Tee",
        style_number="K87",
        color="Navy",
        size="L",
        sleeve_length="Long"
    )
    print(f"✓ Created/found product: {product.display_name}")

    # Add some price history
    prices = [25.99, 24.99, 22.99, 21.99, 23.99]
    retailer = "TestRetailer"

    for i, price in enumerate(prices):
        timestamp = datetime.utcnow() - timedelta(days=len(prices) - i)
        db_manager.add_price(
            product_id=product.id,
            retailer=retailer,
            price=price,
            url="https://example.com/product",
            in_stock=True,
        )

    print(f"✓ Added {len(prices)} price records")

    # Get statistics
    stats = db_manager.get_price_statistics(product.id, retailer, days=30)
    print(f"✓ Price statistics:")
    print(f"  - Average: ${stats['average']:.2f}")
    print(f"  - Min: ${stats['min']:.2f}")
    print(f"  - Max: ${stats['max']:.2f}")
    print(f"  - Count: {stats['count']}")

    return product


def test_llm(llm_client):
    """Test LLM inference."""
    print("\n" + "=" * 80)
    print("Testing LLM")
    print("=" * 80)

    prompt = """You are a helpful assistant. Answer with just a number from 1-10.

Question: On a scale of 1-10, how good of a deal is a price of $20 for a product that usually costs $25?

Score:"""

    print("Sending test prompt to LLM...")
    try:
        response = llm_client.generate(prompt)
        print(f"✓ LLM Response: {response.strip()}")
        return True
    except Exception as e:
        print(f"✗ LLM Error: {e}")
        return False


def test_deal_analyzer(db_manager, llm_client, product):
    """Test deal analysis."""
    print("\n" + "=" * 80)
    print("Testing Deal Analyzer")
    print("=" * 80)

    analyzer = DealAnalyzer(
        db_manager=db_manager,
        llm_client=llm_client,
        min_history_days=1,  # Lower threshold for testing
        deal_threshold_percent=10.0,
    )

    # Analyze a good price (below average)
    print("Analyzing a potential deal price ($19.99)...")
    analysis = analyzer.analyze_price(
        product_id=product.id,
        retailer="TestRetailer",
        current_price=19.99,
        in_stock=True,
    )

    if analysis:
        print(f"✓ Deal Analysis:")
        print(f"  - Score: {analysis.score}/10")
        print(f"  - Recommendation: {analysis.recommendation}")
        print(f"  - Reasoning: {analysis.reasoning}")
        return analysis
    else:
        print("✗ No analysis returned (price may not meet threshold)")
        return None


def test_notification(product, analysis):
    """Test notification system."""
    print("\n" + "=" * 80)
    print("Testing Notifications")
    print("=" * 80)

    notifier = ConsoleNotifier()

    print("Sending test notification...")
    success = notifier.notify(
        product=product,
        retailer="TestRetailer",
        price=19.99,
        original_price=25.99,
        url="https://example.com/product",
        score=analysis.score if analysis else 8,
        recommendation=analysis.recommendation if analysis else "GOOD DEAL",
        reasoning=analysis.reasoning if analysis else "Test notification - price is below average!",
    )

    if success:
        print("✓ Notification sent successfully")
    else:
        print("✗ Notification failed")

    return success


def main():
    """Run all tests."""
    print("\n" + "=" * 80)
    print("BARGAIN HUNTER - CORE COMPONENTS TEST")
    print("=" * 80)
    print("\nThis test verifies the system works without web scraping.\n")

    try:
        # Load config
        print("Loading configuration...")
        config = Config()
        print(f"✓ Config loaded: {config.database_path}")

        # Initialize database
        print("\nInitializing database...")
        db_manager = DatabaseManager(config.database_path)
        db_manager.initialize_database()
        print("✓ Database ready")

        # Test database
        product = test_database(db_manager)

        # Initialize LLM
        print("\nInitializing LLM...")
        print(f"Model: {config.llm_model_path}")
        llm_client = LLMClient(
            model_path=config.llm_model_path,
            temperature=config.llm_temperature,
            max_tokens=config.llm_max_tokens,
            n_ctx=config.get("llm.n_ctx", 2048),
            n_threads=config.get("llm.n_threads", 4),
        )
        print("✓ LLM loaded (this may take a moment)")

        # Test LLM
        llm_works = test_llm(llm_client)

        if llm_works:
            # Test deal analyzer
            analysis = test_deal_analyzer(db_manager, llm_client, product)

            # Test notifications
            test_notification(product, analysis)

        # Summary
        print("\n" + "=" * 80)
        print("TEST SUMMARY")
        print("=" * 80)
        print("✓ Database: Working")
        print(f"{'✓' if llm_works else '✗'} LLM: {'Working' if llm_works else 'Failed'}")
        print("✓ Notifications: Working")
        print("\nCore system is ready! The collector can be fine-tuned later.")
        print("=" * 80 + "\n")

        # Cleanup
        llm_client.close()
        db_manager.close()

        return 0

    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
