"""Phase 2: Alembic paths (fresh and create_all databases), /health fields and soil-photo storage.

PostgreSQL cases run when AGRO_TEST_PG_URL points at a throwaway database (its public schema is wiped).
"""
import asyncio
import os
import uuid

import httpx
import pytest
from sqlalchemy import inspect, text

from app.config import Settings
from app.db import migrate
from app.db.session import Base, make_engine
from app.storage import LocalStorage, StorageError, SupabaseStorage, get_storage

PG = os.environ.get("AGRO_TEST_PG_URL")


@pytest.fixture(params=["sqlite", "postgresql"])
def blank(request, tmp_path):
    if request.param == "sqlite":
        e = make_engine(f"sqlite:///{(tmp_path / f'{uuid.uuid4().hex}.db').as_posix()}")
    else:
        if not PG:
            pytest.skip("set AGRO_TEST_PG_URL to test PostgreSQL")
        e = make_engine(PG)
        with e.begin() as c:
            c.execute(text("drop schema public cascade"))
            c.execute(text("create schema public"))
    yield e
    e.dispose()


def test_fresh_database_is_migrated(blank):
    assert migrate.state(blank)["schema"] == "empty"
    s = migrate.ensure(blank)
    assert s["schema"] == "current" and s["revision"] == migrate.BASELINE
    assert migrate.diff(blank) == []


def test_create_all_database_needs_a_verified_stamp(blank):
    Base.metadata.create_all(blank)
    assert migrate.ensure(blank)["schema"] == "unversioned"  # left alone at start
    assert migrate.diff(blank) == []
    migrate.stamp_baseline(blank)
    assert migrate.state(blank)["schema"] == "current"
    migrate.upgrade(blank)  # no-op once stamped
    assert migrate.state(blank)["revision"] == migrate.BASELINE
    with pytest.raises(migrate.SchemaMismatch):
        migrate.stamp_baseline(blank)  # only once


def test_stamp_refuses_a_schema_that_differs(blank):
    Base.metadata.create_all(blank)
    table = sorted(inspect(blank).get_table_names())[0]
    with blank.begin() as c:
        c.execute(text(f"ALTER TABLE {table} ADD COLUMN junk INTEGER"))
    with pytest.raises(migrate.SchemaMismatch):
        migrate.stamp_baseline(blank)
    assert migrate.state(blank)["schema"] == "unversioned"


def test_health_reports_kind_not_url(client):
    b = client.get("/health").json()
    assert b["database_kind"] == "sqlite" and b["schema"] == "current" and b["storage"] == "local"
    assert not any("sqlite:" in str(v) for v in b.values())


# --- storage ------------------------------------------------------------------------------------------

def test_local_storage(tmp_path):
    name = asyncio.run(LocalStorage(tmp_path).save("a.jpg", b"x", "image/jpeg"))
    assert name == "a.jpg" and (tmp_path / "a.jpg").read_bytes() == b"x"


def test_supabase_storage_upload():
    seen = {}

    def handler(req: httpx.Request):
        seen.update(url=str(req.url), auth=req.headers["authorization"], ctype=req.headers["content-type"],
                    upsert=req.headers["x-upsert"], body=req.content)
        return httpx.Response(200, json={"Key": "soil-photos/a.jpg"})

    st = SupabaseStorage("https://p.supabase.co/", "svc", "soil-photos", httpx.MockTransport(handler))
    assert asyncio.run(st.save("a.jpg", b"img", "image/jpeg")) == "supabase:soil-photos/a.jpg"
    assert seen == {"url": "https://p.supabase.co/storage/v1/object/soil-photos/a.jpg", "auth": "Bearer svc",
                    "ctype": "image/jpeg", "upsert": "false", "body": b"img"}


def test_supabase_storage_errors_do_not_leak_the_key():
    st = SupabaseStorage("https://p.supabase.co", "secret-key", "b", httpx.MockTransport(lambda r: httpx.Response(403)))
    with pytest.raises(StorageError) as e:
        asyncio.run(st.save("a.jpg", b"img", "image/jpeg"))
    assert "403" in str(e.value) and "secret-key" not in str(e.value)


def test_get_storage_validates_settings(tmp_path):
    assert get_storage(Settings(storage_backend="local", upload_dir=tmp_path)).kind == "local"
    with pytest.raises(RuntimeError):
        get_storage(Settings(storage_backend="supabase", supabase_url="", supabase_service_key=""))
    with pytest.raises(RuntimeError):
        get_storage(Settings(storage_backend="s3"))
    ok = Settings(storage_backend="supabase", supabase_url="https://p.supabase.co", supabase_service_key="k")
    assert get_storage(ok).kind == "supabase"


def test_soil_upload_fails_cleanly_when_storage_fails(client, monkeypatch):
    class Broken:
        async def save(self, *a):
            raise StorageError("down")

    monkeypatch.setattr("app.api.core.get_storage", lambda: Broken())
    p = client.get("/plots").json()[0]
    before = len(client.get(f"/plots/{p['id']}").json()["soil_reports"])
    r = client.post(f"/plots/{p['id']}/soil", data={"ph": "6.5"}, files={"photo": ("a.jpg", b"img", "image/jpeg")})
    assert r.status_code == 502
    assert len(client.get(f"/plots/{p['id']}").json()["soil_reports"]) == before
