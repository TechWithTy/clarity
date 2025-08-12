# DealScale Clarity Data SDK (Python)

Important: Clarity must not be used on sites/apps targeting users under 18.

This SDK provides a Python client for querying Microsoft Clarity data that has been exported to Azure Blob Storage. Clarity does not expose a public server-side analytics API; the supported approach is to read exported data (JSON/NDJSON) from your Azure Storage account.

Contents:
- `client.py`: `ClarityBlobClient` to enumerate sessions and events from Azure Blob exports.
- `config.py`: Environment-driven configuration for Azure credentials and export paths.
- `examples.env`: Sample environment variables to configure the SDK.
- `pyproject.toml`: Minimal dependencies for the Azure Blob backend.
 - `api/`: Structured API modules with request/response models and singleton pattern.
 - `_tests/`: Async tests using a fake container.
 - `scripts/`: Quickstart scripts.

Note: Client-side helper files were removed to focus this package on Python data access only.

## Install deps
Use your project Python environment and install:

```bash
pip install -r requirements.txt  # if you manage here
# or, from this folder
pip install azure-storage-blob
```

If you want to use the provided `pyproject.toml`:

```bash
pip install .
```

## Configure env
Copy `examples.env` values into your environment and set:
- `AZURE_STORAGE_CONNECTION_STRING` or `AZURE_STORAGE_SAS_URL`
- `CLARITY_BLOB_CONTAINER` (when using connection string)
- `CLARITY_BLOB_PREFIX` (e.g., `exports/`)

## Quickstart

```python
from datetime import date, timedelta
from app.core.landing_page.clarity import ClarityBlobClient, ClarityBlobAsyncClient

client = ClarityBlobClient()

start = date.today() - timedelta(days=7)
end = date.today()

# List some events
events = client.list_events(start, end, limit=50)
for e in events:
    print(e.get("type"), e.get("timestamp"))

# Find a specific session
session = client.get_session("<session-id>", start=start, end=end)
print(session)
```

Async variant:

```python
import asyncio
from datetime import date, timedelta
from app.core.landing_page.clarity import ClarityBlobAsyncClient

async def main():
    async with ClarityBlobAsyncClient() as client:
        start = date.today() - timedelta(days=7)
        end = date.today()
        async for e in client.list_events(start, end, limit=10):
            print(e.get("type"), e.get("timestamp"))

if __name__ == "__main__":
    asyncio.run(main())
```

## API
- `ClarityBlobClient.list_events(start, end, filters=None, limit=None) -> Iterator[dict]`
- `ClarityBlobClient.list_sessions(start, end, filters=None, limit=None) -> Iterator[dict]`
- `ClarityBlobClient.get_session(session_id, start=None, end=None) -> Optional[dict]`

Notes:
- The export folder layout can vary. For best performance, set `CLARITY_BLOB_PREFIX` to a date-partitioned path.
- Records are parsed as NDJSON or JSON arrays. Unknown formats are skipped silently.

## Security
- Keep Azure keys and SAS tokens out of version control.
- Use least-privileged access to the export container.

## Running tests

```bash
pip install -r backend/app/core/landing_page/clarity/requirements.txt
pytest -q backend/app/core/landing_page/clarity/_tests
```

## Running quickstart script

```bash
python backend/app/core/landing_page/clarity/scripts/quickstart_list_events.py
```

## Structure overview

- `client.py`: sync and async clients with retries and rate limiting.
- `config.py`: sync/async container client factories, env-driven settings.
- `api/`: `events.py`, `sessions.py`, `_requests.py`, `_responses.py`, `_exceptions.py`.
- `_tests/`: `test_client_async.py` with a fake container.
- `scripts/`: quickstart for listing events.
