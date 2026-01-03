"""Price monitoring scheduler."""

import logging
import time
from typing import List, Optional

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.interval import IntervalTrigger

from src.config import Config, ProductConfig
from src.database.manager import DatabaseManager
from src.collector.base_collector import ProductPrice
from src.collector.carhartt_api_collector import CarharttAPICollector
from src.analyzer.llm_client import LLMClient
from src.analyzer.deal_analyzer import DealAnalyzer
from src.notifier.console_notifier import ConsoleNotifier
from src.notifier.email_notifier import EmailNotifier
from src.notifier.manager import NotificationManager

logger = logging.getLogger(__name__)


class PriceMonitor:
    """Price monitoring orchestrator."""

    def __init__(self, config: Config, products_config: ProductConfig):
        """
        Initialize price monitor.

        Args:
            config: Application configuration
            products_config: Product configuration
        """
        self.config = config
        self.products_config = products_config

        # Initialize database
        self.db_manager = DatabaseManager(config.database_path)

        # Initialize LLM
        self.llm_client = LLMClient(
            model_path=config.llm_model_path,
            temperature=config.llm_temperature,
            max_tokens=config.llm_max_tokens,
            n_ctx=config.get("llm.n_ctx", 2048),
            n_threads=config.get("llm.n_threads", 4),
        )

        # Initialize deal analyzer
        self.deal_analyzer = DealAnalyzer(
            db_manager=self.db_manager,
            llm_client=self.llm_client,
            min_history_days=config.min_history_days,
            deal_threshold_percent=config.deal_threshold_percent,
        )

        # Initialize notifiers
        console_notifier = ConsoleNotifier()
        email_notifier = None

        if "email" in config.notification_methods and config.email_password:
            email_notifier = EmailNotifier(
                smtp_server=config.smtp_server,
                smtp_port=config.smtp_port,
                from_address=config.email_from,
                to_address=config.email_to,
                password=config.email_password,
            )

        self.notification_manager = NotificationManager(
            db_manager=self.db_manager,
            enabled_methods=config.notification_methods,
            threshold_score=config.notification_threshold_score,
            cooldown_hours=config.notification_cooldown_hours,
            quiet_hours_start=config.quiet_hours_start,
            quiet_hours_end=config.quiet_hours_end,
            console_notifier=console_notifier,
            email_notifier=email_notifier,
        )

        # Initialize collectors
        self.collectors = self._initialize_collectors()

        logger.info("Price monitor initialized")

    def _initialize_collectors(self) -> dict:
        """Initialize enabled price collectors."""
        collectors = {}
        enabled = self.config.enabled_collectors

        if "carhartt" in enabled:
            collectors["carhartt"] = CarharttAPICollector(
                user_agent=self.config.user_agent,
                timeout=self.config.collector_timeout,
                max_retries=self.config.collector_max_retries,
            )
            logger.info("Carhartt API collector initialized")

        # Future collectors can be added here
        # if "amazon" in enabled:
        #     collectors["amazon"] = AmazonCollector(...)
        # if "sierra" in enabled:
        #     collectors["sierra"] = SierraCollector(...)

        return collectors

    def run_once(self) -> None:
        """Run price collection and analysis once."""
        logger.info("=" * 80)
        logger.info("Starting price monitoring run")
        logger.info("=" * 80)

        try:
            # Get product variants
            variants = self.products_config.get_product_variants()
            logger.info(f"Monitoring {len(variants)} product variants")

            # Collect prices from all enabled collectors
            for collector_name, collector in self.collectors.items():
                logger.info(f"Running {collector_name} collector...")

                with collector:
                    prices = collector.collect_multiple(variants)
                    logger.info(f"Collected {len(prices)} prices from {collector_name}")

                    # Process each price
                    for price_data in prices:
                        self._process_price(price_data)

                # Stagger between collectors
                if len(self.collectors) > 1:
                    time.sleep(self.config.stagger_delay_seconds)

            # Cleanup old deals (90 days retention)
            deleted = self.db_manager.cleanup_old_deals(days=90)
            if deleted > 0:
                logger.info(f"Cleaned up {deleted} old deal records")

            logger.info("Price monitoring run completed successfully")

        except Exception as e:
            logger.error(f"Error during monitoring run: {e}", exc_info=True)

        finally:
            logger.info("=" * 80)

    def _process_price(self, price_data: ProductPrice) -> None:
        """
        Process a collected price.

        Args:
            price_data: ProductPrice data
        """
        try:
            # Get or create product in database
            product = self.db_manager.get_or_create_product(
                name=price_data.name,
                style_number=price_data.style_number,
                color=price_data.color,
                size=price_data.size,
                sleeve_length=price_data.sleeve_length,
            )

            # Add price to database
            self.db_manager.add_price(
                product_id=product.id,
                retailer=price_data.retailer,
                price=price_data.price,
                url=price_data.url,
                original_price=price_data.original_price,
                in_stock=price_data.in_stock,
            )

            logger.info(
                f"Recorded price: {product.display_name} - ${price_data.price} "
                f"at {price_data.retailer}"
            )

            # Analyze deal
            if price_data.in_stock:
                analysis = self.deal_analyzer.analyze_price(
                    product_id=product.id,
                    retailer=price_data.retailer,
                    current_price=price_data.price,
                    in_stock=price_data.in_stock,
                )

                if analysis:
                    # Create deal record
                    deal = self.db_manager.create_deal(
                        product_id=product.id,
                        retailer=price_data.retailer,
                        price=price_data.price,
                        analysis=analysis.raw_response,
                        quality_score=analysis.score,
                    )

                    logger.info(
                        f"Deal analyzed: score={analysis.score}, "
                        f"recommendation={analysis.recommendation}"
                    )

                    # Send notifications if warranted
                    self.notification_manager.notify(
                        deal_id=deal.id,
                        product=product,
                        retailer=price_data.retailer,
                        price=price_data.price,
                        original_price=price_data.original_price,
                        url=price_data.url,
                        score=analysis.score,
                        recommendation=analysis.recommendation,
                        reasoning=analysis.reasoning,
                    )

        except Exception as e:
            logger.error(
                f"Error processing price for {price_data.name}: {e}",
                exc_info=True,
            )

    def start_scheduled(self) -> None:
        """Start scheduled price monitoring."""
        interval_hours = self.config.check_interval_hours

        logger.info(f"Starting scheduled monitoring (every {interval_hours} hours)")

        scheduler = BlockingScheduler()

        # Add job
        scheduler.add_job(
            func=self.run_once,
            trigger=IntervalTrigger(hours=interval_hours),
            id="price_monitoring",
            name="Price Monitoring",
            replace_existing=True,
        )

        # Run once immediately
        self.run_once()

        # Start scheduler
        try:
            scheduler.start()
        except (KeyboardInterrupt, SystemExit):
            logger.info("Scheduler stopped by user")
            scheduler.shutdown()

    def close(self) -> None:
        """Clean up resources."""
        if self.llm_client:
            self.llm_client.close()
        if self.db_manager:
            self.db_manager.close()
        logger.info("Resources cleaned up")
