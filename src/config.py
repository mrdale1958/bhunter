"""Configuration loader for the application."""

import os
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional

import yaml
from dotenv import load_dotenv

logger = logging.getLogger(__name__)


class Config:
    """Application configuration manager."""

    def __init__(self, config_path: Optional[str] = None):
        """
        Initialize configuration.

        Args:
            config_path: Path to config.yaml file (optional)
        """
        # Load environment variables
        load_dotenv()

        # Set default config path
        if config_path is None:
            config_path = os.path.join("config", "config.yaml")

        self.config_path = config_path
        self.config_data = self._load_config()
        self._validate_config()

        logger.info(f"Configuration loaded from {config_path}")

    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from YAML file."""
        config_file = Path(self.config_path)

        if not config_file.exists():
            raise FileNotFoundError(
                f"Configuration file not found: {self.config_path}\n"
                f"Please copy config/config.yaml.example to config/config.yaml and edit it."
            )

        try:
            with open(config_file, "r") as f:
                config = yaml.safe_load(f)
                return config or {}
        except yaml.YAMLError as e:
            raise ValueError(f"Failed to parse configuration file: {e}")

    def _validate_config(self) -> None:
        """Validate required configuration fields."""
        required_sections = ["database", "llm", "scheduler", "collectors", "notifications", "analysis"]

        for section in required_sections:
            if section not in self.config_data:
                raise ValueError(f"Missing required configuration section: {section}")

        # Validate database path
        if "path" not in self.config_data["database"]:
            raise ValueError("Missing database.path in configuration")

        # Validate LLM settings
        llm = self.config_data["llm"]
        if "model_path" not in llm:
            raise ValueError("Missing llm.model_path in configuration")

        logger.debug("Configuration validation passed")

    def get(self, key: str, default: Any = None) -> Any:
        """
        Get configuration value by dot-notation key.

        Args:
            key: Configuration key (e.g., 'database.path')
            default: Default value if key not found

        Returns:
            Configuration value
        """
        keys = key.split(".")
        value = self.config_data

        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default

        return value

    def get_env(self, key: str, default: Optional[str] = None) -> Optional[str]:
        """
        Get value from environment variable.

        Args:
            key: Environment variable name
            default: Default value if not found

        Returns:
            Environment variable value
        """
        return os.getenv(key, default)

    # Convenience properties for common config values
    @property
    def database_path(self) -> str:
        """Get database file path."""
        return self.get("database.path", "data/bargains.db")

    @property
    def llm_model_path(self) -> str:
        """Get LLM model path."""
        return self.get("llm.model_path")

    @property
    def llm_temperature(self) -> float:
        """Get LLM temperature."""
        return self.get("llm.temperature", 0.3)

    @property
    def llm_max_tokens(self) -> int:
        """Get LLM max tokens."""
        return self.get("llm.max_tokens", 300)

    @property
    def check_interval_hours(self) -> int:
        """Get check interval in hours."""
        return self.get("scheduler.check_interval_hours", 12)

    @property
    def stagger_delay_seconds(self) -> int:
        """Get stagger delay between collectors in seconds."""
        return self.get("scheduler.stagger_delay_seconds", 30)

    @property
    def enabled_collectors(self) -> List[str]:
        """Get list of enabled collectors."""
        return self.get("collectors.enabled", [])

    @property
    def collector_timeout(self) -> int:
        """Get collector timeout in seconds."""
        return self.get("collectors.timeout_seconds", 30)

    @property
    def collector_max_retries(self) -> int:
        """Get collector max retries."""
        return self.get("collectors.max_retries", 3)

    @property
    def user_agent(self) -> str:
        """Get user agent string."""
        return self.get("collectors.user_agent", "Mozilla/5.0 (compatible; BargainHunter/1.0)")

    @property
    def notifications_enabled(self) -> bool:
        """Check if notifications are enabled."""
        return self.get("notifications.enabled", True)

    @property
    def notification_methods(self) -> List[str]:
        """Get enabled notification methods."""
        return self.get("notifications.methods", ["console"])

    @property
    def notification_threshold_score(self) -> int:
        """Get notification threshold score."""
        return self.get("notifications.threshold_score", 7)

    @property
    def notification_cooldown_hours(self) -> int:
        """Get notification cooldown in hours."""
        return self.get("notifications.cooldown_hours", 24)

    @property
    def quiet_hours_start(self) -> str:
        """Get quiet hours start time."""
        return self.get("notifications.quiet_hours.start", "22:00")

    @property
    def quiet_hours_end(self) -> str:
        """Get quiet hours end time."""
        return self.get("notifications.quiet_hours.end", "08:00")

    @property
    def smtp_server(self) -> str:
        """Get SMTP server."""
        return self.get("email.smtp_server", "smtp.gmail.com")

    @property
    def smtp_port(self) -> int:
        """Get SMTP port."""
        return self.get("email.smtp_port", 587)

    @property
    def email_from(self) -> str:
        """Get sender email address."""
        return self.get("email.from_address", "")

    @property
    def email_to(self) -> str:
        """Get recipient email address."""
        return self.get("email.to_address", "")

    @property
    def email_password(self) -> Optional[str]:
        """Get email password from environment or config."""
        # Try environment variable first
        password = self.get_env("EMAIL_PASSWORD")
        if password:
            return password
        # Fall back to config (not recommended)
        return self.get("email.password")

    @property
    def min_history_days(self) -> int:
        """Get minimum days of price history needed for analysis."""
        return self.get("analysis.min_history_days", 7)

    @property
    def deal_threshold_percent(self) -> float:
        """Get deal threshold percentage."""
        return self.get("analysis.deal_threshold_percent", 15.0)


class ProductConfig:
    """Product configuration loader."""

    def __init__(self, products_path: Optional[str] = None):
        """
        Initialize product configuration.

        Args:
            products_path: Path to products.yaml file (optional)
        """
        if products_path is None:
            products_path = os.path.join("config", "products.yaml")

        self.products_path = products_path
        self.products = self._load_products()

        logger.info(f"Loaded {len(self.products)} product configurations")

    def _load_products(self) -> List[Dict[str, Any]]:
        """Load products from YAML file."""
        products_file = Path(self.products_path)

        if not products_file.exists():
            raise FileNotFoundError(
                f"Products file not found: {self.products_path}\n"
                f"Please copy config/products.yaml.example to config/products.yaml and edit it."
            )

        try:
            with open(products_file, "r") as f:
                data = yaml.safe_load(f)
                return data.get("products", [])
        except yaml.YAMLError as e:
            raise ValueError(f"Failed to parse products file: {e}")

    def get_all_products(self) -> List[Dict[str, Any]]:
        """Get all product configurations."""
        return self.products

    def get_product_variants(self) -> List[Dict[str, Any]]:
        """
        Expand products into individual variants.

        Returns:
            List of product variants with all combinations of color, size, sleeve
        """
        variants = []

        for product in self.products:
            name = product.get("name", "")
            style_number = product.get("style_number", "")
            colors = product.get("colors", [])
            sizes = product.get("sizes", [])
            sleeve_lengths = product.get("sleeve_lengths", [])
            target_price = product.get("target_price")

            # Generate all combinations
            for color in colors:
                for size in sizes:
                    for sleeve in sleeve_lengths:
                        variants.append({
                            "name": name,
                            "style_number": style_number,
                            "color": color,
                            "size": size,
                            "sleeve_length": sleeve,
                            "target_price": target_price,
                        })

        return variants
