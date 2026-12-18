"""SQLite job storage for local integration tests."""

import sqlite3
from uuid import UUID

from domain.repair_job import JobStatus, RepairJob
from repository.job_repository import JobRepository


class SQLiteJobRepository(JobRepository):
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._db = connection
        self._db.execute("""
            CREATE TABLE IF NOT EXISTS repair_jobs (
                id TEXT PRIMARY KEY NOT NULL,
                status TEXT NOT NULL,
                assignee_id TEXT
            )
        """)

    def add(self, job: RepairJob) -> None:
        with self._db:
            self._db.execute(
                "INSERT INTO repair_jobs (id, status, assignee_id) VALUES (?, ?, ?)",
                (
                    str(job.id),
                    job.status.value,
                    str(job.assignee_id) if job.assignee_id else None,
                ),
            )

    async def find_by_id(self, job_id: UUID) -> RepairJob | None:
        row = self._db.execute(
            "SELECT status, assignee_id FROM repair_jobs WHERE id = ?", (str(job_id),)
        ).fetchone()
        if row is None:
            return None
        status, assignee_id = row
        return RepairJob(
            id=job_id,
            status=JobStatus(status),
            assignee_id=UUID(assignee_id) if assignee_id else None,
        )

    async def update_assignee(
        self, job_id: UUID, assignee_id: UUID, status: JobStatus
    ) -> None:
        with self._db:
            self._db.execute(
                "UPDATE repair_jobs SET assignee_id = ?, status = ? WHERE id = ?",
                (str(assignee_id), status.value, str(job_id)),
            )
