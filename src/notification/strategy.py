"""Notification strategy abstraction and concrete channel implementations."""

import logging
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)


class NotificationStrategy(ABC):
    """Abstract strategy defining the notification delivery contract."""

    @abstractmethod
    def send(self, recipient: str, message: str) -> None:
        """Send a notification message to the given recipient."""


class PushNotificationStrategy(NotificationStrategy):
    """Concrete strategy that delivers notifications via push messaging."""

    def send(self, recipient: str, message: str) -> None:
        """Send a push notification to the recipient."""
        logger.info("Sending PUSH notification to %s: %s", recipient, message)


class EmailNotificationStrategy(NotificationStrategy):
    """Concrete strategy that delivers notifications via email."""

    def send(self, recipient: str, message: str) -> None:
        """Send an email notification to the recipient."""
        logger.info("Sending EMAIL notification to %s: %s", recipient, message)
