from __future__ import annotations

from datetime import date
from pydantic import BaseModel, Field


class EventsListRequest(BaseModel):
    start: date
    end: date
    limit: int | None = Field(default=None, ge=1)


class SessionsListRequest(BaseModel):
    start: date
    end: date
    limit: int | None = Field(default=None, ge=1)


class GetSessionRequest(BaseModel):
    session_id: str
    start: date | None = None
    end: date | None = None
