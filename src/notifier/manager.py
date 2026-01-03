"""Notification manager for routing and managing deal notifications."""

import logging
from datetime import datetime, time
from typing import List, Optional

from src.database.manager import DatabaseManager
from src.database.models import Product
from src.notifier.console_notifier import ConsoleNotifier
from src.notifier.email_notifier import EmailNotifier

logger = logging.getLogger(__name__)


class NotificationManager:
    """Manager for coordinating multiple notification methods."""

    def __init__(
        self,
        db_manager: DatabaseManager,
        enabled_methods: List[str],
        threshold_score: int = 7,
        cooldown_hours: int = 24,
        quiet_hours_start: str = "22:00",
        quiet_hours_end: str = "08:00",
        console_notifier: Optional[ConsoleNotifier] = None,
        email_notifier: Optional[EmailNotifier] = None,
    ):
        """
        Initialize notification manager.

        Args:
            db_manager: Database manager instance
            enabled_methods: List of enabled notification methods
            threshold_score: Minimum score to trigger notification
            cooldown_hours: Hours to wait before notifying about same product again
            quiet_hours_start: Start of quiet hours (HH:MM format)
            quiet_hours_end: End of quiet hours (HH:MM format)
            console_notifier: Console notifier instance
            email_notifier: Email notifier instance
        """
        self.db_manager = db_manager
        self.enabled_methods = enabled_methods
        self.threshold_score = threshold_score
        self.cooldown_hours = cooldown_hours
        self.quiet_hours_start = self._parse_time(quiet_hours_start)
        self.quiet_hours_end = self._parse_time(quiet_hours_end)

        # Initialize notifiers
        self.notifiers = {}
        if "console" in enabled_methods and console_notifier:
            self.notifiers["console"] = console_notifier
        if "email" in enabled_methods and email_notifier:
            self.notifiers["email"] = email_notifier

        logger.info(
            f"Notification manager initialized with methods: {list(self.notifiers.keys())}"
        )

    def _parse_time(self, time_str: str) -> time:
        """
        Parse time string in HH:MM format.

        Args:
            time_str: Time string (e.g., "22:00")

        Returns:
            time object
        """
        try:
            hour, minute = map(int, time_str.split(":"))
            return time(hour, minute)
        except (ValueError, AttributeError):
            logger.warning(f"Invalid time format: {time_str}, using default")
            return time(0, 0)

    def should_notify(
        self, product_id: int, retailer: str, score: int
    ) -> bool:
        """
        Check if notification should be sent.

        Args:
            product_id: Product ID
            retailer: Retailer name
            score: Deal quality score

        Returns:
            True if notification should be sent, False otherwise
        """
        # Check score threshold
        if score < self.threshold_score:
            logger.debug(
                f"Score {score} below threshold {self.threshold_score}, not notifying"
            )
            return False

        # Check quiet hours
        if self._is_quiet_hours():
            logger.info("Currently in quiet hours, not notifying")
            return False

        # Check cooldown period
        recent_deal = self.db_manager.get_recent_deal(
            product_id, retailer, hours=self.cooldown_hours
        )

        if recent_deal and recent_deal.notified:
            logger.info(
                f"Already notified about this product/retailer within "
                f"{self.cooldown_hours} hours"
            )
            return False

        return True

    def _is_quiet_hours(self) -> bool:
        """
        Check if current time is within quiet hours.

        Returns:
            True if in quiet hours, False otherwise
        """
        now = datetime.now().time()

        # Handle quiet hours that span midnight
        if self.quiet_hours_start <= self.quiet_hours_end:
            # Same day (e.g., 22:00 to 23:00)
            return self.quiet_hours_start <= now <= self.quiet_hours_end
        else:
            # Spans midnight (e.g., 22:00 to 08:00)
            return now >= self.quiet_hours_start or now <= self.quiet_hours_end

    def notify(
        self,
        deal_id: int,
        product: Product,
        retailer: str,
        price: float,
        original_price: Optional[float],
        url: str,
        score: int,
        recommendation: str,
        reasoning: str,
    ) -> bool:
        """
        Send notifications through all enabled methods.

        Args:
            deal_id: Deal ID
            product: Product instance
            retailer: Retailer name
            price: Current price
            original_price: Original price if on sale
            url: Product URL
            score: Quality score
            recommendation: LLM recommendation
            reasoning: LLM reasoning

        Returns:
            True if at least one notification sent successfully
        """
        if not self.should_notify(product.id, retailer, score):
            return False

        logger.info(
            f"Sending notifications for {product.display_name} at ${price:.2f} (score: {score})"
        )

        success_count = 0
        for method_name, notifier in self.notifiers.items():
            try:
                success = notifier.notify(
                    product=product,
                    retailer=retailer,
                    price=price,
                    original_price=original_price,
                    url=url,
                    score=score,
                    recommendation=recommendation,
                    reasoning=reasoning,
                )

                if success:
                    success_count += 1
                    logger.info(f"Notification sent via {method_name}")
                else:
                    logger.warning(f"Notification failed via {method_name}")

            except Exception as e:
                logger.error(
                    f"Error sending notification via {method_name}: {e}",
                    exc_info=True,
                )

        # Mark deal as notified if at least one method succeeded
        if success_count > 0:
            try:
                self.db_manager.mark_deal_notified(deal_id)
                logger.info(f"Marked deal {deal_id} as notified")
            except Exception as e:
                logger.error(f"Failed to mark deal as notified: {e}")

            return True
        else:
            logger.warning("All notification methods failed")
            return False
