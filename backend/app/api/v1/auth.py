"""Workspace session authentication endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_workspace_user
from app.core.config import Settings, get_settings
from app.core.security import create_workspace_token, hash_token
from app.db.models import User
from app.db.session import get_db_session

router = APIRouter(prefix="/auth", tags=["auth"])


class WorkspaceCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(default="Event Operations Lead", min_length=2, max_length=120)


class WorkspaceSessionResponse(BaseModel):
    user_id: str
    display_name: str
    access_token: str
    token_type: str = "bearer"  # noqa: S105


@router.post("/workspace", response_model=WorkspaceSessionResponse, status_code=201)
async def create_workspace_session(
    payload: WorkspaceCreateRequest,
    response: Response,
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> WorkspaceSessionResponse:
    """Create an isolated workspace principal and return a signed HS256 session JWT."""
    user_id = str(uuid.uuid4())
    token = create_workspace_token(user_id, settings)
    user = User(
        id=user_id,
        display_name=payload.display_name.strip(),
        workspace_token_hash=hash_token(token),
        is_guest=False,
    )
    db.add(user)
    await db.commit()

    response.set_cookie(
        key="triad_workspace_token",
        value=token,
        httponly=True,
        samesite="lax",
        secure=settings.env == "production",
        max_age=72 * 3600,
    )
    return WorkspaceSessionResponse(
        user_id=user.id,
        display_name=user.display_name,
        access_token=token,
    )


@router.get("/me")
async def get_workspace_me(
    user: User = Depends(get_current_workspace_user),
) -> dict[str, str | bool]:
    """Return the active workspace principal."""
    return {
        "user_id": user.id,
        "display_name": user.display_name,
        "is_guest": user.is_guest,
    }
