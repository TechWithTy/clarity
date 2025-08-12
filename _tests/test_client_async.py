from __future__ import annotations

import asyncio
import json
import types
import pytest

from app.core.landing_page.clarity.client import ClarityBlobAsyncClient
import app.core.landing_page.clarity.config as cfg


class _FakeBlob:
    def __init__(self, name: str) -> None:
        self.name = name


class _FakeDownloader:
    def __init__(self, payload: bytes) -> None:
        self._payload = payload

    async def readall(self) -> bytes:
        return self._payload


class _FakeContainer:
    def __init__(self, blobs: dict[str, bytes]) -> None:
        self._blobs = blobs

    async def close(self):
        return None

    def list_blobs(self, name_starts_with: str = "", timeout: int | None = None):
        async def _gen():
            for name in self._blobs.keys():
                if name.startswith(name_starts_with):
                    yield _FakeBlob(name)
        return _gen()

    async def download_blob(self, blob_name: str, timeout: int | None = None):
        return _FakeDownloader(self._blobs[blob_name])


@pytest.mark.asyncio
async def test_list_events_ndjson(monkeypatch):
    # Prepare NDJSON payload
    ndjson = "\n".join([
        json.dumps({"type": "click", "timestamp": "2025-01-01T00:00:00Z"}),
        json.dumps({"type": "scroll", "timestamp": "2025-01-01T00:01:00Z"}),
    ]).encode()

    blobs = {
        "exports/2025/01/01/events-0001.ndjson": ndjson,
    }

    async def _fake_get_async_container_client(settings):
        return _FakeContainer(blobs)

    monkeypatch.setattr(cfg, "get_async_container_client", _fake_get_async_container_client)

    client = ClarityBlobAsyncClient()
    items = []
    async for rec in client.list_events(start=_d(2025, 1, 1), end=_d(2025, 1, 1)):
        items.append(rec)
    assert len(items) == 2
    assert items[0]["type"] == "click"


@pytest.mark.asyncio
async def test_list_sessions_json_array(monkeypatch):
    arr = json.dumps([
        {"id": "s1", "started_at": "2025-01-01T00:00:00Z"},
        {"id": "s2", "started_at": "2025-01-01T00:05:00Z"},
    ]).encode()
    blobs = {
        "exports/2025/01/01/sessions-0001.json": arr,
    }

    async def _fake_get_async_container_client(settings):
        return _FakeContainer(blobs)

    monkeypatch.setattr(cfg, "get_async_container_client", _fake_get_async_container_client)

    client = ClarityBlobAsyncClient()
    items = []
    async for rec in client.list_sessions(start=_d(2025, 1, 1), end=_d(2025, 1, 1)):
        items.append(rec)
    assert [r.get("id") for r in items] == ["s1", "s2"]


@pytest.mark.asyncio
async def test_get_session(monkeypatch):
    arr = json.dumps([
        {"sessionId": "abc", "started_at": "2025-01-01T00:00:00Z"},
    ]).encode()
    blobs = {"exports/2025/01/01/sessions-0001.json": arr}

    async def _fake_get_async_container_client(settings):
        return _FakeContainer(blobs)

    monkeypatch.setattr(cfg, "get_async_container_client", _fake_get_async_container_client)

    async with ClarityBlobAsyncClient() as client:
        s = await client.get_session("abc")
        assert s and (s.get("sessionId") == "abc")


def _d(y: int, m: int, d: int):
    import datetime as _dt
    return _dt.date(y, m, d)
