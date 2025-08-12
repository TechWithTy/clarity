from __future__ import annotations

import asyncio
from datetime import date, timedelta

from app.core.landing_page.clarity.api._requests import EventsListRequest
from app.core.landing_page.clarity.api import list_events


async def main():
    start = date.today() - timedelta(days=7)
    end = date.today()
    resp = await list_events(EventsListRequest(start=start, end=end, limit=25))
    for i, item in enumerate(resp.items, start=1):
        print(f"{i:03d} | {item.type} | {item.timestamp}")


if __name__ == "__main__":
    asyncio.run(main())
