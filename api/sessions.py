from __future__ import annotations

from typing import Optional
from datetime import date

from ._requests import SessionsListRequest, GetSessionRequest
from ._responses import SessionsListResponse, SessionItem, GetSessionResponse
from ..client import ClarityBlobAsyncClient

# Singleton client
_client: Optional[ClarityBlobAsyncClient] = None


def get_client() -> ClarityBlobAsyncClient:
    global _client
    if _client is None:
        _client = ClarityBlobAsyncClient()
    return _client


async def list_sessions(req: SessionsListRequest) -> SessionsListResponse:
    client = get_client()
    items: list[SessionItem] = []
    async for rec in client.list_sessions(req.start, req.end, limit=req.limit):
        items.append(SessionItem(id=rec.get("id") or rec.get("sessionId"), started_at=rec.get("started_at"), data=rec))
    return SessionsListResponse(items=items, next_page=None)


async def get_session(req: GetSessionRequest) -> GetSessionResponse:
    client = get_client()
    session = await client.get_session(req.session_id, start=req.start, end=req.end)
    if session is None:
        return GetSessionResponse(session=None)
    return GetSessionResponse(session=SessionItem(id=session.get("id") or session.get("sessionId"), started_at=session.get("started_at"), data=session))
