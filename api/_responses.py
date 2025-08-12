from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class EventItem(BaseModel):
    type: Optional[str] = None
    timestamp: Optional[str] = None
    data: Dict[str, Any] = Field(default_factory=dict)


class SessionItem(BaseModel):
    id: Optional[str] = None
    started_at: Optional[str] = None
    data: Dict[str, Any] = Field(default_factory=dict)


class EventsListResponse(BaseModel):
    items: List[EventItem]
    next_page: Optional[str] = None


class SessionsListResponse(BaseModel):
    items: List[SessionItem]
    next_page: Optional[str] = None


class GetSessionResponse(BaseModel):
    session: Optional[SessionItem] = None
