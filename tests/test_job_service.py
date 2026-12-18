"""Unit tests for AssignJobService, NotificationStrategy implementations, and factory."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from domain.repair_job import (
    Availability,
    JobStatus,
    NotificationPreference,
    RepairJob,
    Technician,
)
from notification.factory import get_notification_strategy
from notification.strategy import (
    EmailNotificationStrategy,
    NotificationStrategy,
    PushNotificationStrategy,
)
from repository.job_repository import JobRepository, TechnicianRepository
from service.job_service import (
    AssignJobService,
    JobNotFoundError,
    TechnicianUnavailableError,
)


@pytest.fixture
def mock_job_repository() -> MagicMock:
    repo = MagicMock(spec=JobRepository)
    repo.find_by_id = AsyncMock()
    repo.update_assignee = AsyncMock()
    return repo


@pytest.fixture
def mock_technician_repository() -> MagicMock:
    repo = MagicMock(spec=TechnicianRepository)
    repo.find_by_email = AsyncMock()
    return repo


@pytest.fixture
def mock_notifier() -> MagicMock:
    return MagicMock(spec=NotificationStrategy)


@pytest.fixture
def sample_job() -> RepairJob:
    return RepairJob(id=uuid4(), status=JobStatus.OPEN)


@pytest.fixture
def sample_technician() -> Technician:
    return Technician(
        id=uuid4(),
        email="tech@example.com",
        availability=Availability.AVAILABLE,
        notification_preference=NotificationPreference.PUSH,
    )


def test_assign_job_service_assigns_and_schedules_notification(
    mock_job_repository: MagicMock,
    mock_technician_repository: MagicMock,
    mock_notifier: MagicMock,
    sample_job: RepairJob,
    sample_technician: Technician,
) -> None:
    mock_job_repository.find_by_id.return_value = sample_job
    mock_technician_repository.find_by_email.return_value = sample_technician
    service = AssignJobService(
        mock_job_repository, mock_technician_repository, mock_notifier
    )
    scheduled: list[Callable[[], Awaitable[None]]] = []

    result = asyncio.run(
        service.assign(sample_job.id, sample_technician.email, scheduled.append)
    )

    assert result.job_id == sample_job.id
    assert result.assignee_email == sample_technician.email
    assert result.status is JobStatus.ASSIGNED
    mock_job_repository.update_assignee.assert_awaited_once_with(
        sample_job.id, sample_technician.id, JobStatus.ASSIGNED
    )
    assert len(scheduled) == 1
    asyncio.run(scheduled[0]())
    mock_notifier.send.assert_called_once_with(
        sample_technician.email,
        f"You have been assigned repair job {sample_job.id}.",
    )


def test_assign_job_service_raises_when_job_not_found(
    mock_job_repository: MagicMock,
    mock_technician_repository: MagicMock,
    mock_notifier: MagicMock,
) -> None:
    mock_job_repository.find_by_id.return_value = None
    service = AssignJobService(
        mock_job_repository, mock_technician_repository, mock_notifier
    )
    scheduled: list[Callable[[], Awaitable[None]]] = []

    with pytest.raises(JobNotFoundError):
        asyncio.run(service.assign(uuid4(), "tech@example.com", scheduled.append))

    mock_notifier.send.assert_not_called()
    assert scheduled == []


def test_assign_job_service_raises_when_technician_unavailable(
    mock_job_repository: MagicMock,
    mock_technician_repository: MagicMock,
    mock_notifier: MagicMock,
    sample_job: RepairJob,
) -> None:
    unavailable_tech = Technician(
        id=uuid4(),
        email="busy@example.com",
        availability=Availability.UNAVAILABLE,
        notification_preference=NotificationPreference.EMAIL,
    )
    mock_job_repository.find_by_id.return_value = sample_job
    mock_technician_repository.find_by_email.return_value = unavailable_tech
    service = AssignJobService(
        mock_job_repository, mock_technician_repository, mock_notifier
    )
    scheduled: list[Callable[[], Awaitable[None]]] = []

    with pytest.raises(TechnicianUnavailableError):
        asyncio.run(
            service.assign(sample_job.id, unavailable_tech.email, scheduled.append)
        )

    mock_notifier.send.assert_not_called()
    assert scheduled == []


def test_push_notification_strategy_sends_push_message(
    caplog: pytest.LogCaptureFixture,
) -> None:
    strategy = PushNotificationStrategy()
    with caplog.at_level(logging.INFO):
        strategy.send("an@example.com", "Job assigned")

    assert "PUSH" in caplog.text
    assert "an@example.com" in caplog.text
    assert "Job assigned" in caplog.text


def test_email_notification_strategy_sends_email_message(
    caplog: pytest.LogCaptureFixture,
) -> None:
    strategy = EmailNotificationStrategy()
    with caplog.at_level(logging.INFO):
        strategy.send("binh@example.com", "Job assigned")

    assert "EMAIL" in caplog.text
    assert "binh@example.com" in caplog.text
    assert "Job assigned" in caplog.text


def test_factory_returns_push_strategy_for_push_preference() -> None:
    strategy = get_notification_strategy(NotificationPreference.PUSH)
    assert isinstance(strategy, PushNotificationStrategy)
    assert isinstance(strategy, NotificationStrategy)


def test_factory_returns_email_strategy_for_email_preference() -> None:
    strategy = get_notification_strategy(NotificationPreference.EMAIL)
    assert isinstance(strategy, EmailNotificationStrategy)
    assert isinstance(strategy, NotificationStrategy)


def test_factory_raises_for_unsupported_preference() -> None:
    with pytest.raises(ValueError, match="Unsupported notification preference"):
        get_notification_strategy("SMS")  # type: ignore[arg-type]
