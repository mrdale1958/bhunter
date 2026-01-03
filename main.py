#!/usr/bin/env python3
"""Bargain Hunter - AI-powered price monitoring agent.

Main entry point for the application.
"""

import argparse
import logging
import sys
from pathlib import Path

from src.config import Config, ProductConfig
from src.database.manager import DatabaseManager
from src.scheduler.monitor import PriceMonitor


def setup_logging(verbose: bool = False) -> None:
    """
    Set up logging configuration.

    Args:
        verbose: Enable verbose (DEBUG) logging
    """
    # Create logs directory
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)

    # Configure logging
    log_level = logging.DEBUG if verbose else logging.INFO

    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level)
    console_formatter = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    console_handler.setFormatter(console_formatter)

    # File handler
    file_handler = logging.FileHandler(log_dir / "bargain_hunter.log")
    file_handler.setLevel(logging.DEBUG)
    file_formatter = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    file_handler.setFormatter(file_formatter)

    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)
    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)

    # Reduce verbosity of some libraries
    logging.getLogger("apscheduler").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)


def init_database(config: Config) -> None:
    """
    Initialize database schema.

    Args:
        config: Application configuration
    """
    print(f"Initializing database at: {config.database_path}")
    db_manager = DatabaseManager(config.database_path)

    try:
        db_manager.initialize_database()
        print("✓ Database initialized successfully")
    except Exception as e:
        print(f"✗ Database initialization failed: {e}")
        sys.exit(1)
    finally:
        db_manager.close()


def test_collectors(config: Config, products_config: ProductConfig) -> None:
    """
    Test collectors by fetching one product.

    Args:
        config: Application configuration
        products_config: Product configuration
    """
    print("Testing collectors...")
    print("-" * 80)

    from src.collector.carhartt_api_collector import CarharttAPICollector

    # Get first product variant
    variants = products_config.get_product_variants()
    if not variants:
        print("✗ No products configured")
        return

    test_variant = variants[0]
    print(f"Testing with: {test_variant['name']} - {test_variant['style_number']}")
    print("Note: API collector tracks minimum price across all color variants")

    # Test Carhartt collector
    if "carhartt" in config.enabled_collectors:
        print("\nTesting Carhartt API collector...")
        collector = CarharttAPICollector(
            user_agent=config.user_agent,
            timeout=config.collector_timeout,
            max_retries=config.collector_max_retries,
        )

        with collector:
            result = collector.collect(
                product_name=test_variant["name"],
                style_number=test_variant["style_number"],
                color=test_variant["color"],
                size=test_variant["size"],
                sleeve_length=test_variant["sleeve_length"],
            )

            if result:
                print(f"✓ Success!")
                print(f"  Product: {result.name}")
                print(f"  Price: ${result.price}")
                if result.original_price:
                    print(f"  Original Price: ${result.original_price}")
                    savings = result.original_price - result.price
                    savings_pct = (savings / result.original_price) * 100
                    print(f"  Savings: ${savings:.2f} ({savings_pct:.0f}% off)")
                print(f"  In Stock: {result.in_stock}")
                print(f"  URL: {result.url}")
            else:
                print("✗ Failed to fetch price")

    print("-" * 80)


def show_history(config: Config, days: int) -> None:
    """
    Show price history for all products.

    Args:
        config: Application configuration
        days: Number of days to show
    """
    db_manager = DatabaseManager(config.database_path)

    try:
        print(f"\nPrice History (last {days} days)")
        print("=" * 80)

        products = db_manager.get_all_products()

        if not products:
            print("No products found in database")
            return

        for product in products:
            print(f"\n{product.display_name}")
            print("-" * 80)

            # Get price history for each retailer
            session = db_manager.get_session()
            try:
                from src.database.models import Price
                from sqlalchemy import func, distinct

                retailers = session.query(distinct(Price.retailer)).filter_by(
                    product_id=product.id
                ).all()

                for (retailer,) in retailers:
                    prices = db_manager.get_price_history(product.id, retailer, days)

                    if prices:
                        stats = db_manager.get_price_statistics(product.id, retailer, days)
                        print(f"\n  {retailer}:")
                        print(f"    Current: ${stats['current']:.2f}")
                        print(f"    Average: ${stats['average']:.2f}")
                        print(f"    Min: ${stats['min']:.2f}")
                        print(f"    Max: ${stats['max']:.2f}")
                        print(f"    Data points: {stats['count']}")

            finally:
                session.close()

        print("\n" + "=" * 80)

    finally:
        db_manager.close()


def main() -> int:
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Bargain Hunter - AI-powered price monitoring agent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s --init-db                    Initialize database
  %(prog)s --test-collectors            Test price collectors
  %(prog)s --run-once                   Run price check once
  %(prog)s --start                      Start continuous monitoring
  %(prog)s --show-history --days 30     Show price history

For more information, see README.md
        """,
    )

    parser.add_argument(
        "--config",
        type=str,
        default="config/config.yaml",
        help="Path to configuration file (default: config/config.yaml)",
    )

    parser.add_argument(
        "--products",
        type=str,
        default="config/products.yaml",
        help="Path to products file (default: config/products.yaml)",
    )

    parser.add_argument(
        "--init-db",
        action="store_true",
        help="Initialize database schema and exit",
    )

    parser.add_argument(
        "--test-collectors",
        action="store_true",
        help="Test price collectors and exit",
    )

    parser.add_argument(
        "--run-once",
        action="store_true",
        help="Run price monitoring once and exit",
    )

    parser.add_argument(
        "--start",
        action="store_true",
        help="Start continuous price monitoring (scheduled)",
    )

    parser.add_argument(
        "--show-history",
        action="store_true",
        help="Show price history for all products",
    )

    parser.add_argument(
        "--days",
        type=int,
        default=30,
        help="Number of days for history display (default: 30)",
    )

    parser.add_argument(
        "--validate-selectors",
        type=str,
        metavar="URL",
        help="Open interactive selector validator for a URL",
    )

    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose logging",
    )

    args = parser.parse_args()

    # Set up logging
    setup_logging(args.verbose)
    logger = logging.getLogger(__name__)

    try:
        # Load configuration
        logger.info("Loading configuration...")
        config = Config(args.config)

        # Handle database initialization
        if args.init_db:
            init_database(config)
            return 0

        # Handle show history
        if args.show_history:
            show_history(config, args.days)
            return 0

        # Handle selector validation
        if args.validate_selectors:
            from src.collector.validator import CollectorValidator
            print(f"\nOpening {args.validate_selectors}...")
            print("Browser will open - wait for page to load...\n")
            with CollectorValidator(args.validate_selectors, headless=False) as validator:
                validator.interactive_test()
            return 0

        # Load products configuration
        products_config = ProductConfig(args.products)

        # Handle test collectors
        if args.test_collectors:
            test_collectors(config, products_config)
            return 0

        # Handle run once
        if args.run_once:
            monitor = PriceMonitor(config, products_config)
            try:
                monitor.run_once()
            finally:
                monitor.close()
            return 0

        # Handle start scheduled
        if args.start:
            logger.info("Starting Bargain Hunter...")
            monitor = PriceMonitor(config, products_config)
            try:
                monitor.start_scheduled()
            finally:
                monitor.close()
            return 0

        # No action specified
        parser.print_help()
        return 1

    except FileNotFoundError as e:
        logger.error(str(e))
        print(f"\n✗ Error: {e}")
        print("\nPlease ensure configuration files exist:")
        print("  1. Copy config/config.yaml.example to config/config.yaml")
        print("  2. Copy config/products.yaml.example to config/products.yaml")
        print("  3. Edit both files with your settings")
        return 1

    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        print(f"\n✗ Fatal error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
