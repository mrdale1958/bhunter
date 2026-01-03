"""Console notifier for displaying deal alerts."""

import logging
from datetime import datetime
from typing import Optional

from colorama import init, Fore, Back, Style

from src.database.models import Product

# Initialize colorama
init(autoreset=True)

logger = logging.getLogger(__name__)


class ConsoleNotifier:
    """Notifier that displays alerts in the console with color formatting."""

    def __init__(self):
        """Initialize console notifier."""
        self.name = "Console"

    def notify(
        self,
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
        Send notification to console.

        Args:
            product: Product instance
            retailer: Retailer name
            price: Current price
            original_price: Original price if on sale
            url: Product URL
            score: Quality score (1-10)
            recommendation: LLM recommendation
            reasoning: LLM reasoning

        Returns:
            True if notification sent successfully
        """
        try:
            self._print_deal_alert(
                product, retailer, price, original_price, url, score, recommendation, reasoning
            )
            return True
        except Exception as e:
            logger.error(f"Console notification failed: {e}", exc_info=True)
            return False

    def _print_deal_alert(
        self,
        product: Product,
        retailer: str,
        price: float,
        original_price: Optional[float],
        url: str,
        score: int,
        recommendation: str,
        reasoning: str,
    ) -> None:
        """Print formatted deal alert to console."""
        # Header
        print("\n" + "=" * 80)
        print(f"{Back.GREEN}{Fore.BLACK} DEAL ALERT {Style.RESET_ALL}")
        print("=" * 80)

        # Product info
        print(f"\n{Fore.CYAN}Product:{Style.RESET_ALL} {product.display_name}")
        print(f"{Fore.CYAN}Retailer:{Style.RESET_ALL} {retailer}")

        # Price info
        if original_price and original_price > price:
            savings = original_price - price
            savings_percent = (savings / original_price) * 100
            print(
                f"{Fore.CYAN}Price:{Style.RESET_ALL} "
                f"{Fore.GREEN}${price:.2f}{Style.RESET_ALL} "
                f"(was ${original_price:.2f}, save ${savings:.2f} / {savings_percent:.0f}%)"
            )
        else:
            print(f"{Fore.CYAN}Price:{Style.RESET_ALL} {Fore.GREEN}${price:.2f}{Style.RESET_ALL}")

        # Score and recommendation
        score_color = self._get_score_color(score)
        print(
            f"{Fore.CYAN}Quality Score:{Style.RESET_ALL} "
            f"{score_color}{score}/10{Style.RESET_ALL}"
        )
        print(f"{Fore.CYAN}Recommendation:{Style.RESET_ALL} {Fore.YELLOW}{recommendation}{Style.RESET_ALL}")

        # Reasoning
        print(f"\n{Fore.CYAN}Analysis:{Style.RESET_ALL}")
        print(f"  {reasoning}")

        # URL
        print(f"\n{Fore.CYAN}Link:{Style.RESET_ALL} {url}")

        # Timestamp
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"\n{Fore.WHITE}{Style.DIM}Notified at: {timestamp}{Style.RESET_ALL}")

        print("=" * 80 + "\n")

    def _get_score_color(self, score: int) -> str:
        """
        Get color for score display.

        Args:
            score: Quality score (1-10)

        Returns:
            Colorama color code
        """
        if score >= 9:
            return Fore.GREEN + Style.BRIGHT
        elif score >= 7:
            return Fore.GREEN
        elif score >= 5:
            return Fore.YELLOW
        else:
            return Fore.RED
