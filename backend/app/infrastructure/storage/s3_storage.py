"""S3-compatible object storage adapter (MinIO, AWS S3, Cloudflare R2)."""

from pathlib import PurePosixPath
from typing import Any

import boto3
from botocore.exceptions import ClientError

from app.domain.exceptions import EntityNotFoundError, ValidationError


class S3StorageAdapter:
    """StoragePort implementation backed by any S3-compatible object store."""

    def __init__(
        self,
        bucket: str,
        endpoint_url: str | None = None,
        access_key: str | None = None,
        secret_key: str | None = None,
        region_name: str = "us-east-1",
        s3_client: Any = None,
    ) -> None:
        self._bucket = bucket
        self._bucket_verified = False
        self._client = s3_client or boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region_name,
        )

    @staticmethod
    def _validate_key(storage_key: str) -> str:
        cleaned = storage_key.lstrip("/")
        if not cleaned or ".." in PurePosixPath(cleaned).parts:
            raise ValidationError("Invalid storage_key: path traversal detected.")
        return cleaned

    def _ensure_bucket(self) -> None:
        if self._bucket_verified:
            return
        try:
            self._client.head_bucket(Bucket=self._bucket)
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            if code in {"404", "NoSuchBucket", "NotFound"}:
                self._client.create_bucket(Bucket=self._bucket)
            else:
                raise
        self._bucket_verified = True

    def put_object(self, storage_key: str, content: bytes, mime_type: str) -> str:
        """Upload object bytes to S3/MinIO and return the canonical key."""
        key = self._validate_key(storage_key)
        self._ensure_bucket()
        self._client.put_object(
            Bucket=self._bucket,
            Key=key,
            Body=content,
            ContentType=mime_type or "application/octet-stream",
        )
        return key

    def get_object(self, storage_key: str) -> bytes:
        """Download object bytes from S3/MinIO."""
        key = self._validate_key(storage_key)
        try:
            resp = self._client.get_object(Bucket=self._bucket, Key=key)
            return resp["Body"].read()
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            if code in {"404", "NoSuchKey", "NotFound"}:
                raise EntityNotFoundError(f"Object not found for key: {key}") from exc
            raise

    def delete_object(self, storage_key: str) -> None:
        """Remove an object from S3/MinIO."""
        key = self._validate_key(storage_key)
        self._client.delete_object(Bucket=self._bucket, Key=key)
