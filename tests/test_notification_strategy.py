"""Unit tests for PushNotificationStrategy and EmailNotificationStrategy."""

from unittest.mock import patch

import pytest

from notification.strategy import (
    EmailNotificationStrategy,
    NotificationStrategy,
    PushNotificationStrategy,
)


def test_push_strategy_sends_recipient_and_message_via_push_channel() -> None:
    strategy = PushNotificationStrategy()
    recipient = "an@example.com"
    message = "You have been assigned repair job 1234."

    with patch("notification.strategy.logger", autospec=True) as mock_logger:
        strategy.send(recipient, message)

    mock_logger.info.assert_called_once_with(
        "Sending PUSH notification to %s: %s",
        recipient,
        message,
    )
    assert len(mock_logger.mock_calls) == 1


def test_email_strategy_sends_recipient_and_message_via_email_channel() -> None:
    strategy = EmailNotificationStrategy()
    recipient = "binh@example.com"
    message = "You have been assigned repair job 5678."

    with patch("notification.strategy.logger", autospec=True) as mock_logger:
        strategy.send(recipient, message)

    mock_logger.info.assert_called_once_with(
        "Sending EMAIL notification to %s: %s",
        recipient,
        message,
    )
    assert len(mock_logger.mock_calls) == 1


def test_push_strategy_accepts_keyword_arguments_for_recipient_and_message() -> None:
    strategy = PushNotificationStrategy()
    recipient = "an@example.com"
    message = "Job 1234 assigned."

    with patch("notification.strategy.logger", autospec=True) as mock_logger:
        strategy.send(recipient=recipient, message=message)

    mock_logger.info.assert_called_once_with(
        "Sending PUSH notification to %s: %s",
        recipient,
        message,
    )
    assert len(mock_logger.mock_calls) == 1


def test_email_strategy_accepts_keyword_arguments_for_recipient_and_message() -> None:
    strategy = EmailNotificationStrategy()
    recipient = "binh@example.com"
    message = "Job 5678 assigned."

    with patch("notification.strategy.logger", autospec=True) as mock_logger:
        strategy.send(recipient=recipient, message=message)

    mock_logger.info.assert_called_once_with(
        "Sending EMAIL notification to %s: %s",
        recipient,
        message,
    )
    assert len(mock_logger.mock_calls) == 1


@pytest.mark.parametrize(
    ("recipient", "message"),
    [
        ("tech.push@example.com", "Urgent repair job assigned."),
        ("user+tag@example.com", ""),
        ("kythuat@example.com", "Đã giao công việc sửa chữa #42 (khẩn cấp)!"),
    ],
    ids=["standard-message", "empty-message", "unicode-and-special-chars"],
)
def test_push_strategy_preserves_recipient_and_message_payloads(
    recipient: str,
    message: str,
) -> None:
    strategy = PushNotificationStrategy()

    with patch("notification.strategy.logger", autospec=True) as mock_logger:
        strategy.send(recipient, message)

    mock_logger.info.assert_called_once_with(
        "Sending PUSH notification to %s: %s",
        recipient,
        message,
    )
    assert len(mock_logger.mock_calls) == 1


@pytest.mark.parametrize(
    ("recipient", "message"),
    [
        ("tech.email@example.com", "Urgent repair job assigned."),
        ("user+tag@example.com", ""),
        ("kythuat@example.com", "Đã giao công việc sửa chữa #42 (khẩn cấp)!"),
    ],
    ids=["standard-message", "empty-message", "unicode-and-special-chars"],
)
def test_email_strategy_preserves_recipient_and_message_payloads(
    recipient: str,
    message: str,
) -> None:
    strategy = EmailNotificationStrategy()

    with patch("notification.strategy.logger", autospec=True) as mock_logger:
        strategy.send(recipient, message)

    mock_logger.info.assert_called_once_with(
        "Sending EMAIL notification to %s: %s",
        recipient,
        message,
    )
    assert len(mock_logger.mock_calls) == 1


def test_push_strategy_implements_notification_strategy_contract() -> None:
    strategy = PushNotificationStrategy()

    assert isinstance(strategy, NotificationStrategy)


def test_email_strategy_implements_notification_strategy_contract() -> None:
    strategy = EmailNotificationStrategy()

    assert isinstance(strategy, NotificationStrategy)
