"""Tasks & to-do REST endpoints (FR-PA-07, FR-PA-08)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit_event
from app.core.auth import get_current_user
from app.core.authz import AuthorizationError
from app.core.database import get_db_session
from app.core.tasks_service import create_task, delete_task, list_tasks, update_task
from app.models.schemas import TaskCreateRequest, TaskResponse, TaskStatus, TaskUpdateRequest
from app.models.user import User

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.get("", response_model=list[TaskResponse])
async def get_tasks(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    status_filter: Annotated[TaskStatus | None, Query(alias="status")] = None,
) -> list[TaskResponse]:
    """List all tasks owned by the authenticated user."""
    items = await list_tasks(session, user_id=current_user.id, status_filter=status_filter)
    return [TaskResponse.model_validate(item) for item in items]


@router.post("", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
async def create_user_task(
    payload: TaskCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> TaskResponse:
    """Create a task or subtask scoped to the authenticated user."""
    try:
        task = await create_task(session, user_id=current_user.id, payload=payload)
    except AuthorizationError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    await record_audit_event(
        session,
        actor="user",
        action_type="task.create",
        result="success",
        user_id=current_user.id,
        resource_type="task",
        resource_id=str(task.id),
    )
    return TaskResponse.model_validate(task)


@router.patch("/{task_id}", response_model=TaskResponse)
async def patch_user_task(
    task_id: UUID,
    payload: TaskUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> TaskResponse:
    """Edit, complete, or reopen a user-owned task."""
    task = await update_task(session, user_id=current_user.id, task_id=task_id, payload=payload)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found.")
    return TaskResponse.model_validate(task)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user_task(
    task_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> None:
    """Delete a user-owned task."""
    deleted = await delete_task(session, user_id=current_user.id, task_id=task_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found.")
    await record_audit_event(
        session,
        actor="user",
        action_type="task.delete",
        result="success",
        user_id=current_user.id,
        resource_type="task",
        resource_id=str(task_id),
    )
