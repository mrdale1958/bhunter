"""Email notifier for sending deal alerts via SMTP."""

import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional

from src.database.models import Product

logger = logging.getLogger(__name__)


class EmailNotifier:
    """Notifier that sends deal alerts via email."""

    def __init__(
        self,
        smtp_server: str,
        smtp_port: int,
        from_address: str,
        to_address: str,
        password: Optional[str],
    ):
        """
        Initialize email notifier.

        Args:
            smtp_server: SMTP server hostname
            smtp_port: SMTP server port
            from_address: Sender email address
            to_address: Recipient email address
            password: Email password (App Password for Gmail)
        """
        self.name = "Email"
        self.smtp_server = smtp_server
        self.smtp_port = smtp_port
        self.from_address = from_address
        self.to_address = to_address
        self.password = password

        # Validate configuration
        if not all([smtp_server, smtp_port, from_address, to_address]):
            logger.warning("Email notifier not fully configured")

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
        Send notification via email.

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
            True if email sent successfully, False otherwise
        """
        if not self.password:
            logger.warning("Email password not configured, skipping email notification")
            return False

        try:
            subject = f"Deal Alert: {product.name} - ${price:.2f} (Score: {score}/10)"
            body = self._create_email_body(
                product, retailer, price, original_price, url, score, recommendation, reasoning
            )

            self._send_email(subject, body)
            logger.info(f"Email notification sent to {self.to_address}")
            return True

        except Exception as e:
            logger.error(f"Failed to send email notification: {e}", exc_info=True)
            return False

    def _create_email_body(
        self,
        product: Product,
        retailer: str,
        price: float,
        original_price: Optional[float],
        url: str,
        score: int,
        recommendation: str,
        reasoning: str,
    ) -> str:
        """Create HTML email body."""
        # Calculate savings if applicable
        savings_html = ""
        if original_price and original_price > price:
            savings = original_price - price
            savings_percent = (savings / original_price) * 100
            savings_html = f"""
            <p style="margin: 5px 0;">
                <strong>Original Price:</strong> <span style="text-decoration: line-through;">${original_price:.2f}</span>
            </p>
            <p style="margin: 5px 0;">
                <strong>Savings:</strong> <span style="color: #27ae60; font-weight: bold;">${savings:.2f} ({savings_percent:.0f}% off)</span>
            </p>
            """

        # Score color
        if score >= 9:
            score_color = "#27ae60"  # Green
        elif score >= 7:
            score_color = "#f39c12"  # Orange
        else:
            score_color = "#e74c3c"  # Red

        html = f"""
        <html>
            <head>
                <style>
                    body {{
                        font-family: Arial, sans-serif;
                        line-height: 1.6;
                        color: #333;
                    }}
                    .container {{
                        max-width: 600px;
                        margin: 0 auto;
                        padding: 20px;
                        background-color: #f9f9f9;
                        border: 1px solid #ddd;
                        border-radius: 5px;
                    }}
                    .header {{
                        background-color: #3498db;
                        color: white;
                        padding: 15px;
                        text-align: center;
                        border-radius: 5px 5px 0 0;
                        margin: -20px -20px 20px -20px;
                    }}
                    .product-info {{
                        background-color: white;
                        padding: 15px;
                        border-radius: 5px;
                        margin-bottom: 15px;
                    }}
                    .price {{
                        font-size: 32px;
                        color: #27ae60;
                        font-weight: bold;
                    }}
                    .score {{
                        font-size: 24px;
                        color: {score_color};
                        font-weight: bold;
                    }}
                    .recommendation {{
                        background-color: #fff3cd;
                        padding: 10px;
                        border-left: 4px solid #f39c12;
                        margin: 15px 0;
                    }}
                    .reasoning {{
                        background-color: #e8f4f8;
                        padding: 15px;
                        border-radius: 5px;
                        font-style: italic;
                    }}
                    .button {{
                        display: inline-block;
                        background-color: #3498db;
                        color: white;
                        padding: 12px 24px;
                        text-decoration: none;
                        border-radius: 5px;
                        margin-top: 15px;
                    }}
                    .footer {{
                        text-align: center;
                        margin-top: 20px;
                        color: #7f8c8d;
                        font-size: 12px;
                    }}
                </style>
            </head>
            <body>
                <div class="container">
                    <div class="header">
                        <h1 style="margin: 0;">🎯 Bargain Alert!</h1>
                    </div>

                    <div class="product-info">
                        <h2 style="margin-top: 0; color: #2c3e50;">{product.display_name}</h2>
                        <p style="margin: 5px 0;"><strong>Retailer:</strong> {retailer}</p>

                        <p style="margin: 15px 0;">
                            <span class="price">${price:.2f}</span>
                        </p>
                        {savings_html}
                    </div>

                    <div class="recommendation">
                        <p style="margin: 5px 0;"><strong>Quality Score:</strong> <span class="score">{score}/10</span></p>
                        <p style="margin: 5px 0;"><strong>Recommendation:</strong> {recommendation}</p>
                    </div>

                    <div class="reasoning">
                        <strong>Analysis:</strong><br>
                        {reasoning}
                    </div>

                    <div style="text-align: center;">
                        <a href="{url}" class="button">View Product →</a>
                    </div>

                    <div class="footer">
                        <p>Generated by Bargain Hunter AI Agent</p>
                        <p>This is an automated notification based on price analysis</p>
                    </div>
                </div>
            </body>
        </html>
        """

        return html

    def _send_email(self, subject: str, html_body: str) -> None:
        """
        Send email via SMTP.

        Args:
            subject: Email subject
            html_body: HTML email body
        """
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = self.from_address
        msg["To"] = self.to_address

        # Create plain text version as fallback
        plain_text = f"""
Deal Alert!

{subject}

View this email in HTML for the full formatted alert.
        """

        # Attach both plain text and HTML versions
        part1 = MIMEText(plain_text, "plain")
        part2 = MIMEText(html_body, "html")
        msg.attach(part1)
        msg.attach(part2)

        # Send email
        with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
            server.starttls()
            server.login(self.from_address, self.password)
            server.sendmail(self.from_address, self.to_address, msg.as_string())
