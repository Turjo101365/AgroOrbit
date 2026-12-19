"""Where soil photos are kept. Local folder in development; a private Supabase Storage bucket in production.

Set STORAGE_BACKEND=supabase with SUPABASE_URL, SUPABASE_SERVICE_KEY and SUPABASE_BUCKET. The service key stays on
the server: photos are never given a public URL.
"""
from pathlib import Path

import httpx

from app.config import Settings, get_settings


class StorageError(RuntimeError):
    pass


class LocalStorage:
    kind = "local"

    def __init__(self, folder: Path):
        self.folder = folder

    async def save(self, name: str, blob: bytes, content_type: str) -> str:
        self.folder.mkdir(parents=True, exist_ok=True)
        (self.folder / name).write_bytes(blob)
        return name


class SupabaseStorage:
    kind = "supabase"

    def __init__(self, url: str, key: str, bucket: str, transport: httpx.AsyncBaseTransport | None = None):
        self.url, self.key, self.bucket, self.transport = url.rstrip("/"), key, bucket, transport

    async def save(self, name: str, blob: bytes, content_type: str) -> str:
        headers = {"Authorization": f"Bearer {self.key}", "apikey": self.key, "Content-Type": content_type,
                   "x-upsert": "false"}
        try:
            async with httpx.AsyncClient(transport=self.transport, timeout=30) as c:
                r = await c.post(f"{self.url}/storage/v1/object/{self.bucket}/{name}", content=blob, headers=headers)
        except httpx.HTTPError as e:
            raise StorageError(f"Supabase upload failed: {type(e).__name__}") from e
        if r.status_code >= 300:
            raise StorageError(f"Supabase upload failed with HTTP {r.status_code}")
        return f"supabase:{self.bucket}/{name}"


def get_storage(s: Settings | None = None) -> LocalStorage | SupabaseStorage:
    s = s or get_settings()
    if s.storage_backend == "local":
        return LocalStorage(s.upload_dir)
    if s.storage_backend == "supabase":
        if not (s.supabase_url and s.supabase_service_key and s.supabase_bucket):
            raise RuntimeError("STORAGE_BACKEND=supabase needs SUPABASE_URL, SUPABASE_SERVICE_KEY and SUPABASE_BUCKET")
        return SupabaseStorage(s.supabase_url, s.supabase_service_key, s.supabase_bucket)
    raise RuntimeError(f"Unknown STORAGE_BACKEND {s.storage_backend!r}; use local or supabase")
