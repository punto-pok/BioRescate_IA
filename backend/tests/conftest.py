"""Las pruebas corren contra la base TEST_DATABASE_URL, que se recrea al inicio."""
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from dotenv import dotenv_values

env = dotenv_values(Path(__file__).resolve().parent.parent / ".env")
test_url = os.environ.get("TEST_DATABASE_URL") or env.get("TEST_DATABASE_URL")
if not test_url:
    raise RuntimeError("Defina TEST_DATABASE_URL en backend/.env para correr las pruebas.")
os.environ["DATABASE_URL"] = test_url

from fastapi.testclient import TestClient  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.init_db import dev_key, init  # noqa: E402
from app.main import app  # noqa: E402

PASSWORD = get_settings().seed_password
EMAILS = {
    "admin": "admin@biorescate.co",
    "coord": "coordinador@biorescate.co",
    "analyst": "analista@biorescate.co",
    "brig": "brigadista@biorescate.co",
    "rescue": "rescatista@biorescate.co",
    "citizen": "ciudadano@biorescate.co",
}


@pytest.fixture(scope="session")
def client():
    init(reset=True)
    with TestClient(app, base_url="https://testserver") as c:
        yield c


@pytest.fixture(scope="session")
def tokens(client):
    out = {}
    for key, email in EMAILS.items():
        r = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
        assert r.status_code == 200, r.text
        out[key] = r.json()["token"]
    return out


@pytest.fixture
def auth(tokens):
    return lambda who: {"Authorization": f"Bearer {tokens[who]}"}


def ago(minutes: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(minutes=minutes)).isoformat()


def sensor_key(code: str) -> dict:
    return {"X-Sensor-Key": dev_key(code)}


_counter = iter(range(1, 10_000))


def unique(prefix: str) -> str:
    return f"{prefix}-{next(_counter):03d}"
