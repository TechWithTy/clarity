from __future__ import annotations

from datetime import datetime, date
from typing import Any, Dict, Optional
from pydantic import BaseModel, Field


class EventsQuery(BaseModel):
    start: date
    end: date
    limit: int | None = Field(default=None, ge=1)


class SessionsQuery(BaseModel):
    start: date
    end: date
    limit: int | None = Field(default=None, ge=1)
    session_id: Optional[str] = None


class EventRecord(BaseModel):
    type: Optional[str] = None
    timestamp: Optional[str] = None
    data: Dict[str, Any] = Field(default_factory=dict)


class SessionRecord(BaseModel):
    id: Optional[str] = None
    started_at: Optional[str] = None
    data: Dict[str, Any] = Field(default_factory=dict)
