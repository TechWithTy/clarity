"""Clarity Data SDK - Azure Blob backend.

Provides a Python client to read Microsoft Clarity exported data from Azure Blob Storage.
This SDK does NOT use a Clarity server-side API (none exists); it reads exported data.

Typical export layouts contain JSON or JSON Lines (NDJSON). This client attempts to parse
both formats and yields Python dict records.
"""
from __future__ import annotations

import io
import json
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Dict, Iterable, Iterator, Optional

import anyio

from .config import BLOB_SETTINGS, get_container_client, get_async_container_client
from .__global_exceptions__ import NetworkError, ParseError, RateLimitError


@dataclass
class ClarityRecord:
    kind: str  # e.g., "events" or "sessions"
    data: Dict[str, Any]


def _date_str(d: date | datetime) -> str:
    if isinstance(d, datetime):
        return d.strftime("%Y-%m-%d")
    return d.strftime("%Y-%m-%d")


class ClarityBlobClient:
    """Read Clarity exported data from Azure Blob Storage.

    Assumptions:
    - Data is exported under a prefix like "exports/" and may include date-partitioned paths
      such as exports/YYYY/MM/DD/<kind>-*.json or similar.
    - Files are JSON Lines (one JSON object per line) or a JSON array of objects.
    
    You can customize filtering by providing `filters` callables that accept a record dict
    and return True/False.
    """

    def __init__(self, *, container_client=None) -> None:
        self._container = container_client or get_container_client()
        self._prefix = BLOB_SETTINGS.prefix.rstrip("/") + "/" if BLOB_SETTINGS.prefix else ""
        self._timeout = BLOB_SETTINGS.timeout

    # --------------- Public API ---------------
    def list_events(
        self,
        start: date | datetime,
        end: date | datetime,
        *,
        filters: Optional[Iterable] = None,
        limit: Optional[int] = None,
    ) -> Iterator[Dict[str, Any]]:
        return self._iter_kind("events", start, end, filters=filters, limit=limit)

    def list_sessions(
        self,
        start: date | datetime,
        end: date | datetime,
        *,
        filters: Optional[Iterable] = None,
        limit: Optional[int] = None,
    ) -> Iterator[Dict[str, Any]]:
        return self._iter_kind("sessions", start, end, filters=filters, limit=limit)

    def get_session(
        self,
        session_id: str,
        *,
        start: Optional[date | datetime] = None,
        end: Optional[date | datetime] = None,
    ) -> Optional[Dict[str, Any]]:
        """Find a single session record by ID within a date range (optional).
        If no date range is given, scans all blobs under prefix (may be slow).
        """
        it = self.list_sessions(start or date(1970, 1, 1), end or date(2999, 12, 31))
        for rec in it:
            sid = rec.get("id") or rec.get("sessionId") or rec.get("session_id")
            if sid == session_id:
                return rec
        return None

    # --------------- Internal helpers ---------------
    def _iter_kind(
        self,
        kind: str,
        start: date | datetime,
        end: date | datetime,
        *,
        filters: Optional[Iterable] = None,
        limit: Optional[int] = None,
    ) -> Iterator[Dict[str, Any]]:
        count = 0
        for blob in self._iter_blobs_for_range(kind, start, end):
            for rec in self._read_blob_records(blob.name, kind):
                if filters:
                    passed = True
                    for f in filters:
                        try:
                            if not f(rec):
                                passed = False
                                break
                        except Exception:
                            # If filter errors, treat as non-match
                            passed = False
                            break
                    if not passed:
                        continue
                yield rec
                count += 1
                if limit is not None and count >= limit:
                    return

    def _iter_blobs_for_range(
        self, kind: str, start: date | datetime, end: date | datetime
    ) -> Iterator[Any]:  # returns BlobProperties
        # Strategy: list blobs under prefix and filter by filenames that include the kind and date range
        # Many export paths include YYYY/MM/DD; we keep it generic by checking for the date string in the name.
        s, e = _date_str(start), _date_str(end)
        prefix = self._prefix
        blob_iter = self._container.list_blobs(name_starts_with=prefix, timeout=self._timeout)
        for b in blob_iter:
            name = b.name
            if kind not in name:
                continue
            # naive date window match: accept if any of s..e parts appear; fallback to include all when unknown
            if s <= e:
                if (s in name) or (e in name):
                    yield b
                else:
                    # If path does not include explicit date, include (can't infer); you can refine via prefix
                    yield b
            else:
                yield b

    def _download_blob(self, blob_name: str) -> bytes:
        downloader = self._container.download_blob(blob_name, timeout=self._timeout)
        return downloader.readall()

    def _read_blob_records(self, blob_name: str, kind: str) -> Iterator[Dict[str, Any]]:
        raw = self._download_blob(blob_name)
        text = raw.decode("utf-8", errors="replace").strip()
        if not text:
            return iter(())
        # Try NDJSON first
        if "\n" in text and text.lstrip().startswith("{"):
            for line in text.splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                    if isinstance(obj, dict):
                        yield obj
                except json.JSONDecodeError:
                    continue
            return
        # Try JSON array
        try:
            data = json.loads(text)
            if isinstance(data, list):
                for item in data:
                    if isinstance(item, dict):
                        yield item
                return
            if isinstance(data, dict):  # sometimes a dict with a top-level list field
                # common keys guess
                for key in ("records", "data", kind, "items"):
                    v = data.get(key)
                    if isinstance(v, list):
                        for item in v:
                            if isinstance(item, dict):
                                yield item
                        return
                # otherwise yield the dict itself
                yield data
                return
        except json.JSONDecodeError:
            pass
        # Fallback: nothing parsed
        return iter(())


class ClarityBlobAsyncClient:
    """Async variant with retries, exponential backoff, and basic rate limiting.

    Use when integrating in async frameworks (FastAPI, etc.).
    """

    def __init__(self, *, max_retries: int = 5, initial_backoff: float = 0.5, rate_limit: int = 10):
        self._settings = BLOB_SETTINGS
        self._container = None  # set in async context
        self._timeout = BLOB_SETTINGS.timeout
        self._max_retries = max_retries
        self._initial_backoff = initial_backoff
        self._rate = rate_limit
        self._sema = anyio.Semaphore(rate_limit)

    async def __aenter__(self):
        self._container = await get_async_container_client(self._settings)
        return self

    async def __aexit__(self, exc_type, exc, tb):
        try:
            if self._container is not None:
                await self._container.close()
        finally:
            self._container = None

    # --------- Public API ---------
    async def list_events(self, start: date | datetime, end: date | datetime, *, filters: Optional[Iterable] = None, limit: Optional[int] = None):
        async for rec in self._iter_kind("events", start, end, filters=filters, limit=limit):
            yield rec

    async def list_sessions(self, start: date | datetime, end: date | datetime, *, filters: Optional[Iterable] = None, limit: Optional[int] = None):
        async for rec in self._iter_kind("sessions", start, end, filters=filters, limit=limit):
            yield rec

    async def get_session(self, session_id: str, *, start: Optional[date | datetime] = None, end: Optional[date | datetime] = None) -> Optional[Dict[str, Any]]:
        start = start or date(1970, 1, 1)
        end = end or date(2999, 12, 31)
        async for rec in self.list_sessions(start, end):
            sid = rec.get("id") or rec.get("sessionId") or rec.get("session_id")
            if sid == session_id:
                return rec
        return None

    # --------- Internals ---------
    async def _iter_kind(self, kind: str, start: date | datetime, end: date | datetime, *, filters: Optional[Iterable] = None, limit: Optional[int] = None):
        if self._container is None:
            # support usage without context manager
            self._container = await get_async_container_client(self._settings)
        count = 0
        async for blob in self._iter_blobs_for_range(kind, start, end):
            async for rec in self._read_blob_records(blob.name, kind):
                if filters:
                    passed = True
                    for f in filters:
                        try:
                            if not f(rec):
                                passed = False
                                break
                        except Exception:
                            passed = False
                            break
                    if not passed:
                        continue
                yield rec
                count += 1
                if limit is not None and count >= limit:
                    return

    async def _iter_blobs_for_range(self, kind: str, start: date | datetime, end: date | datetime):
        s, e = _date_str(start), _date_str(end)
        prefix = BLOB_SETTINGS.prefix.rstrip("/") + "/" if BLOB_SETTINGS.prefix else ""
        try:
            pager = self._container.list_blobs(name_starts_with=prefix, timeout=self._timeout)
            async for b in pager:
                name = b.name
                if kind not in name:
                    continue
                if s <= e:
                    if (s in name) or (e in name):
                        yield b
                    else:
                        yield b
                else:
                    yield b
        except Exception as e:
            raise NetworkError(str(e))

    async def _download_blob(self, blob_name: str) -> bytes:
        # rate limit and retry
        attempt = 0
        delay = self._initial_backoff
        while True:
            try:
                async with self._sema:
                    downloader = await self._container.download_blob(blob_name, timeout=self._timeout)
                    data = await downloader.readall()
                    return data
            except Exception as e:
                attempt += 1
                if attempt > self._max_retries:
                    raise NetworkError(f"Failed to download {blob_name}: {e}")
                await anyio.sleep(delay)
                delay = min(delay * 2, 10.0)

    async def _read_blob_records(self, blob_name: str, kind: str):
        raw = await self._download_blob(blob_name)
        text = raw.decode("utf-8", errors="replace").strip()
        if not text:
            return
        # NDJSON
        if "\n" in text and text.lstrip().startswith("{"):
            for line in text.splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                    if isinstance(obj, dict):
                        yield obj
                except json.JSONDecodeError:
                    continue
            return
        # JSON array or dict
        try:
            data = json.loads(text)
            if isinstance(data, list):
                for item in data:
                    if isinstance(item, dict):
                        yield item
                return
            if isinstance(data, dict):
                for key in ("records", "data", kind, "items"):
                    v = data.get(key)
                    if isinstance(v, list):
                        for item in v:
                            if isinstance(item, dict):
                                yield item
                        return
                yield data
                return
        except json.JSONDecodeError as e:
            raise ParseError(f"JSON parse error in {blob_name}: {e}")
