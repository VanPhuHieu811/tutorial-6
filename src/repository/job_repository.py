"""Repository abstractions for jobs and technicians.

Concrete implementations (e.g. PostgreSQL-backed) subclass these and are
injected into the service layer; the service never depends on a database.
"""

from abc import ABC, abstractmethod
from uuid import UUID

from domain.repair_job import JobStatus, RepairJob, Technician


class JobRepository(ABC):
    @abstractmethod
    async def find_by_id(self, job_id: UUID) -> RepairJob | None:
        """Return the job with the given id, or None if it does not exist."""

    @abstractmethod
    async def update_assignee(
        self, job_id: UUID, assignee_id: UUID, status: JobStatus
    ) -> None:
        """Persist the job's new assignee and status."""


class TechnicianRepository(ABC):
    @abstractmethod
    async def find_by_email(self, email: str) -> Technician | None:
        """Return the technician with the given email, or None if not found."""
