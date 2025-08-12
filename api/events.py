from __future__ import annotations

from typing import Optional, Iterable
from datetime import date

from ._requests import EventsListRequest
from ._responses import EventsListResponse, EventItem
from ..client import ClarityBlobAsyncClient

# Singleton client
_client: Optional[ClarityBlobAsyncClient] = None


def get_client() -> ClarityBlobAsyncClient:
    global _client
    if _client is None:
        _client = ClarityBlobAsyncClient()
    return _client


async def list_events(req: EventsListRequest) -> EventsListResponse:
    """List events from Clarity exports within a date range.

    Uses a module-level singleton async client as per sdk workflow.
    """
    client = get_client()
    items: list[EventItem] = []
    async for rec in client.list_events(req.start, req.end, limit=req.limit):
        items.append(EventItem(type=rec.get("type"), timestamp=rec.get("timestamp"), data=rec))
    return EventsListResponse(items=items, next_page=None)
