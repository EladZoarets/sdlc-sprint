import importlib
from collections.abc import Callable, Iterator
from functools import partial
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from agent_workspace_api.models import Base
from agent_workspace_api.settings import Settings

API_DIR = Path(__file__).resolve().parents[1]

Migrate = Callable[[Callable[[Config, str], None], str], None]


class DatabaseUnderTest(BaseSettings):
    model_config = SettingsConfigDict(env_file=API_DIR / ".env", extra="ignore")

    test_database_url: SecretStr = SecretStr(
        "postgresql+psycopg://agent_workspace:agent_workspace@127.0.0.1:5432/agent_workspace_test"
    )


def run_alembic(engine: Engine, step: Callable[[Config, str], None], revision: str) -> None:
    config = Config(API_DIR / "alembic.ini")
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        step(config, revision)


@pytest.fixture(scope="session")
def database_url() -> SecretStr:
    return DatabaseUnderTest().test_database_url


@pytest.fixture(scope="session")
def engine(database_url: SecretStr) -> Iterator[Engine]:
    engine = create_engine(
        database_url.get_secret_value(),
        hide_parameters=True,
        connect_args={"connect_timeout": 5},
    )
    try:
        with engine.connect():
            pass
    except OperationalError:
        pytest.exit(
            "Cannot connect to the test Postgres database. Run `docker compose up -d postgres` "
            "from the repository root, or point TEST_DATABASE_URL at a running database.",
            returncode=1,
        )
    run_alembic(engine, command.upgrade, "head")
    yield engine
    engine.dispose()


@pytest.fixture(autouse=True)
def clean_database(engine: Engine) -> None:
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {tables} CASCADE"))


@pytest.fixture
def migrate(engine: Engine) -> Migrate:
    return partial(run_alembic, engine)


@pytest.fixture
def session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(engine)


@pytest.fixture
def app(database_url: SecretStr) -> FastAPI:
    create_app = importlib.import_module("agent_workspace_api.main").create_app
    application: FastAPI = create_app(Settings(database_url=database_url))
    return application


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client
