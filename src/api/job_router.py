"""HTTP routes for repair jobs."""

from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from enum import StrEnum
from typing import Annotated, Any
from uuid import UUID

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Request,
    Response,
    status,
)
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from pydantic import BaseModel, Field

from domain.repair_job import JobStatus
from notification.strategy import NotificationStrategy
from repository.job_repository import JobRepository, TechnicianRepository
from service.job_service import (
    AssignJobService,
    JobNotFoundError,
    TechnicianUnavailableError,
)


class BodyValidationAs400Route(APIRoute):
    """Report a missing or malformed request body as 400 instead of FastAPI's default 422."""

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handler = super().get_route_handler()

        async def route_handler(request: Request) -> Response:
            try:
                return await handler(request)
            except RequestValidationError as exc:
                errors = exc.errors()
                if any(error["loc"] and error["loc"][0] == "body" for error in errors):
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=jsonable_encoder(errors),
                    ) from exc
                raise

        return route_handler


router = APIRouter(prefix="/jobs", tags=["jobs"], route_class=BodyValidationAs400Route)


# --- Auth -------------------------------------------------------------------


class UserRole(StrEnum):
    MANAGER = "manager"
    TECHNICIAN = "technician"


@dataclass(frozen=True, slots=True)
class AuthenticatedUser:
    id: UUID
    role: UserRole


def get_current_user(request: Request) -> AuthenticatedUser:
    """Return the caller identified by the JWT middleware (stored on request.state.user)."""
    user: AuthenticatedUser | None = getattr(request.state, "user", None)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated"
        )
    return user


def require_manager(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> AuthenticatedUser:
    if user.role != UserRole.MANAGER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Manager role required"
        )
    return user


# --- Dependency providers ----------------------------------------------------
# Implementations are attached to app.state at startup (app-scoped, not module globals),
# and can be swapped in tests via app.dependency_overrides.


def get_job_repository(request: Request) -> JobRepository:
    job_repository: JobRepository = request.app.state.job_repository
    return job_repository


def get_technician_repository(request: Request) -> TechnicianRepository:
    technician_repository: TechnicianRepository = (
        request.app.state.technician_repository
    )
    return technician_repository


def get_notification_strategy(request: Request) -> NotificationStrategy:
    notification_strategy: NotificationStrategy = (
        request.app.state.notification_strategy
    )
    return notification_strategy


def get_assign_job_service(
    job_repository: Annotated[JobRepository, Depends(get_job_repository)],
    technician_repository: Annotated[
        TechnicianRepository, Depends(get_technician_repository)
    ],
    notification_strategy: Annotated[
        NotificationStrategy, Depends(get_notification_strategy)
    ],
) -> AssignJobService:
    return AssignJobService(
        job_repository, technician_repository, notification_strategy
    )


# --- Schemas -----------------------------------------------------------------


class AssignJobRequest(BaseModel):
    assignee_email: str = Field(
        min_length=3, max_length=254, pattern=r"^[^@\s]+@[^@\s]+$"
    )


class AssignJobResponse(BaseModel):
    job_id: UUID
    assignee_email: str
    status: JobStatus


# --- Routes ------------------------------------------------------------------


@router.post(
    "/{job_id}/assign",
    response_model=AssignJobResponse,
    responses={
        400: {"description": "Request body missing or malformed"},
        403: {"description": "Caller is not a manager"},
        404: {"description": "Job not found"},
        409: {"description": "Technician not found or not available"},
    },
)
async def assign_job(
    job_id: UUID,
    body: AssignJobRequest,
    background_tasks: BackgroundTasks,
    _manager: Annotated[AuthenticatedUser, Depends(require_manager)],
    service: Annotated[AssignJobService, Depends(get_assign_job_service)],
) -> AssignJobResponse:
    try:
        result = await service.assign(
            job_id, body.assignee_email, background_tasks.add_task
        )
    except JobNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
    except TechnicianUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from exc

    return AssignJobResponse(
        job_id=result.job_id, assignee_email=result.assignee_email, status=result.status
    )
