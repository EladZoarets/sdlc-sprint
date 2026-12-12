import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select, text
from sqlalchemy.orm import Session, sessionmaker
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from agent_workspace_api.models import AuditEvent, Run, Stage, Venture

PIPELINE = ["research", "prd", "architecture", "sdlc_run", "staging", "change_request"]


def create(client: TestClient, name: str = "Acme", **fields: Any) -> dict[str, Any]:
    response = client.post("/ventures", json={"name": name, **fields})
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def set_status(client: TestClient, venture_id: str, kind: str, status: str) -> None:
    response = client.patch(f"/ventures/{venture_id}/stages/{kind}", json={"status": status})
    assert response.status_code == 200, response.text


def statuses(client: TestClient, venture_id: str) -> dict[str, str]:
    response = client.get(f"/ventures/{venture_id}/stages")
    assert response.status_code == 200, response.text
    return {stage["kind"]: stage["status"] for stage in response.json()}


def count(session_factory: sessionmaker[Session], entity: type[Venture] | type[Stage]) -> int:
    with session_factory() as session:
        return session.scalar(select(func.count()).select_from(entity)) or 0


def transitions(session_factory: sessionmaker[Session]) -> list[tuple[str, str, str]]:
    query = select(AuditEvent).order_by(AuditEvent.sequence)
    with session_factory() as session:
        return [
            (str(event.from_status), str(event.to_status), event.actor)
            for event in session.scalars(query)
        ]


def save_ventures(session_factory: sessionmaker[Session], *ventures: Venture) -> None:
    with session_factory(expire_on_commit=False) as session, session.begin():
        session.add_all(ventures)


@contextmanager
def failing_writes(engine: Engine, trigger: str) -> Iterator[None]:
    """Makes the database raise for the writes that the given trigger clause selects."""
    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE FUNCTION forced_failure() RETURNS trigger LANGUAGE plpgsql AS "
                "$$ BEGIN RAISE EXCEPTION 'forced failure'; END $$"
            )
        )
        connection.execute(text(trigger))
    try:
        yield
    finally:
        with engine.begin() as connection:
            connection.execute(text("DROP FUNCTION forced_failure() CASCADE"))


def test_create_venture_returns_201_with_location_and_six_pending_stages(
    client: TestClient,
) -> None:
    response = client.post("/ventures", json={"name": "Acme", "description": "Rockets"})

    assert response.status_code == 201
    body = response.json()
    assert uuid.UUID(body["id"])
    assert response.headers["location"] == f"/ventures/{body['id']}"
    assert (body["name"], body["description"]) == ("Acme", "Rockets")
    assert datetime.fromisoformat(body["created_at"]).utcoffset() is not None
    assert datetime.fromisoformat(body["updated_at"]).utcoffset() is not None
    assert [stage["kind"] for stage in body["stages"]] == PIPELINE
    assert {stage["status"] for stage in body["stages"]} == {"pending"}


@pytest.mark.parametrize("payload", [{"name": "Acme"}, {"name": "Acme", "description": None}])
def test_create_venture_without_description_returns_null_description(
    client: TestClient, payload: dict[str, Any]
) -> None:
    response = client.post("/ventures", json=payload)

    assert response.status_code == 201
    assert response.json()["description"] is None


def test_create_venture_strips_surrounding_whitespace(
    client: TestClient, session_factory: sessionmaker[Session]
) -> None:
    body = create(client, "  Acme \n", description="\t Rockets  ")

    assert (body["name"], body["description"]) == ("Acme", "Rockets")
    with session_factory() as session:
        stored = session.get_one(Venture, uuid.UUID(body["id"]))
        assert (stored.name, stored.description) == ("Acme", "Rockets")


def test_create_venture_is_atomic_when_stage_creation_fails(
    client: TestClient, engine: Engine, session_factory: sessionmaker[Session]
) -> None:
    trigger = (
        "CREATE TRIGGER forced_failure BEFORE INSERT ON stages FOR EACH ROW "
        "WHEN (NEW.kind = 'staging') EXECUTE FUNCTION forced_failure()"
    )
    with failing_writes(engine, trigger):
        response = client.post("/ventures", json={"name": "Acme"})

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal.error"
    assert count(session_factory, Venture) == 0
    assert count(session_factory, Stage) == 0


class CommitProbe:
    """Records what a separate session sees at the moment each response starts."""

    def __init__(self, app: ASGIApp, session_factory: sessionmaker[Session]) -> None:
        self.app = app
        self.session_factory = session_factory
        self.seen: list[list[str]] = []

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        async def probe(message: Message) -> None:
            if message["type"] == "http.response.start":
                with self.session_factory() as session:
                    self.seen.append(list(session.scalars(select(Venture.name))))
            await send(message)

        await self.app(scope, receive, probe)


def test_write_is_committed_before_success_response(
    app: FastAPI, engine: Engine, session_factory: sessionmaker[Session]
) -> None:
    probe = CommitProbe(app, session_factory)
    with TestClient(probe) as client:
        venture = create(client, "Acme")
        assert client.patch(f"/ventures/{venture['id']}", json={"name": "Globex"}).is_success
        assert probe.seen == [["Acme"], ["Globex"]]

        trigger = (
            "CREATE CONSTRAINT TRIGGER forced_failure AFTER INSERT OR UPDATE ON ventures "
            "DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION forced_failure()"
        )
        with failing_writes(engine, trigger):
            created = client.post("/ventures", json={"name": "Initech"})
            patched = client.patch(f"/ventures/{venture['id']}", json={"name": "Umbrella"})

    for response in (created, patched):
        assert response.status_code == 500
        assert response.json()["error"]["code"] == "internal.error"
    assert probe.seen[-1] == ["Globex"]


def test_list_ventures_empty_database(client: TestClient) -> None:
    response = client.get("/ventures")

    assert response.status_code == 200
    assert response.json() == {"items": [], "next_cursor": None}


def test_list_ventures_paginates_with_cursor(client: TestClient) -> None:
    for name in ("One", "Two", "Three"):
        create(client, name)

    first = client.get("/ventures", params={"limit": 2}).json()
    second = client.get("/ventures", params={"limit": 2, "cursor": first["next_cursor"]}).json()

    assert [item["name"] for item in first["items"]] == ["One", "Two"]
    assert first["next_cursor"]
    assert [item["name"] for item in second["items"]] == ["Three"]
    assert second["next_cursor"] is None


def test_list_ventures_exact_page_boundary_has_no_next_cursor(client: TestClient) -> None:
    for name in ("One", "Two"):
        create(client, name)

    page = client.get("/ventures", params={"limit": 2}).json()

    assert len(page["items"]) == 2
    assert page["next_cursor"] is None


def test_list_ventures_tie_on_created_at_neither_skips_nor_repeats(
    client: TestClient, session_factory: sessionmaker[Session]
) -> None:
    created_at = datetime(2026, 1, 2, 3, 4, 5, 123456, tzinfo=UTC)
    ids = [uuid.UUID(int=number) for number in (3, 1, 4, 2)]
    save_ventures(
        session_factory,
        *(Venture(id=value, name=str(value.int), created_at=created_at) for value in ids),
    )

    walked: list[str] = []
    cursor: str | None = None
    for _ in ids:
        params: dict[str, str | int] = {"limit": 1} | ({"cursor": cursor} if cursor else {})
        page = client.get("/ventures", params=params).json()
        walked.extend(item["id"] for item in page["items"])
        cursor = page["next_cursor"]

    assert cursor is None
    assert walked == [str(value) for value in sorted(ids)]


def test_list_ventures_default_limit_is_fifty(
    client: TestClient, session_factory: sessionmaker[Session]
) -> None:
    save_ventures(session_factory, *(Venture(name=str(number)) for number in range(51)))

    page = client.get("/ventures").json()

    assert len(page["items"]) == 50
    assert page["next_cursor"]


@pytest.mark.parametrize("limit", [1, 200])
def test_list_ventures_accepts_limit_boundaries(
    client: TestClient, session_factory: sessionmaker[Session], limit: int
) -> None:
    save_ventures(session_factory, *(Venture(name=str(number)) for number in range(201)))

    response = client.get("/ventures", params={"limit": limit})

    assert response.status_code == 200
    assert len(response.json()["items"]) == limit


def test_list_ventures_embeds_stages_in_pipeline_order(client: TestClient) -> None:
    first, second = create(client, "One"), create(client, "Two")
    set_status(client, first["id"], "architecture", "cancelled")
    set_status(client, first["id"], "research", "in_progress")

    items = client.get("/ventures").json()["items"]

    for item, venture in zip(items, (first, second), strict=True):
        assert [stage["kind"] for stage in item["stages"]] == PIPELINE
        assert {stage["id"] for stage in item["stages"]} == {
            stage["id"] for stage in venture["stages"]
        }
    assert [stage["status"] for stage in items[0]["stages"]] == [
        "in_progress",
        "pending",
        "cancelled",
        "pending",
        "pending",
        "pending",
    ]


def test_get_venture_returns_venture_with_current_stages(client: TestClient) -> None:
    created = create(client, description="Rockets")
    set_status(client, created["id"], "prd", "cancelled")

    response = client.get(f"/ventures/{created['id']}")

    assert response.status_code == 200
    body = response.json()
    for field in ("id", "name", "description", "created_at", "updated_at"):
        assert body[field] == created[field]
    assert [stage["kind"] for stage in body["stages"]] == PIPELINE
    assert {stage["kind"]: stage["status"] for stage in body["stages"]} == {
        kind: "cancelled" if kind == "prd" else "pending" for kind in PIPELINE
    }


def test_get_unknown_venture_returns_404(client: TestClient) -> None:
    create(client)

    response = client.get(f"/ventures/{uuid.uuid4()}")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "venture.not_found"


def test_patch_venture_name_keeps_description_and_advances_updated_at(
    client: TestClient,
) -> None:
    created = create(client, description="Rockets")

    response = client.patch(f"/ventures/{created['id']}", json={"name": "Globex"})

    assert response.status_code == 200
    body = response.json()
    assert (body["name"], body["description"]) == ("Globex", "Rockets")
    assert body["created_at"] == created["created_at"]
    assert datetime.fromisoformat(body["updated_at"]) > datetime.fromisoformat(
        created["updated_at"]
    )
    assert client.get(f"/ventures/{created['id']}").json() == body


def test_patch_venture_null_description_clears_it(client: TestClient) -> None:
    created = create(client, description="Rockets")

    response = client.patch(f"/ventures/{created['id']}", json={"description": None})

    assert response.status_code == 200
    assert (response.json()["name"], response.json()["description"]) == ("Acme", None)
    assert client.get(f"/ventures/{created['id']}").json() == response.json()


def test_patch_unknown_venture_returns_404(
    client: TestClient, session_factory: sessionmaker[Session]
) -> None:
    create(client)

    response = client.patch(f"/ventures/{uuid.uuid4()}", json={"name": "Globex"})

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "venture.not_found"
    assert count(session_factory, Venture) == 1


def test_list_stages_returns_pipeline_order(client: TestClient) -> None:
    venture = create(client)
    set_status(client, venture["id"], "architecture", "cancelled")

    response = client.get(f"/ventures/{venture['id']}/stages")

    assert response.status_code == 200
    assert [stage["kind"] for stage in response.json()] == PIPELINE


def test_get_single_stage_by_kind(client: TestClient) -> None:
    venture, other = create(client, "One"), create(client, "Two")
    set_status(client, venture["id"], "sdlc_run", "cancelled")
    set_status(client, other["id"], "research", "in_progress")

    response = client.get(f"/ventures/{venture['id']}/stages/sdlc_run")

    assert response.status_code == 200
    body = response.json()
    assert (body["kind"], body["status"]) == ("sdlc_run", "cancelled")
    assert body["venture_id"] == venture["id"]


@pytest.mark.parametrize(
    ("method", "suffix", "payload"),
    [
        ("GET", "", None),
        ("GET", "/prd", None),
        ("PATCH", "/prd", {"status": "in_progress"}),
    ],
)
def test_stage_endpoints_return_404_for_unknown_venture(
    client: TestClient, method: str, suffix: str, payload: dict[str, str] | None
) -> None:
    create(client)

    response = client.request(method, f"/ventures/{uuid.uuid4()}/stages{suffix}", json=payload)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "venture.not_found"


def test_patch_valid_edge_persists_and_records_event(
    client: TestClient, session_factory: sessionmaker[Session]
) -> None:
    venture = create(client)
    url = f"/ventures/{venture['id']}/stages/research"

    response = client.patch(url, json={"status": "cancelled"})

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    assert client.get(url).json() == response.json()
    assert transitions(session_factory) == [("pending", "cancelled", "api")]


def test_patch_invalid_edge_returns_409_with_from_to_details(
    client: TestClient, session_factory: sessionmaker[Session]
) -> None:
    venture = create(client)

    response = client.patch(
        f"/ventures/{venture['id']}/stages/research", json={"status": "awaiting_approval"}
    )

    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "stage.invalid_transition"
    assert error["details"] == {"from": "pending", "to": "awaiting_approval"}
    assert statuses(client, venture["id"])["research"] == "pending"
    assert transitions(session_factory) == []


def test_same_status_transition_is_noop_without_event(
    client: TestClient, session_factory: sessionmaker[Session]
) -> None:
    venture = create(client)
    url = f"/ventures/{venture['id']}/stages/research"

    first = client.patch(url, json={"status": "in_progress"})
    second = client.patch(url, json={"status": "in_progress"})

    assert (first.status_code, second.status_code) == (200, 200)
    assert second.json() == first.json()
    assert client.get(url).json()["status"] == "in_progress"
    assert transitions(session_factory) == [("pending", "in_progress", "api")]


def test_patch_never_creates_run(
    client: TestClient, session_factory: sessionmaker[Session]
) -> None:
    venture = create(client)

    set_status(client, venture["id"], "research", "in_progress")

    with session_factory() as session:
        assert session.scalar(select(func.count()).select_from(Run)) == 0


def test_patch_prd_in_progress_while_research_pending_returns_409(client: TestClient) -> None:
    venture = create(client)

    response = client.patch(f"/ventures/{venture['id']}/stages/prd", json={"status": "in_progress"})

    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "stage.prerequisite_not_approved"
    assert error["details"] == {"blocking": ["research"]}
    assert statuses(client, venture["id"])["prd"] == "pending"


def test_patch_stage_changes_only_the_target_stage(client: TestClient) -> None:
    target, other = create(client, "One"), create(client, "Two")

    set_status(client, target["id"], "prd", "cancelled")

    assert statuses(client, target["id"]) == {
        kind: "cancelled" if kind == "prd" else "pending" for kind in PIPELINE
    }
    assert statuses(client, other["id"]) == dict.fromkeys(PIPELINE, "pending")


@pytest.mark.parametrize("decision", ["approved", "rejected"])
@pytest.mark.parametrize("current", ["pending", "in_progress", "cancelled"])
def test_patch_gate_decision_statuses_still_return_422(
    client: TestClient, current: str, decision: str
) -> None:
    venture = create(client)
    if current != "pending":
        set_status(client, venture["id"], "research", current)

    response = client.patch(f"/ventures/{venture['id']}/stages/research", json={"status": decision})

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "stage.gate_decision_not_allowed"
    assert "approval flow" in error["message"]
    assert statuses(client, venture["id"])["research"] == current


def test_venture_routes_are_not_prefixed_with_api(client: TestClient) -> None:
    assert client.get("/ventures").status_code == 200

    response = client.get("/api/ventures")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "route.not_found"


@pytest.mark.parametrize("suffix", ["", "/stages/prd"])
def test_unsupported_methods_return_405_envelope(client: TestClient, suffix: str) -> None:
    url = f"/ventures/{create(client)['id']}{suffix}"

    response = client.delete(url)

    assert response.status_code == 405
    assert response.json()["error"]["code"] == "route.method_not_allowed"
    assert client.get(url).status_code == 200
