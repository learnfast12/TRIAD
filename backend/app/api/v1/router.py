"""Top-level API v1 router."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import auth, events

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(events.router)
