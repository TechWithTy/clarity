"""Clarity Data SDK configuration (Azure Blob backend).

Environment variables:
- AZURE_STORAGE_CONNECTION_STRING: full connection string (preferred)
- AZURE_STORAGE_SAS_URL: SAS URL to the container (alternative)
- CLARITY_BLOB_CONTAINER: container name when using connection string
- CLARITY_BLOB_PREFIX: path prefix inside the container, e.g. "exports/"
- CLARITY_MAX_CONCURRENCY: parallelism for downloads (default 4)
- CLARITY_HTTP_TIMEOUT: request timeout seconds (default 30)
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

try:
    from azure.storage.blob import BlobServiceClient, ContainerClient  # type: ignore
except Exception:  # pragma: no cover - optional until user installs deps
    BlobServiceClient = None  # type: ignore
    ContainerClient = None  # type: ignore

try:
    from azure.storage.blob.aio import BlobServiceClient as AioBlobServiceClient, ContainerClient as AioContainerClient  # type: ignore
except Exception:  # pragma: no cover
    AioBlobServiceClient = None  # type: ignore
    AioContainerClient = None  # type: ignore


DEFAULT_TIMEOUT = int(os.getenv("CLARITY_HTTP_TIMEOUT", "30"))
DEFAULT_CONCURRENCY = int(os.getenv("CLARITY_MAX_CONCURRENCY", "4"))


@dataclass(frozen=True)
class BlobSettings:
    connection_string: Optional[str] = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
    sas_url: Optional[str] = os.getenv("AZURE_STORAGE_SAS_URL")
    container: str = os.getenv("CLARITY_BLOB_CONTAINER", "clarity-exports")
    prefix: str = os.getenv("CLARITY_BLOB_PREFIX", "exports/")
    timeout: int = DEFAULT_TIMEOUT
    max_concurrency: int = DEFAULT_CONCURRENCY


BLOB_SETTINGS = BlobSettings()


def get_container_client(settings: BlobSettings = BLOB_SETTINGS) -> "ContainerClient":
    """Return an Azure ContainerClient using either connection string or SAS URL.

    Raises RuntimeError if azure-storage-blob is not installed or configuration missing.
    """
    if ContainerClient is None or BlobServiceClient is None:
        raise RuntimeError(
            "azure-storage-blob is required. Add it to your environment or install via pyproject.toml."
        )

    # SAS URL points directly to container
    if settings.sas_url:
        return ContainerClient.from_container_url(settings.sas_url)

    if not settings.connection_string:
        raise RuntimeError("Provide AZURE_STORAGE_CONNECTION_STRING or AZURE_STORAGE_SAS_URL")

    service = BlobServiceClient.from_connection_string(settings.connection_string)
    return service.get_container_client(settings.container)


async def get_async_container_client(settings: BlobSettings = BLOB_SETTINGS) -> "AioContainerClient":
    """Return an Azure aio ContainerClient.

    Must be used inside an async context. Caller is responsible for closing.
    """
    if AioContainerClient is None or AioBlobServiceClient is None:
        raise RuntimeError(
            "azure-storage-blob (aio) is required. Install azure-storage-blob to use async client."
        )
    if settings.sas_url:
        return AioContainerClient.from_container_url(settings.sas_url)
    if not settings.connection_string:
        raise RuntimeError("Provide AZURE_STORAGE_CONNECTION_STRING or AZURE_STORAGE_SAS_URL")
    service = AioBlobServiceClient.from_connection_string(settings.connection_string)
    return service.get_container_client(settings.container)
