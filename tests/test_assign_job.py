"""Kiểm thử POST /jobs/{job_id}/assign theo spec_assign_job.md.

Phần giả lập (không phải code do AI sinh ra):
- Repository lưu trong bộ nhớ thay cho PostgreSQL.
- Dịch vụ thông báo giả, chỉ ghi lại các lần gửi.
- Middleware giả lập JWT: đọc header X-Role và gán request.state.user,
  vì đặc tả nói middleware JWT "đã có sẵn" nhưng dự án chưa có.
"""

import asyncio
from collections.abc import Awaitable, Callable
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI, Request, Response
from fastapi.testclient import TestClient

from api.job_router import AuthenticatedUser, UserRole, router
from domain.repair_job import Availability, JobStatus, RepairJob, Technician
from repository.job_repository import JobRepository, TechnicianRepository
from service.job_service import AssignJobService, NotificationService


class InMemoryJobRepository(JobRepository):
    def __init__(self, jobs: list[RepairJob]) -> None:
        self.jobs = {job.id: job for job in jobs}

    async def find_by_id(self, job_id: UUID) -> RepairJob | None:
        return self.jobs.get(job_id)

    async def update_assignee(
        self, job_id: UUID, assignee_id: UUID, status: JobStatus
    ) -> None:
        self.jobs[job_id].assignee_id = assignee_id
        self.jobs[job_id].status = status


class InMemoryTechnicianRepository(TechnicianRepository):
    def __init__(self, technicians: list[Technician]) -> None:
        self.by_email = {t.email: t for t in technicians}

    async def find_by_email(self, email: str) -> Technician | None:
        return self.by_email.get(email)


class RecordingNotifier(NotificationService):
    def __init__(self, fail: bool = False) -> None:
        self.sent: list[tuple[UUID, UUID]] = []
        self.fail = fail

    async def notify_job_assigned(self, technician: Technician, job: RepairJob) -> None:
        if self.fail:
            raise RuntimeError("FCM unavailable")
        self.sent.append((technician.id, job.id))


JOB_ID = uuid4()
FREE = Technician(uuid4(), "an@example.com", Availability.AVAILABLE)
BUSY = Technician(uuid4(), "binh@example.com", Availability.UNAVAILABLE)


def build_app(notifier: RecordingNotifier) -> tuple[FastAPI, InMemoryJobRepository]:
    app = FastAPI()
    jobs = InMemoryJobRepository([RepairJob(id=JOB_ID)])
    app.state.job_repository = jobs
    app.state.technician_repository = InMemoryTechnicianRepository([FREE, BUSY])
    app.state.notification_service = notifier

    @app.middleware("http")
    async def fake_jwt(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        role = request.headers.get("X-Role")
        if role is not None:
            request.state.user = AuthenticatedUser(uuid4(), UserRole(role))
        return await call_next(request)

    app.include_router(router)
    return app, jobs


@pytest.fixture
def notifier() -> RecordingNotifier:
    return RecordingNotifier()


@pytest.fixture
def setup(notifier: RecordingNotifier) -> tuple[TestClient, InMemoryJobRepository]:
    app, jobs = build_app(notifier)
    return TestClient(app), jobs


MANAGER = {"X-Role": "manager"}
TECHNICIAN = {"X-Role": "technician"}


def url(job_id: UUID = JOB_ID) -> str:
    return f"/jobs/{job_id}/assign"


# --- 200 -------------------------------------------------------------------


def test_200_assigns_job_and_sends_notification(
    setup: tuple[TestClient, InMemoryJobRepository], notifier: RecordingNotifier
) -> None:
    client, jobs = setup
    r = client.post(url(), json={"assignee_email": FREE.email}, headers=MANAGER)
    assert r.status_code == 200
    assert r.json() == {
        "job_id": str(JOB_ID),
        "assignee_email": FREE.email,
        "status": "assigned",
    }
    assert jobs.jobs[JOB_ID].assignee_id == FREE.id
    assert jobs.jobs[JOB_ID].status is JobStatus.ASSIGNED
    assert notifier.sent == [(FREE.id, JOB_ID)]


# --- 400 -------------------------------------------------------------------


def test_400_missing_body(setup: tuple[TestClient, InMemoryJobRepository]) -> None:
    client, _ = setup
    assert client.post(url(), headers=MANAGER).status_code == 400


def test_400_malformed_json(setup: tuple[TestClient, InMemoryJobRepository]) -> None:
    client, _ = setup
    r = client.post(
        url(),
        content="{not json",
        headers={**MANAGER, "Content-Type": "application/json"},
    )
    assert r.status_code == 400


def test_400_missing_field(setup: tuple[TestClient, InMemoryJobRepository]) -> None:
    client, _ = setup
    assert client.post(url(), json={}, headers=MANAGER).status_code == 400


# --- 401 / 403 -----------------------------------------------------------------


def test_401_no_user(setup: tuple[TestClient, InMemoryJobRepository]) -> None:
    client, _ = setup
    assert client.post(url(), json={"assignee_email": FREE.email}).status_code == 401


def test_403_technician_cannot_assign(
    setup: tuple[TestClient, InMemoryJobRepository], notifier: RecordingNotifier
) -> None:
    client, jobs = setup
    r = client.post(url(), json={"assignee_email": FREE.email}, headers=TECHNICIAN)
    assert r.status_code == 403
    assert jobs.jobs[JOB_ID].assignee_id is None
    assert notifier.sent == []


def test_403_checked_before_body(
    setup: tuple[TestClient, InMemoryJobRepository],
) -> None:
    client, _ = setup
    assert client.post(url(), headers=TECHNICIAN).status_code == 403


# --- 404 / 409 -----------------------------------------------------------------


def test_404_job_not_found(setup: tuple[TestClient, InMemoryJobRepository]) -> None:
    client, _ = setup
    r = client.post(url(uuid4()), json={"assignee_email": FREE.email}, headers=MANAGER)
    assert r.status_code == 404


def test_409_technician_not_found(
    setup: tuple[TestClient, InMemoryJobRepository],
) -> None:
    client, _ = setup
    r = client.post(url(), json={"assignee_email": "x@example.com"}, headers=MANAGER)
    assert r.status_code == 409


def test_409_technician_not_available(
    setup: tuple[TestClient, InMemoryJobRepository], notifier: RecordingNotifier
) -> None:
    client, jobs = setup
    r = client.post(url(), json={"assignee_email": BUSY.email}, headers=MANAGER)
    assert r.status_code == 409
    assert jobs.jobs[JOB_ID].assignee_id is None
    assert notifier.sent == []


# --- Thông báo không chặn response -------------------------------------------


def test_notification_is_scheduled_not_awaited() -> None:
    notifier = RecordingNotifier()
    service = AssignJobService(
        InMemoryJobRepository([RepairJob(id=JOB_ID)]),
        InMemoryTechnicianRepository([FREE]),
        notifier,
    )
    scheduled: list[Callable[[], Awaitable[None]]] = []

    result = asyncio.run(service.assign(JOB_ID, FREE.email, scheduled.append))

    # assign() đã trả kết quả nhưng thông báo chưa được gửi: chỉ được xếp lịch.
    assert result.status is JobStatus.ASSIGNED
    assert notifier.sent == []
    assert len(scheduled) == 1

    asyncio.run(scheduled[0]())
    assert notifier.sent == [(FREE.id, JOB_ID)]


def test_failed_notification_does_not_fail_request() -> None:
    app, _ = build_app(RecordingNotifier(fail=True))
    client = TestClient(app)
    r = client.post(url(), json={"assignee_email": FREE.email}, headers=MANAGER)
    assert r.status_code == 200


# --- Chỗ đặc tả chưa quy định -------------------------------------------------


def test_gap_invalid_job_id_in_path_returns_422(
    setup: tuple[TestClient, InMemoryJobRepository],
) -> None:
    client, _ = setup
    r = client.post(
        "/jobs/khong-phai-uuid/assign",
        json={"assignee_email": FREE.email},
        headers=MANAGER,
    )
    assert r.status_code == 422
