import os
import tempfile
from pathlib import Path

_tmp = Path(tempfile.mkdtemp(prefix="agroorbit-test-"))
os.environ["DATABASE_URL"] = f"sqlite:///{(_tmp / 'test.db').as_posix()}"
os.environ["UPLOAD_DIR"] = str(_tmp / "uploads")
os.environ["POLICY_DIR"] = str(_tmp / "policies")
os.environ["NVIDIA_API_KEY"] = ""  # tests never call a model
os.environ["LANGSMITH_API_KEY"] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c
