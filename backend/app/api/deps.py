"""FastAPI dependencies: workspace authentication, rate limiting, and DB session."""

from __future__ import annotations

from fastapi import Depends, Header, HTTPException, Request, status
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.security import verify_workspace_token
from app.db.models import User
from app.db.session import get_db_session

limiter = Limiter(key_func=get_remote_address)

DEFAULT_GUEST_USER_ID = "00000000-0000-4000-8000-000000000001"


async def get_or_create_guest_user(db: AsyncSession) -> User:
    user = (
        await db.execute(select(User).where(User.id == DEFAULT_GUEST_USER_ID))
    ).scalar_one_or_none()
    if user is None:
        user = User(
            id=DEFAULT_GUEST_USER_ID,
            display_name="TRIAD Demo Workspace",
            is_guest=True,
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
    return user


async def get_current_workspace_user(
    request: Request,
    authorization: str | None = Header(default=None),
    x_workspace_token: str | None = Header(default=None),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> User:
    """Resolve authenticated workspace user from Bearer/X-Workspace-Token or guest fallback."""
    raw_token: str | None = None
    if authorization and authorization.lower().startswith("bearer "):
        raw_token = authorization[7:].strip()
    elif x_workspace_token:
        raw_token = x_workspace_token.strip()
    elif "triad_workspace_token" in request.cookies:
        raw_token = request.cookies.get("triad_workspace_token")

    if raw_token:
        user_id = verify_workspace_token(raw_token, settings)
        user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Workspace session not found.",
            )
        return user

    if settings.allow_guest_workspace:
        return await get_or_create_guest_user(db)

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required. Provide Bearer workspace token.",
    )
