from collections.abc import Iterator

import httpx
import pytest
from alembic import command
from conftest import Migrate
from pydantic import SecretStr
from sqlalchemy import Engine, inspect
from test_health import running_server


@pytest.fixture
def unmigrated_database(migrate: Migrate) -> Iterator[None]:
    migrate(command.downgrade, "base")
    yield
    migrate(command.upgrade, "head")


def test_data_survives_api_process_restart(database_url: SecretStr) -> None:
    with running_server(database_url) as first:
        created = httpx.post(
            f"{first.url}/ventures", json={"name": "Acme", "description": "Rockets"}, timeout=5
        )
        assert created.status_code == 201
    assert first.process.poll() is not None

    with running_server(database_url) as second:
        assert second.process.pid != first.process.pid
        loaded = httpx.get(f"{second.url}/ventures/{created.json()['id']}", timeout=5)

    assert loaded.status_code == 200
    assert loaded.json() == created.json()
    assert len(loaded.json()["stages"]) == 6


def test_updates_survive_api_process_restart(database_url: SecretStr) -> None:
    with running_server(database_url) as first:
        venture = httpx.post(f"{first.url}/ventures", json={"name": "Acme"}, timeout=5).json()
        venture_url = f"/ventures/{venture['id']}"
        patched = httpx.patch(
            first.url + venture_url,
            json={"name": "Globex", "description": "Updated"},
            timeout=5,
        )
        stage = httpx.patch(
            f"{first.url}{venture_url}/stages/prd", json={"status": "in_progress"}, timeout=5
        )
        assert (patched.status_code, stage.status_code) == (200, 200)

    with running_server(database_url) as second:
        loaded = httpx.get(second.url + venture_url, timeout=5).json()

    assert (loaded["name"], loaded["description"]) == ("Globex", "Updated")
    assert {item["kind"]: item["status"] for item in loaded["stages"]}["prd"] == "in_progress"


@pytest.mark.usefixtures("unmigrated_database")
def test_app_startup_does_not_run_migrations(database_url: SecretStr, engine: Engine) -> None:
    tables_before = set(inspect(engine).get_table_names())
    assert "ventures" not in tables_before

    with running_server(database_url):
        pass

    assert set(inspect(engine).get_table_names()) == tables_before
