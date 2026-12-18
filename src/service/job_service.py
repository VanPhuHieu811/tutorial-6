"""Service layer for assigning repair jobs to technicians."""

import logging
from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from uuid import UUID

from domain.repair_job import JobStatus, RepairJob, Technician
from repository.job_repository import JobRepository, TechnicianRepository

logger = logging.getLogger(__name__)

# Schedules a coroutine function to run after the current request completes,
# without awaiting it. FastAPI's `BackgroundTasks.add_task` satisfies this.
type ScheduleTask = Callable[[Callable[[], Awaitable[None]]], None]


class JobNotFoundError(Exception):
    def __init__(self, job_id: UUID) -> None:
        super().__init__(f"Job {job_id} not found")
        self.job_id = job_id


class TechnicianUnavailableError(Exception):
    def __init__(self, email: str, reason: str) -> None:
        super().__init__(f"Technician {email} {reason}")
        self.email = email


class NotificationService(ABC):
    @abstractmethod
    async def notify_job_assigned(self, technician: Technician, job: RepairJob) -> None:
        """Send a push notification telling the technician about the job."""


@dataclass(frozen=True, slots=True)
class AssignmentResult:
    job_id: UUID
    assignee_email: str
    status: JobStatus


class AssignJobService:
    def __init__(
        self,
        job_repository: JobRepository,
        technician_repository: TechnicianRepository,
        notification_service: NotificationService,
    ) -> None:
        self._jobs = job_repository
        self._technicians = technician_repository
        self._notifications = notification_service

    async def assign(
        self, job_id: UUID, assignee_email: str, schedule: ScheduleTask
    ) -> AssignmentResult:
        """Assign a job to an available technician.

        Raises:
            JobNotFoundError: the job does not exist.
            TechnicianUnavailableError: the technician does not exist or is not AVAILABLE.
        """
        job = await self._jobs.find_by_id(job_id)
        if job is None:
            raise JobNotFoundError(job_id)

        technician = await self._technicians.find_by_email(assignee_email)
        if technician is None:
            raise TechnicianUnavailableError(assignee_email, "not found")
        if not technician.is_available:
            raise TechnicianUnavailableError(assignee_email, "is not available")

        job.assign_to(technician)
        await self._jobs.update_assignee(job.id, technician.id, job.status)

        # Fire-and-forget: scheduled, never awaited here, so it cannot delay the response.
        async def notify() -> None:
            await self._notify_safely(technician, job)

        schedule(notify)

        return AssignmentResult(
            job_id=job.id, assignee_email=technician.email, status=job.status
        )

    async def _notify_safely(self, technician: Technician, job: RepairJob) -> None:
        # The assignment is already committed; a failed push must not surface as an error.
        try:
            await self._notifications.notify_job_assigned(technician, job)
        except Exception:
            logger.exception(
                "Failed to notify technician %s about job %s", technician.id, job.id
            )
