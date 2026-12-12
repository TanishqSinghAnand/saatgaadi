"""Object storage abstraction: local filesystem (development) or S3-compatible (production)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Protocol

from app.core.config import get_settings

_KEY_RE = re.compile(r"^(image|audio)/MED-[0-9a-f]{12}\.[a-z0-9]{2,5}$")


class Storage(Protocol):
    def put(self, key: str, data: bytes, content_type: str) -> None: ...

    def get(self, key: str) -> bytes: ...


def _check(key: str) -> str:
    if not _KEY_RE.fullmatch(key):
        raise ValueError("invalid storage key")
    return key


class LocalStorage:
    def __init__(self, root: str) -> None:
        self.root = Path(root).resolve()

    def _path(self, key: str) -> Path:
        p = (self.root / _check(key)).resolve()
        if self.root not in p.parents:
            raise ValueError("path escapes storage root")
        return p

    def put(self, key: str, data: bytes, content_type: str) -> None:
        p = self._path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)

    def get(self, key: str) -> bytes:
        return self._path(key).read_bytes()


class S3Storage:
    """Any S3-compatible service (AWS S3, Cloudflare R2, MinIO). Requires `pip install boto3`."""

    def __init__(self, endpoint: str | None, access_key: str | None, secret_key: str | None, bucket: str) -> None:
        import boto3

        self.bucket = bucket
        self.client = boto3.client(
            "s3", endpoint_url=endpoint, aws_access_key_id=access_key, aws_secret_access_key=secret_key
        )

    def put(self, key: str, data: bytes, content_type: str) -> None:
        self.client.put_object(Bucket=self.bucket, Key=_check(key), Body=data, ContentType=content_type)

    def get(self, key: str) -> bytes:
        return bytes(self.client.get_object(Bucket=self.bucket, Key=_check(key))["Body"].read())


_storage: Storage | None = None


def get_storage() -> Storage:
    global _storage
    if _storage is None:
        s = get_settings()
        if s.storage_backend == "s3" and s.storage_bucket:
            _storage = S3Storage(s.storage_endpoint, s.storage_access_key, s.storage_secret_key, s.storage_bucket)
        else:
            _storage = LocalStorage(s.storage_local_dir)
    return _storage
