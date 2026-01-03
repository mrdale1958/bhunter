"""Notification module for alerting users about deals."""

from src.notifier.console_notifier import ConsoleNotifier
from src.notifier.email_notifier import EmailNotifier
from src.notifier.manager import NotificationManager

__all__ = ["ConsoleNotifier", "EmailNotifier", "NotificationManager"]
