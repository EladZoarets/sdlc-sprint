import base64
import logging
import sys
import uuid
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.exc import InterfaceError, ProgrammingError
from sqlalchemy.orm import Session
from test_health import running_server, unreachable_database_url

from agent_workspace_api.db import SessionDep, get_session
from agent_workspace_api.main import create_app
from agent_workspace_api.settings import Settings

MARKER = "s3cr3t-token"


@pytest.fixture
def venture(client: TestClient) -> dict[str, Any]:
    response = client.post("/ventures", json={"name": "Acme", "description": "Rockets"})
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def rejected_fields(response: httpx.Response) -> list[list[str | int]]:
    """Asserts the validation envelope and returns the location of each rejected field."""
    assert response.status_code == 422, response.text
    error = response.json()["error"]
    assert error["code"] == "request.invalid"
    assert error["message"]
    fields = error["details"]["fields"]
    for field in fields:
        assert set(field) == {"loc", "type", "message"}
        assert field["type"] and field["message"]
    return [field["loc"] for field in fields]


def stored(client: TestClient) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = client.get("/ventures").json()["items"]
    return items


def test_field_errors_are_actionable_and_do_not_echo_input(client: TestClient) -> None:
    response = client.post("/ventures", json={"name": MARKER + "x" * 300})

    assert rejected_fields(response) == [["body", "name"]]
    (field,) = response.json()["error"]["details"]["fields"]
    assert field["type"] == "string_too_long"
    assert "200" in field["message"]
    assert MARKER not in response.text
    assert "xxxx" not in response.text


def test_multiple_invalid_fields_are_all_reported(client: TestClient) -> None:
    response = client.post("/ventures", json={"description": "d" * 5001})

    assert rejected_fields(response) == [["body", "name"], ["body", "description"]]


def test_name_and_description_length_boundaries(client: TestClient) -> None:
    for payload in ({"name": "n"}, {"name": "n" * 200, "description": "d" * 5000}):
        created = client.post("/ventures", json=payload)
        assert created.status_code == 201, created.text
        url = f"/ventures/{created.json()['id']}"
        assert client.patch(url, json=payload).status_code == 200

    for field, value in (("name", "n" * 201), ("description", "d" * 5001)):
        on_create = client.post("/ventures", json={"name": "n", field: value})
        on_patch = client.patch(url, json={field: value})
        assert rejected_fields(on_create) == [["body", field]]
        assert rejected_fields(on_patch) == [["body", field]]
    assert len(stored(client)) == 2


@pytest.mark.parametrize("name", ["", "   ", " \t\n "])
def test_blank_name_is_rejected_after_stripping(
    client: TestClient, venture: dict[str, Any], name: str
) -> None:
    on_create = client.post("/ventures", json={"name": name})
    on_patch = client.patch(f"/ventures/{venture['id']}", json={"name": name})

    assert rejected_fields(on_create) == [["body", "name"]]
    assert rejected_fields(on_patch) == [["body", "name"]]
    assert stored(client) == [venture]


@pytest.mark.parametrize(
    ("body", "location"),
    [
        (None, ["body"]),
        (f'["{MARKER}"]', ["body"]),
        (f'"{MARKER}"', ["body"]),
        (f'{{"description": "{MARKER}"}}', ["body", "name"]),
        ('{"name": 987654321}', ["body", "name"]),
        (f'{{"name": ["{MARKER}"]}}', ["body", "name"]),
    ],
)
def test_missing_or_wrong_type_body_returns_422_envelope(
    client: TestClient, body: str | None, location: list[str]
) -> None:
    response = client.post("/ventures", content=body, headers={"content-type": "application/json"})

    assert rejected_fields(response) == [location]
    assert MARKER not in response.text
    assert "987654321" not in response.text
    assert stored(client) == []


@pytest.mark.parametrize("body", [f'{{"name": "{MARKER}"', f"{MARKER}", f'{{"name": {MARKER}}}'])
def test_malformed_json_returns_422_without_echoing_body(client: TestClient, body: str) -> None:
    response = client.post("/ventures", content=body, headers={"content-type": "application/json"})

    (location,) = rejected_fields(response)
    assert location[0] == "body"
    assert MARKER not in response.text
    assert stored(client) == []


def test_unknown_fields_are_rejected_without_echoing_values(
    client: TestClient, venture: dict[str, Any]
) -> None:
    url = f"/ventures/{venture['id']}"
    responses = [
        client.post("/ventures", json={"name": "Other", "owner": MARKER}),
        client.patch(url, json={"name": "Other", "owner": MARKER}),
        client.patch(f"{url}/stages/prd", json={"status": "failed", "owner": MARKER}),
    ]

    for response in responses:
        assert rejected_fields(response) == [["body", "owner"]]
        assert MARKER not in response.text
    assert stored(client) == [venture]


def test_empty_patch_returns_venture_empty_update(
    client: TestClient, venture: dict[str, Any]
) -> None:
    response = client.patch(f"/ventures/{venture['id']}", json={})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "venture.empty_update"
    assert stored(client) == [venture]


@pytest.mark.parametrize("payload", [{"name": None}, {"name": None, "description": "Changed"}])
def test_patch_explicit_null_name_is_rejected(
    client: TestClient, venture: dict[str, Any], payload: dict[str, str | None]
) -> None:
    response = client.patch(f"/ventures/{venture['id']}", json=payload)

    assert rejected_fields(response) == [["body", "name"]]
    assert stored(client) == [venture]


@pytest.mark.parametrize("payload", [{}, {"status": None}, {"status": MARKER}, {"status": 7351}])
def test_invalid_stage_status_value_returns_422(
    client: TestClient, venture: dict[str, Any], payload: dict[str, Any]
) -> None:
    response = client.patch(f"/ventures/{venture['id']}/stages/prd", json=payload)

    assert rejected_fields(response) == [["body", "status"]]
    assert MARKER not in response.text
    assert "7351" not in response.text
    assert stored(client) == [venture]


@pytest.mark.parametrize("limit", ["0", "201", "-1", MARKER])
def test_invalid_limit_returns_422(client: TestClient, limit: str) -> None:
    response = client.get("/ventures", params={"limit": limit})

    assert rejected_fields(response) == [["query", "limit"]]
    assert MARKER not in response.text


def encoded(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode()


VALID_TIME = b"2026-01-02T03:04:05+00:00"
VALID_ID = b"00000000-0000-0000-0000-000000000001"


@pytest.mark.parametrize(
    "cursor",
    [
        f"!!{MARKER}!!",
        "abc",
        "café",
        encoded(VALID_TIME + b"|" + VALID_ID) + "*",
        encoded(b"\xff\xfe\xfd"),
        encoded(VALID_TIME + VALID_ID),
        encoded(MARKER.encode() + b"|" + VALID_ID),
        encoded(VALID_TIME + b"|" + MARKER.encode()),
        encoded(VALID_TIME + b"|" + VALID_ID + b"|extra"),
    ],
)
def test_tampered_cursor_returns_invalid_cursor(client: TestClient, cursor: str) -> None:
    response = client.get("/ventures", params={"cursor": cursor})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "pagination.invalid_cursor"
    assert cursor not in response.text
    assert MARKER not in response.text


@pytest.mark.parametrize(
    ("method", "path", "location"),
    [
        ("GET", "/ventures/zzz-secret", ["path", "venture_id"]),
        ("PATCH", "/ventures/zzz-secret", ["path", "venture_id"]),
        ("GET", "/ventures/zzz-secret/stages", ["path", "venture_id"]),
        ("GET", "/ventures/zzz-secret/stages/prd", ["path", "venture_id"]),
        ("PATCH", "/ventures/zzz-secret/stages/prd", ["path", "venture_id"]),
        ("GET", f"/ventures/{uuid.UUID(int=1)}/stages/zzz-secret", ["path", "kind"]),
        ("PATCH", f"/ventures/{uuid.UUID(int=1)}/stages/zzz-secret", ["path", "kind"]),
    ],
)
def test_invalid_uuid_and_stage_kind_in_path_return_422(
    client: TestClient, method: str, path: str, location: list[str]
) -> None:
    valid_body = {"status": "failed"} if "/stages" in path else {"name": "Acme"}

    response = client.request(method, path, json=valid_body if method == "PATCH" else None)

    assert rejected_fields(response) == [location]
    assert "zzz" not in response.text
    # pydantic's own UUID message quotes the first offending character of the input.
    assert "found `" not in response.text


def test_db_unavailable_returns_503_without_leaking_url(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    database_url = unreachable_database_url("hunter2")
    venture_url = f"/ventures/{uuid.uuid4()}"

    with TestClient(create_app(Settings(database_url=database_url))) as client:
        responses = [
            client.get("/ventures"),
            client.post("/ventures", json={"name": "Acme"}),
            client.get(venture_url),
            client.patch(f"{venture_url}/stages/prd", json={"status": "failed"}),
        ]

    for response in responses:
        assert response.status_code == 503, response.text
        assert response.json()["error"]["code"] == "database.unavailable"
    output = caplog.text + "".join(response.text for response in responses)
    assert "OperationalError" in caplog.text
    for secret in ("hunter2", database_url.get_secret_value(), "postgresql", "127.0.0.1"):
        assert secret not in output


def test_database_interface_error_maps_to_503(
    app: FastAPI, caplog: pytest.LogCaptureFixture
) -> None:
    def broken_session() -> Iterator[Session]:
        raise InterfaceError(f"SELECT '{MARKER}'", None, Exception(MARKER))
        yield

    app.dependency_overrides[get_session] = broken_session

    with TestClient(app) as client:
        response = client.get("/ventures")

    assert response.status_code == 503
    assert response.json() == {
        "error": {
            "code": "database.unavailable",
            "message": "The database is unavailable. Try again later.",
            "details": {},
        }
    }
    assert MARKER not in caplog.text


# The marker reaches the server through the environment, so a traceback cannot quote it from source.
FAILING_SERVER = """
import os

import uvicorn

from agent_workspace_api.main import create_app

app = create_app()


@app.get("/boom")
def boom() -> None:
    raise RuntimeError(os.environ["FAILURE_TEXT"])


uvicorn.run(app, host="127.0.0.1", port=int(os.environ["PORT"]))
"""


def test_unhandled_error_returns_500_without_secrets_in_response_or_logs(
    database_url: SecretStr,
) -> None:
    command = (sys.executable, "-c", FAILING_SERVER)

    with running_server(database_url, command, env={"FAILURE_TEXT": MARKER}) as server:
        response = httpx.get(f"{server.url}/boom", timeout=5)
        output = server.stop()

    assert response.status_code == 500
    assert response.json() == {
        "error": {"code": "internal.error", "message": "An internal error occurred.", "details": {}}
    }
    assert "RuntimeError" in output
    assert MARKER not in output
    assert "Traceback" not in output
    assert database_url.get_secret_value() not in output


def test_database_statement_errors_hide_parameters(
    app: FastAPI, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    rendered: list[str] = []

    @app.get("/failing-statement")
    def failing_statement(session: SessionDep) -> None:
        try:
            session.execute(
                text("SELECT * FROM missing_table WHERE token = :token"), {"token": MARKER}
            )
        except ProgrammingError as error:
            rendered.append(str(error))
            raise

    with TestClient(app) as client:
        response = client.get("/failing-statement")

    assert response.status_code == 500
    (error_text,) = rendered
    assert "SQL parameters hidden" in error_text
    assert MARKER not in error_text + response.text + caplog.text
