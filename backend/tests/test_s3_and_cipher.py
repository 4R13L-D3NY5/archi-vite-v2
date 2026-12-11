"""Tests for S3StorageAdapter, build_storage factory, and FernetSecretCipher."""

from io import BytesIO

import pytest
from botocore.exceptions import ClientError

from app.domain.exceptions import EntityNotFoundError, ValidationError
from app.infrastructure.config import Settings
from app.infrastructure.security.cipher import FernetSecretCipher
from app.infrastructure.storage.factory import build_storage
from app.infrastructure.storage.local_storage import LocalStorageAdapter
from app.infrastructure.storage.s3_storage import S3StorageAdapter


class _FakeS3Client:
    def __init__(self) -> None:
        self.buckets: set[str] = set()
        self.objects: dict[tuple[str, str], bytes] = {}

    def head_bucket(self, Bucket: str) -> None:
        if Bucket not in self.buckets:
            raise ClientError({"Error": {"Code": "404"}}, "HeadBucket")

    def create_bucket(self, Bucket: str) -> None:
        self.buckets.add(Bucket)

    def put_object(self, Bucket: str, Key: str, Body: bytes, ContentType: str) -> None:
        self.objects[(Bucket, Key)] = Body

    def get_object(self, Bucket: str, Key: str) -> dict[str, BytesIO]:
        if (Bucket, Key) not in self.objects:
            raise ClientError({"Error": {"Code": "NoSuchKey"}}, "GetObject")
        return {"Body": BytesIO(self.objects[(Bucket, Key)])}

    def delete_object(self, Bucket: str, Key: str) -> None:
        self.objects.pop((Bucket, Key), None)


def test_fernet_cipher_roundtrip_legacy_and_wrong_key() -> None:
    cipher = FernetSecretCipher("super-secret-passphrase")
    encrypted = cipher.encrypt("ya29.real-oauth-token")

    assert encrypted.startswith("enc:v1:")
    assert "ya29.real-oauth-token" not in encrypted
    assert cipher.decrypt(encrypted) == "ya29.real-oauth-token"

    # Idempotent re-encryption and legacy plaintext compatibility
    assert cipher.encrypt(encrypted) == encrypted
    assert cipher.decrypt("legacy-plain-token") == "legacy-plain-token"

    # Wrong key fails cleanly with ValidationError
    other = FernetSecretCipher("different-key")
    with pytest.raises(ValidationError):
        other.decrypt(encrypted)


def test_s3_storage_adapter_creates_bucket_and_blocks_traversal() -> None:
    fake_s3 = _FakeS3Client()
    storage = S3StorageAdapter(bucket="archivite-v2", s3_client=fake_s3)

    key = storage.put_object("/tenant-1/doc.pdf", b"%PDF-1.7", "application/pdf")
    assert key == "tenant-1/doc.pdf"
    assert "archivite-v2" in fake_s3.buckets
    assert storage.get_object(key) == b"%PDF-1.7"

    storage.delete_object(key)
    with pytest.raises(EntityNotFoundError):
        storage.get_object(key)

    with pytest.raises(ValidationError):
        storage.put_object("../escape.txt", b"bad", "text/plain")


def test_build_storage_selects_adapter_from_settings(tmp_path) -> None:
    local_cfg = Settings(storage_provider="local", storage_base_path=str(tmp_path))
    assert isinstance(build_storage(local_cfg), LocalStorageAdapter)

    s3_cfg = Settings(
        storage_provider="s3",
        s3_endpoint_url="http://localhost:9000",
        s3_bucket="test-bucket",
    )
    assert isinstance(build_storage(s3_cfg), S3StorageAdapter)
