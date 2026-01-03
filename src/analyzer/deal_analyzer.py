"""Deal analyzer for evaluating prices using LLM."""

import logging
import re
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from dataclasses import dataclass

import numpy as np

from src.database.manager import DatabaseManager
from src.analyzer.llm_client import LLMClient
from src.analyzer.prompts import format_deal_prompt

logger = logging.getLogger(__name__)


@dataclass
class DealAnalysis:
    """Result of deal analysis."""

    score: int
    recommendation: str
    reasoning: str
    raw_response: str


class DealAnalyzer:
    """Analyzer for evaluating product deals using historical data and LLM."""

    def __init__(
        self,
        db_manager: DatabaseManager,
        llm_client: LLMClient,
        min_history_days: int = 7,
        deal_threshold_percent: float = 15.0,
    ):
        """
        Initialize deal analyzer.

        Args:
            db_manager: Database manager instance
            llm_client: LLM client instance
            min_history_days: Minimum days of history required for analysis
            deal_threshold_percent: Percentage off average to consider a deal
        """
        self.db_manager = db_manager
        self.llm_client = llm_client
        self.min_history_days = min_history_days
        self.deal_threshold_percent = deal_threshold_percent

    def analyze_price(
        self,
        product_id: int,
        retailer: str,
        current_price: float,
        in_stock: bool,
    ) -> Optional[DealAnalysis]:
        """
        Analyze if current price is a good deal.

        Args:
            product_id: Product ID
            retailer: Retailer name
            current_price: Current price
            in_stock: Stock availability

        Returns:
            DealAnalysis if analysis succeeds, None otherwise
        """
        # Get product details
        session = self.db_manager.get_session()
        try:
            from src.database.models import Product

            product = session.query(Product).filter_by(id=product_id).first()
            if not product:
                logger.error(f"Product {product_id} not found")
                return None

            product_name = product.display_name
        finally:
            session.close()

        # Get price statistics
        stats_30d = self.db_manager.get_price_statistics(product_id, retailer, days=30)
        stats_7d = self.db_manager.get_price_statistics(product_id, retailer, days=7)
        stats_all = self.db_manager.get_price_statistics(product_id, retailer, days=365)

        # Check if we have enough history
        if stats_30d["count"] < self.min_history_days:
            logger.info(
                f"Insufficient price history ({stats_30d['count']} days, need {self.min_history_days})"
            )
            return None

        # Calculate trend
        trend = self._calculate_trend(product_id, retailer)

        # Check if price meets preliminary threshold
        avg_30d = stats_30d["average"]
        discount_percent = ((avg_30d - current_price) / avg_30d) * 100

        if discount_percent < self.deal_threshold_percent:
            logger.debug(
                f"Price ${current_price} not a deal ({discount_percent:.1f}% off, "
                f"need {self.deal_threshold_percent}%)"
            )
            return None

        # Get days since last deal
        days_since_deal = self._days_since_last_deal(product_id, retailer)

        # Format prompt
        low_date = stats_all["min_date"].strftime("%Y-%m-%d") if stats_all["min_date"] else "N/A"
        current_month = datetime.now().strftime("%B")

        prompt = format_deal_prompt(
            product_name=product_name,
            retailer=retailer,
            current_price=current_price,
            in_stock=in_stock,
            avg_7d=stats_7d["average"] or current_price,
            avg_30d=avg_30d,
            all_time_low=stats_all["min"] or current_price,
            all_time_high=stats_all["max"] or current_price,
            low_date=low_date,
            trend=trend,
            current_month=current_month,
            days_since_deal=days_since_deal,
        )

        # Get LLM analysis
        try:
            logger.info(f"Requesting LLM analysis for {product_name} at ${current_price}")
            response = self.llm_client.generate(prompt)
            analysis = self._parse_llm_response(response)

            if analysis:
                logger.info(
                    f"LLM analysis complete: score={analysis.score}, "
                    f"recommendation={analysis.recommendation}"
                )
            else:
                logger.warning("Failed to parse LLM response")

            return analysis

        except Exception as e:
            logger.error(f"Error during LLM analysis: {e}", exc_info=True)
            return None

    def _calculate_trend(self, product_id: int, retailer: str, days: int = 30) -> str:
        """
        Calculate price trend over recent history.

        Args:
            product_id: Product ID
            retailer: Retailer name
            days: Days to analyze

        Returns:
            "rising", "falling", or "stable"
        """
        prices = self.db_manager.get_price_history(product_id, retailer, days)

        if len(prices) < 3:
            return "stable"

        # Simple linear regression to determine trend
        price_values = np.array([p.price for p in reversed(prices)])
        x = np.arange(len(price_values))

        # Calculate slope
        slope = np.polyfit(x, price_values, 1)[0]

        # Classify trend
        if slope > 0.5:
            return "rising"
        elif slope < -0.5:
            return "falling"
        else:
            return "stable"

    def _days_since_last_deal(self, product_id: int, retailer: str) -> int:
        """
        Calculate days since last good deal.

        Args:
            product_id: Product ID
            retailer: Retailer name

        Returns:
            Number of days since last deal (999 if never)
        """
        deal = self.db_manager.get_recent_deal(product_id, retailer, hours=24 * 90)

        if deal:
            days = (datetime.utcnow() - deal.created_at).days
            return days
        else:
            return 999  # No recent deals

    def _parse_llm_response(self, response: str) -> Optional[DealAnalysis]:
        """
        Parse LLM response into structured format.

        Expected format:
        Score: 8
        Recommendation: BUY NOW
        Reasoning: This is a great deal because...

        Args:
            response: Raw LLM response text

        Returns:
            DealAnalysis if parsing succeeds, None otherwise
        """
        try:
            # Extract score
            score_match = re.search(r"Score:\s*(\d+)", response, re.IGNORECASE)
            if not score_match:
                logger.warning("Could not find 'Score:' in LLM response")
                return None
            score = int(score_match.group(1))

            # Validate score range
            if not (1 <= score <= 10):
                logger.warning(f"Score {score} out of range (1-10)")
                score = max(1, min(10, score))

            # Extract recommendation
            recommendation_match = re.search(
                r"Recommendation:\s*(BUY NOW|GOOD DEAL|WAIT|SKIP)",
                response,
                re.IGNORECASE,
            )
            if not recommendation_match:
                logger.warning("Could not find 'Recommendation:' in LLM response")
                recommendation = "UNKNOWN"
            else:
                recommendation = recommendation_match.group(1).upper()

            # Extract reasoning
            reasoning_match = re.search(
                r"Reasoning:\s*(.+)", response, re.IGNORECASE | re.DOTALL
            )
            if not reasoning_match:
                logger.warning("Could not find 'Reasoning:' in LLM response")
                reasoning = "No reasoning provided"
            else:
                reasoning = reasoning_match.group(1).strip()
                # Clean up reasoning (take first paragraph)
                reasoning = reasoning.split("\n\n")[0].strip()

            return DealAnalysis(
                score=score,
                recommendation=recommendation,
                reasoning=reasoning,
                raw_response=response,
            )

        except Exception as e:
            logger.error(f"Error parsing LLM response: {e}", exc_info=True)
            logger.debug(f"Raw response: {response}")
            return None
