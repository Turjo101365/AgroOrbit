"""Schema state and Alembic commands.

The API calls ensure() at start. People run, from backend/:

    python -m app.db.migrate status    # empty | unversioned | behind | current
    python -m app.db.migrate check     # differences between the live schema and the models
    python -m app.db.migrate stamp     # once, for a database made by create_all: verify, then mark as 0f920eac81da
    python -m app.db.migrate upgrade   # alembic upgrade head

ensure() never touches an unversioned database (tables but no alembic_version). Stamping it is a manual step
after a backup; see docs/deploy-checklist.md.
"""
import logging
import sys

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import inspect
from sqlalchemy.engine import Engine

from app.config import ROOT
from app.db import models  # noqa: F401  (registers tables)
from app.db.session import Base

BASELINE = "0f920eac81da"  # initial_tables: identical to what create_all made
log = logging.getLogger("agroorbit.migrate")


class SchemaMismatch(RuntimeError):
    pass


def _config() -> Config:
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    return cfg


def head() -> str:
    return ScriptDirectory.from_config(_config()).get_current_head()


def state(engine: Engine) -> dict:
    with engine.connect() as c:
        current = MigrationContext.configure(c).get_current_revision()
        tables = set(inspect(c).get_table_names()) - {"alembic_version"}
    h = head()
    if current is None:
        kind = "unversioned" if tables else "empty"
    else:
        kind = "current" if current == h else "behind"
    return {"schema": kind, "revision": current, "head": h}


def diff(engine: Engine) -> list:
    """Differences between the live schema and the models.

    shortcut: compares with the current models, which equal BASELINE while head == BASELINE; once a later
    migration exists, compare against a scratch database upgraded to BASELINE instead.
    """
    with engine.connect() as c:
        return list(compare_metadata(MigrationContext.configure(c), Base.metadata))


def _run(engine: Engine, fn, *args) -> None:
    cfg = _config()
    with engine.begin() as c:
        cfg.attributes["connection"] = c
        fn(cfg, *args)


def upgrade(engine: Engine) -> None:
    _run(engine, command.upgrade, "head")


def stamp_baseline(engine: Engine) -> None:
    """Mark a create_all database as BASELINE, only if its schema matches exactly."""
    s = state(engine)
    if s["schema"] != "unversioned":
        raise SchemaMismatch(f"stamp is only for an unversioned database; this one is {s['schema']}")
    if head() != BASELINE:
        raise SchemaMismatch("a newer migration exists; the schema check below no longer describes the baseline")
    d = diff(engine)
    if d:
        raise SchemaMismatch(f"schema differs from {BASELINE}; not stamped: {d}")
    _run(engine, command.stamp, BASELINE)


def ensure(engine: Engine) -> dict:
    """At start: create or upgrade a versioned or empty database; leave an unversioned one alone."""
    s = state(engine)
    if s["schema"] in ("empty", "behind"):
        upgrade(engine)
        s = state(engine)
    elif s["schema"] == "unversioned":
        log.warning("Database has tables but no Alembic version. Not migrating. Follow docs/deploy-checklist.md "
                    "(backup, python -m app.db.migrate check, then stamp).")
    return s


def main(argv: list[str]) -> int:
    from app.db.session import engine
    cmd = argv[1] if len(argv) > 1 else "status"
    if cmd == "status":
        print(state(engine))
    elif cmd == "check":
        d = diff(engine)
        print("schema matches the models" if not d else "\n".join(map(str, d)))
        return 1 if d else 0
    elif cmd == "stamp":
        stamp_baseline(engine)
        print(state(engine))
    elif cmd == "upgrade":
        upgrade(engine)
        print(state(engine))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
