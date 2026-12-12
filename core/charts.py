"""Chart image storage: memory (dev) or Cloudflare R2 (production, S3-compatible API)."""

from __future__ import annotations

import re
import threading
from typing import Protocol

_SAFE = re.compile(r"^[A-Za-z0-9._-]{1,120}$")


def safe_key(job_id: str, name: str) -> str:
    if not _SAFE.match(job_id) or not _SAFE.match(name) or ".." in name:
        raise ValueError("invalid chart key")
    return f"charts/{job_id}/{name}"


class ChartStore(Protocol):
    def put(self, job_id: str, name: str, data: bytes) -> None: ...
    def get(self, job_id: str, name: str) -> bytes | None: ...


class MemoryCharts:
    def __init__(self, max_items: int = 500) -> None:
        self._data: dict[str, bytes] = {}
        self._max = max_items
        self._lock = threading.Lock()

    def put(self, job_id: str, name: str, data: bytes) -> None:
        with self._lock:
            if len(self._data) >= self._max:
                self._data.pop(next(iter(self._data)))
            self._data[safe_key(job_id, name)] = data

    def get(self, job_id: str, name: str) -> bytes | None:
        with self._lock:
            return self._data.get(safe_key(job_id, name))


class R2Charts:
    def __init__(self, account_id: str, bucket: str, access_key_id: str, secret_access_key: str) -> None:
        import boto3

        self.bucket = bucket
        self._s3 = boto3.client(
            "s3",
            endpoint_url=f"https://{account_id}.r2.cloudflarestorage.com",
            aws_access_key_id=access_key_id,
            aws_secret_access_key=secret_access_key,
            region_name="auto",
        )

    def put(self, job_id: str, name: str, data: bytes) -> None:
        self._s3.put_object(Bucket=self.bucket, Key=safe_key(job_id, name), Body=data, ContentType="image/png")

    def get(self, job_id: str, name: str) -> bytes | None:
        try:
            obj = self._s3.get_object(Bucket=self.bucket, Key=safe_key(job_id, name))
        except self._s3.exceptions.NoSuchKey:
            return None
        return obj["Body"].read()
