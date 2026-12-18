import asyncio
import sqlite3
from contextlib import closing
from pathlib import Path
from unittest.mock import Mock
from uuid import uuid4

from domain.repair_job import Availability, JobStatus, RepairJob, Technician
from notification.strategy import NotificationStrategy
from repository.job_repository import TechnicianRepository
from repository.sqlite_job_repository import SQLiteJobRepository
from service.job_service import AssignJobService


def test_assignment_persists_status(tmp_path: Path) -> None:
    database = tmp_path / "jobs.sqlite"
    job = RepairJob(id=uuid4(), status=JobStatus.OPEN)
    technician = Technician(uuid4(), "an@example.com", Availability.AVAILABLE)

    class LocalTechnicians(TechnicianRepository):
        async def find_by_email(self, email: str) -> Technician | None:
            return technician if email == technician.email else None

    with closing(sqlite3.connect(database)) as connection:
        jobs = SQLiteJobRepository(connection)
        jobs.add(job)
        service = AssignJobService(jobs, LocalTechnicians(), Mock(spec=NotificationStrategy))
        result = asyncio.run(service.assign(job.id, technician.email, lambda task: None))

    assert result.status is JobStatus.ASSIGNED

    # A separate connection sees only committed data.
    with closing(sqlite3.connect(database)) as reader:
        row = reader.execute(
            "SELECT assignee_id, status FROM repair_jobs WHERE id = ?", (str(job.id),)
        ).fetchone()

    assert row is not None
    assignee_id, persisted_status = row
    assert assignee_id == str(technician.id)
    assert persisted_status == JobStatus.ASSIGNED.value
