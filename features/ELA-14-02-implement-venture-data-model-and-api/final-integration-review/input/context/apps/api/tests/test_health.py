import os
import socket
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from typing import IO

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from agent_workspace_api.__main__ import resolve_port
from agent_workspace_api.main import create_app
from agent_workspace_api.settings import Settings

SERVE_COMMAND = (sys.executable, "-m", "agent_workspace_api")


def free_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port: int = listener.getsockname()[1]
    return port


@dataclass
class Server:
    url: str
    process: subprocess.Popen[bytes]
    log_file: IO[bytes]

    def stop(self) -> str:
        """Terminates the process and returns everything it wrote to stdout and stderr."""
        self.process.terminate()
        try:
            self.process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        self.log_file.seek(0)
        return self.log_file.read().decode()


def wait_until_healthy(server: Server) -> None:
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline and server.process.poll() is None:
        try:
            httpx.get(f"{server.url}/health", timeout=1).raise_for_status()
            return
        except httpx.TransportError:
            time.sleep(0.05)
    pytest.fail(f"The API server did not become healthy:\n{server.stop()}")


@contextmanager
def running_server(
    database_url: SecretStr,
    command: Sequence[str] = SERVE_COMMAND,
    env: Mapping[str, str] | None = None,
) -> Iterator[Server]:
    port = free_port()
    inherited = {name: value for name, value in os.environ.items() if name != "HOST"}
    process_env = inherited | {
        "DATABASE_URL": database_url.get_secret_value(),
        "PORT": str(port),
        **(env or {}),
    }
    with tempfile.TemporaryFile() as log_file:
        process = subprocess.Popen(
            command, env=process_env, stdout=log_file, stderr=subprocess.STDOUT
        )
        server = Server(f"http://127.0.0.1:{port}", process, log_file)
        try:
            wait_until_healthy(server)
            yield server
        finally:
            server.stop()


def unreachable_database_url(password: str = "hunter2") -> SecretStr:
    return SecretStr(
        f"postgresql+psycopg://agent_workspace:{password}@127.0.0.1:{free_port()}/agent_workspace"
    )


def test_health_returns_200_with_status_ok_json(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize("path", ["/nope", "/api/health"])
def test_health_unknown_prefixed_and_post_routes(client: TestClient, path: str) -> None:
    missing = client.get(path)
    posted = client.post("/health")

    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "route.not_found"
    assert posted.status_code == 405
    assert posted.json()["error"]["code"] == "route.method_not_allowed"
    assert posted.headers["allow"] == "GET"


def test_health_reachable_over_real_http(database_url: SecretStr) -> None:
    with running_server(database_url) as server:
        response = httpx.get(f"{server.url}/health", timeout=5)

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize(
    ("value", "port"),
    [(None, 3001), ("", 3001), ("abc", 3001), ("4000", 4000), ("8080", 8080)],
)
def test_port_resolution_falls_back_to_3001(value: str | None, port: int) -> None:
    assert resolve_port(value) == port


def test_create_app_returns_independent_instances(database_url: SecretStr) -> None:
    settings = Settings(database_url=database_url)
    first: FastAPI = create_app(settings)
    second: FastAPI = create_app(settings)
    assert first is not second
    assert first.state.engine is not second.state.engine

    with TestClient(second) as second_client:
        first_pool = first.state.engine.pool
        with TestClient(first) as first_client:
            assert first_client.get("/ventures").status_code == 200
        assert first.state.engine.pool is not first_pool

        assert second_client.get("/ventures").status_code == 200
        assert second_client.get("/health").status_code == 200


def test_health_succeeds_when_database_is_down() -> None:
    app = create_app(Settings(database_url=unreachable_database_url()))

    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
