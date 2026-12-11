"""Shared storage adapter factory selected by configuration."""

from app.application.ports import StoragePort
from app.infrastructure.config import Settings
from app.infrastructure.storage.local_storage import LocalStorageAdapter
from app.infrastructure.storage.s3_storage import S3StorageAdapter


def build_storage(settings: Settings) -> StoragePort:
    """Instantiate the configured StoragePort adapter (S3/MinIO or local disk)."""
    if settings.storage_provider.lower() == "s3":
        return S3StorageAdapter(
            bucket=settings.s3_bucket,
            endpoint_url=settings.s3_endpoint_url,
            access_key=settings.s3_access_key,
            secret_key=settings.s3_secret_key,
            region_name=settings.s3_region,
        )
    return LocalStorageAdapter(settings.storage_base_path)
