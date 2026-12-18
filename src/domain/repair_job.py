"""Domain models for repair jobs and the technicians assigned to them."""

from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID


class JobStatus(StrEnum):
    OPEN = "open"
    ASSIGNED = "assigned"


class Availability(StrEnum):
    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"


class NotificationPreference(StrEnum):
    PUSH = "PUSH"
    EMAIL = "EMAIL"


@dataclass(slots=True)
class Technician:
    id: UUID
    email: str
    availability: Availability
    notification_preference: NotificationPreference = NotificationPreference.PUSH

    @property
    def is_available(self) -> bool:
        return self.availability is Availability.AVAILABLE


@dataclass(slots=True)
class RepairJob:
    id: UUID
    status: JobStatus = JobStatus.OPEN
    assignee_id: UUID | None = None

    def assign_to(self, technician: Technician) -> None:
        self.assignee_id = technician.id
        self.status = JobStatus.ASSIGNED
