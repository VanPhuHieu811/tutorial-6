"""Factory for selecting a notification strategy based on technician preference."""

from domain.repair_job import NotificationPreference
from notification.strategy import (
    EmailNotificationStrategy,
    NotificationStrategy,
    PushNotificationStrategy,
)


def get_notification_strategy(
    preference: NotificationPreference,
) -> NotificationStrategy:
    """Return the concrete NotificationStrategy matching the given preference."""
    if preference == NotificationPreference.PUSH:
        return PushNotificationStrategy()
    if preference == NotificationPreference.EMAIL:
        return EmailNotificationStrategy()
    raise ValueError(f"Unsupported notification preference: {preference}")
