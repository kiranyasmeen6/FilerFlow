"""Storage for encrypted documents: Supabase Storage (default) or a local folder.

Only ciphertext is ever sent to storage. Calls to Supabase go over HTTPS (TLS).
"""
from pathlib import Path

import httpx

from .config import get_settings


class StorageError(Exception):
    pass


class LocalStorage:
    def __init__(self, root: str):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        p = (self.root / key).resolve()
        if self.root not in p.parents:
            raise StorageError("Invalid storage path")
        return p

    def ensure_ready(self):
        self.root.mkdir(parents=True, exist_ok=True)

    def upload(self, key: str, data: bytes):
        p = self._path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)

    def download(self, key: str) -> bytes:
        p = self._path(key)
        if not p.exists():
            raise StorageError("File not found in storage")
        return p.read_bytes()

    def delete(self, key: str):
        p = self._path(key)
        if p.exists():
            p.unlink()


class SupabaseStorage:
    def __init__(self, url: str, key: str, bucket: str):
        if not url or not key:
            raise StorageError("SUPABASE_URL and SUPABASE_SERVICE_KEY must be set (or use STORAGE_BACKEND=local).")
        if not url.startswith("https://"):
            raise StorageError("SUPABASE_URL must start with https:// so files travel over TLS.")
        self.base = url.rstrip("/") + "/storage/v1"
        self.bucket = bucket
        headers = {"apikey": key}
        if key.startswith("eyJ"):  # legacy JWT-style service_role key
            headers["Authorization"] = f"Bearer {key}"
        self.client = httpx.Client(headers=headers, timeout=60)

    def _check(self, r: httpx.Response, action: str):
        if r.status_code >= 300:
            raise StorageError(f"Supabase {action} failed ({r.status_code}): {r.text[:300]}")

    def ensure_ready(self):
        r = self.client.get(f"{self.base}/bucket/{self.bucket}")
        if r.status_code == 200:
            return
        r = self.client.post(f"{self.base}/bucket", json={"id": self.bucket, "name": self.bucket, "public": False})
        self._check(r, "create bucket")

    def upload(self, key: str, data: bytes):
        r = self.client.post(
            f"{self.base}/object/{self.bucket}/{key}", content=data,
            headers={"Content-Type": "application/octet-stream", "x-upsert": "false"},
        )
        self._check(r, "upload")

    def download(self, key: str) -> bytes:
        r = self.client.get(f"{self.base}/object/{self.bucket}/{key}")
        self._check(r, "download")
        return r.content

    def delete(self, key: str):
        r = self.client.request("DELETE", f"{self.base}/object/{self.bucket}", json={"prefixes": [key]})
        self._check(r, "delete")


_storage = None


def get_storage():
    global _storage
    if _storage is None:
        s = get_settings()
        if s.storage_backend.lower() == "local":
            _storage = LocalStorage(s.local_storage_dir)
        else:
            _storage = SupabaseStorage(s.supabase_url, s.supabase_service_key, s.supabase_bucket)
    return _storage
