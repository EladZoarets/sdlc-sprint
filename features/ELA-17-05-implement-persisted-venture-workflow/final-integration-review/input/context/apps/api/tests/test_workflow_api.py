import uuid
from itertools import permutations
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, sessionmaker
from test_ventures_api import create, set_status, statuses

from agent_workspace_api.errors import ApiError
from agent_workspace_api.models import (
    Approval,
    ApprovalDecision,
    AuditEvent,
    Run,
    RunStatus,
    Stage,
    StageKind,
    StageStatus,
)
from agent_workspace_api.workflow import GATED_STAGES, transition_stage

SessionFactory = sessionmaker[Session]

ALLOWED_EDGES = {
    ("pending", "in_progress"),
    ("pending", "cancelled"),
    ("in_progress", "awaiting_approval"),
    ("in_progress", "approved"),
    ("in_progress", "failed"),
    ("in_progress", "cancelled"),
    ("awaiting_approval", "approved"),
    ("awaiting_approval", "rejected"),
    ("awaiting_approval", "cancelled"),
    ("failed", "in_progress"),
    ("failed", "cancelled"),
    ("rejected", "in_progress"),
    ("rejected", "cancelled"),
}


def stage_url(venture_id: str, kind: str, action: str) -> str:
    return f"/ventures/{venture_id}/stages/{kind}/{action}"


def start(client: TestClient, venture_id: str, kind: str, key: str | None = None) -> Any:
    headers = {} if key is None else {"Idempotency-Key": key}
    return client.post(stage_url(venture_id, kind, "runs"), headers=headers)


def decide(client: TestClient, venture_id: str, kind: str, action: str) -> Any:
    return client.post(stage_url(venture_id, kind, action), json={"decided_by": "Dana"})


def cancel(client: TestClient, venture_id: str, kind: str) -> Any:
    return client.post(stage_url(venture_id, kind, "cancel"))


def events(client: TestClient, venture_id: str, **params: Any) -> list[dict[str, Any]]:
    response = client.get(f"/ventures/{venture_id}/events", params=params)
    assert response.status_code == 200, response.text
    items: list[dict[str, Any]] = response.json()["items"]
    return items


def error_of(response: Any, status_code: int, code: str) -> dict[str, Any]:
    assert response.status_code == status_code, response.text
    error: dict[str, Any] = response.json()["error"]
    assert error["code"] == code
    return error


def count(session_factory: SessionFactory, entity: type[Run | Approval | AuditEvent]) -> int:
    with session_factory() as session:
        return session.scalar(select(func.count()).select_from(entity)) or 0


def stage_row(session: Session, venture_id: str, kind: str) -> Stage:
    return session.scalars(
        select(Stage).where(Stage.venture_id == uuid.UUID(venture_id), Stage.kind == kind)
    ).one()


def force_status(session_factory: SessionFactory, venture_id: str, kind: str, status: str) -> None:
    with session_factory.begin() as session:
        stage_row(session, venture_id, kind).status = StageStatus(status)


def finish_run(
    session_factory: SessionFactory,
    venture_id: str,
    kind: str,
    run_status: RunStatus,
    stage_status: str,
    **fields: Any,
) -> None:
    """Stands in for the worker: ends the stage's active run and moves the stage."""
    with session_factory.begin() as session:
        stage = stage_row(session, venture_id, kind)
        run = session.scalars(
            select(Run).where(Run.stage_id == stage.id, Run.status == RunStatus.QUEUED)
        ).one()
        run.status = run_status
        for name, value in fields.items():
            setattr(run, name, value)
        stage.status = StageStatus(stage_status)


def await_approval(
    client: TestClient, session_factory: SessionFactory, venture_id: str, kind: str
) -> None:
    assert start(client, venture_id, kind).status_code == 202
    finish_run(session_factory, venture_id, kind, RunStatus.SUCCEEDED, "awaiting_approval")


def apply_transition(
    session_factory: SessionFactory,
    venture_id: str,
    kind: str,
    target: str,
    approval: bool = False,
) -> None:
    with session_factory.begin() as session:
        stage = stage_row(session, venture_id, kind)
        transition_stage(session, stage, StageStatus(target), actor="test", approval=approval)


def test_start_research_queues_run_and_moves_stage_in_progress(client: TestClient) -> None:
    venture = create(client)

    response = start(client, venture["id"], "research")

    assert response.status_code == 202, response.text
    run = response.json()
    assert (run["status"], run["attempt"]) == ("queued", 0)
    assert statuses(client, venture["id"])["research"] == "in_progress"
    recorded = events(client, venture["id"])
    assert [(event["event_type"], event["run_id"]) for event in recorded] == [
        ("run.queued", run["id"]),
        ("stage.transitioned", run["id"]),
    ]


@pytest.mark.parametrize(("source", "target"), list(permutations(StageStatus, 2)))
def test_transition_table_allows_only_configured_edges(
    client: TestClient,
    session_factory: SessionFactory,
    source: StageStatus,
    target: StageStatus,
) -> None:
    venture_id = create(client)["id"]
    force_status(session_factory, venture_id, "staging", source)

    if (source.value, target.value) in ALLOWED_EDGES:
        apply_transition(session_factory, venture_id, "staging", target)
        assert statuses(client, venture_id)["staging"] == target
        assert [
            (event["event_type"], event["from_status"], event["to_status"])
            for event in events(client, venture_id)
        ] == [("stage.transitioned", source, target)]
    else:
        with pytest.raises(ApiError) as refused:
            apply_transition(session_factory, venture_id, "staging", target)
        assert (refused.value.status_code, refused.value.code) == (409, "stage.invalid_transition")
        assert statuses(client, venture_id)["staging"] == source
        assert events(client, venture_id) == []


@pytest.mark.parametrize("terminal", ["approved", "cancelled"])
def test_approved_and_cancelled_are_terminal(
    client: TestClient, session_factory: SessionFactory, terminal: str
) -> None:
    venture_id = create(client)["id"]
    force_status(session_factory, venture_id, "research", terminal)

    for target in set(StageStatus) - {StageStatus(terminal)}:
        with pytest.raises(ApiError) as refused:
            apply_transition(session_factory, venture_id, "research", target, approval=True)
        assert refused.value.code == "stage.invalid_transition"
        assert refused.value.details == {"from": terminal, "to": target.value}


def test_gated_stages_constant_matches_research_prd_architecture(
    client: TestClient, session_factory: SessionFactory
) -> None:
    assert GATED_STAGES == {StageKind.RESEARCH, StageKind.PRD, StageKind.ARCHITECTURE}
    venture_id = create(client)["id"]
    for kind in sorted(GATED_STAGES):
        force_status(session_factory, venture_id, kind, "awaiting_approval")
        with pytest.raises(ApiError):
            apply_transition(session_factory, venture_id, kind, "approved")
        apply_transition(session_factory, venture_id, kind, "approved", approval=True)
        assert statuses(client, venture_id)[kind] == "approved"


def test_gated_stage_cannot_reach_approved_without_approval_flag(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = create(client)["id"]
    force_status(session_factory, venture_id, "research", "in_progress")

    with pytest.raises(ApiError) as refused:
        apply_transition(session_factory, venture_id, "research", "approved")

    assert refused.value.code == "stage.invalid_transition"
    assert statuses(client, venture_id)["research"] == "in_progress"


def test_start_with_same_idempotency_key_replays_same_run(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = create(client)["id"]

    first = start(client, venture_id, "research", key="k-1")
    second = start(client, venture_id, "research", key="k-1")

    assert (first.status_code, second.status_code) == (202, 200)
    assert second.json() == first.json()
    assert count(session_factory, Run) == 1
    assert len(events(client, venture_id, event_type="run.queued")) == 1


def test_idempotency_key_replay_after_completion_does_not_requeue(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = create(client)["id"]
    first = start(client, venture_id, "research", key="k-1").json()
    finish_run(session_factory, venture_id, "research", RunStatus.SUCCEEDED, "awaiting_approval")

    replay = start(client, venture_id, "research", key="k-1")

    assert replay.status_code == 200
    assert (replay.json()["id"], replay.json()["status"]) == (first["id"], "succeeded")
    assert count(session_factory, Run) == 1
    assert statuses(client, venture_id)["research"] == "awaiting_approval"


def test_idempotency_key_over_200_chars_returns_422(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = create(client)["id"]

    error_of(start(client, venture_id, "research", key="k" * 201), 422, "request.invalid")

    assert count(session_factory, Run) == 0
    assert start(client, venture_id, "research", key="k" * 200).status_code == 202


def test_second_start_without_key_while_active_returns_409(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = create(client)["id"]
    assert start(client, venture_id, "research").status_code == 202

    error_of(start(client, venture_id, "research"), 409, "run.already_active")
    assert count(session_factory, Run) == 1

    # A manual PATCH to failed leaves the run queued, so the database index refuses the start.
    set_status(client, venture_id, "research", "failed")
    error_of(start(client, venture_id, "research"), 409, "run.already_active")
    assert count(session_factory, Run) == 1
    assert statuses(client, venture_id)["research"] == "failed"


def test_start_prd_before_research_approved_returns_409(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = create(client)["id"]

    error = error_of(start(client, venture_id, "prd"), 409, "stage.prerequisite_not_approved")

    assert error["details"] == {"blocking": ["research"]}
    assert count(session_factory, Run) == 0
    assert count(session_factory, AuditEvent) == 0
    assert statuses(client, venture_id)["prd"] == "pending"


def test_blocking_lists_all_unapproved_predecessors_in_pipeline_order(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = create(client)["id"]
    force_status(session_factory, venture_id, "prd", "approved")

    error = error_of(start(client, venture_id, "staging"), 409, "stage.prerequisite_not_approved")

    assert error["details"] == {"blocking": ["research", "architecture", "sdlc_run"]}


def test_awaiting_approval_predecessor_still_blocks(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = create(client)["id"]
    await_approval(client, session_factory, venture_id, "research")

    error_of(start(client, venture_id, "prd"), 409, "stage.prerequisite_not_approved")


def test_cancelled_predecessor_permanently_blocks_successor(client: TestClient) -> None:
    venture_id = create(client)["id"]
    assert cancel(client, venture_id, "research").status_code == 200

    error = error_of(start(client, venture_id, "prd"), 409, "stage.prerequisite_not_approved")

    assert error["details"] == {"blocking": ["research"]}
    error_of(start(client, venture_id, "research"), 409, "stage.invalid_transition")


def test_approve_awaiting_stage_records_approval(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = create(client)["id"]
    await_approval(client, session_factory, venture_id, "research")

    response = decide(client, venture_id, "research", "approve")

    assert response.status_code == 200, response.text
    assert (response.json()["kind"], response.json()["status"]) == ("research", "approved")
    with session_factory() as session:
        approval = session.scalars(select(Approval)).one()
        assert (approval.decision, approval.decided_by, approval.comment) == (
            ApprovalDecision.APPROVED,
            "Dana",
            None,
        )
    (recorded,) = events(client, venture_id, event_type="approval.recorded")
    assert recorded["actor"] == "Dana"


def test_approve_does_not_auto_start_next_stage(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = create(client)["id"]
    await_approval(client, session_factory, venture_id, "research")

    assert decide(client, venture_id, "research", "approve").status_code == 200

    assert statuses(client, venture_id)["prd"] == "pending"
    assert client.get(stage_url(venture_id, "prd", "runs")).json() == []
    assert start(client, venture_id, "prd").status_code == 202


def test_reject_awaiting_stage_moves_to_rejected(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = create(client)["id"]
    await_approval(client, session_factory, venture_id, "research")

    response = client.post(
        stage_url(venture_id, "research", "reject"),
        json={"decided_by": "Dana", "comment": "Needs sources"},
    )

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "rejected"
    with session_factory() as session:
        approval = session.scalars(select(Approval)).one()
        assert (approval.decision, approval.comment) == (ApprovalDecision.REJECTED, "Needs sources")
    assert len(events(client, venture_id, event_type="approval.recorded")) == 1


@pytest.mark.parametrize("action", ["approve", "reject"])
@pytest.mark.parametrize(
    "status", ["pending", "in_progress", "approved", "rejected", "failed", "cancelled"]
)
def test_approve_or_reject_when_not_awaiting_returns_409(
    client: TestClient, session_factory: SessionFactory, status: str, action: str
) -> None:
    venture_id = create(client)["id"]
    force_status(session_factory, venture_id, "research", status)

    error_of(decide(client, venture_id, "research", action), 409, "stage.not_awaiting_approval")

    assert count(session_factory, Approval) == 0
    assert statuses(client, venture_id)["research"] == status


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"decided_by": ""},
        {"decided_by": "   "},
        {"decided_by": "d" * 201},
        {"decided_by": "Dana", "comment": "c" * 5001},
    ],
)
def test_decision_body_validation(
    client: TestClient, session_factory: SessionFactory, body: dict[str, str]
) -> None:
    venture_id = create(client)["id"]
    force_status(session_factory, venture_id, "research", "awaiting_approval")

    response = client.post(stage_url(venture_id, "research", "approve"), json=body)

    error_of(response, 422, "request.invalid")
    assert statuses(client, venture_id)["research"] == "awaiting_approval"


def test_reject_then_restart_creates_new_run(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = create(client)["id"]
    await_approval(client, session_factory, venture_id, "research")
    (first,) = client.get(stage_url(venture_id, "research", "runs")).json()
    assert decide(client, venture_id, "research", "reject").status_code == 200

    response = start(client, venture_id, "research")

    assert response.status_code == 202
    assert response.json()["id"] != first["id"]
    assert statuses(client, venture_id)["research"] == "in_progress"


def test_restart_failed_stage_creates_new_run(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = create(client)["id"]
    first = start(client, venture_id, "research").json()
    finish_run(session_factory, venture_id, "research", RunStatus.FAILED, "failed")

    response = start(client, venture_id, "research")

    assert response.status_code == 202
    assert (response.json()["status"], response.json()["id"] != first["id"]) == ("queued", True)
    assert statuses(client, venture_id)["research"] == "in_progress"


@pytest.mark.parametrize("status", ["approved", "cancelled"])
def test_start_on_approved_or_cancelled_stage_returns_409(
    client: TestClient, session_factory: SessionFactory, status: str
) -> None:
    venture_id = create(client)["id"]
    force_status(session_factory, venture_id, "research", status)

    error = error_of(start(client, venture_id, "research"), 409, "stage.invalid_transition")

    assert error["details"] == {"from": status, "to": "in_progress"}
    assert count(session_factory, Run) == 0


def test_cancel_already_cancelled_is_noop(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = create(client)["id"]
    first = cancel(client, venture_id, "research")
    recorded = count(session_factory, AuditEvent)

    second = cancel(client, venture_id, "research")

    assert (first.status_code, second.status_code) == (200, 200)
    assert second.json() == first.json()
    assert count(session_factory, AuditEvent) == recorded


def test_cancel_approved_stage_returns_409(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = create(client)["id"]
    force_status(session_factory, venture_id, "research", "approved")

    error = error_of(cancel(client, venture_id, "research"), 409, "stage.invalid_transition")

    assert error["details"] == {"from": "approved", "to": "cancelled"}
    assert statuses(client, venture_id)["research"] == "approved"


def test_cancel_pending_stage_without_run(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = create(client)["id"]

    response = cancel(client, venture_id, "research")

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    assert count(session_factory, Run) == 0
    assert [event["event_type"] for event in events(client, venture_id)] == ["stage.transitioned"]


def test_list_runs_returns_newest_attempt_first_with_errors(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = create(client)["id"]
    first = start(client, venture_id, "research").json()
    finish_run(
        session_factory,
        venture_id,
        "research",
        RunStatus.FAILED,
        "failed",
        attempt=3,
        error_code="executor.RuntimeError",
        error_message="The stage executor failed.",
    )
    second = start(client, venture_id, "research").json()

    response = client.get(stage_url(venture_id, "research", "runs"))

    assert response.status_code == 200
    assert [
        (run["id"], run["status"], run["attempt"], run["error_code"], run["error_message"])
        for run in response.json()
    ] == [
        (second["id"], "queued", 0, None, None),
        (first["id"], "failed", 3, "executor.RuntimeError", "The stage executor failed."),
    ]


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "stages/research/runs"),
        ("GET", "stages/research/runs"),
        ("POST", "stages/research/approve"),
        ("POST", "stages/research/reject"),
        ("POST", "stages/research/cancel"),
        ("GET", "stages/research/artifacts"),
        ("GET", "events"),
    ],
)
def test_workflow_routes_return_404_for_unknown_venture_or_stage(
    client: TestClient, session_factory: SessionFactory, method: str, path: str
) -> None:
    venture_id = create(client)["id"]
    body = {"decided_by": "Dana"} if path.endswith(("approve", "reject")) else None

    unknown = client.request(method, f"/ventures/{uuid.uuid4()}/{path}", json=body)
    error_of(unknown, 404, "venture.not_found")

    if path != "events":
        with session_factory.begin() as session:
            session.execute(delete(Stage).where(Stage.kind == StageKind.RESEARCH))
        missing = client.request(method, f"/ventures/{venture_id}/{path}", json=body)
        error_of(missing, 404, "stage.not_found")
    assert count(session_factory, Run) == 0
    assert count(session_factory, AuditEvent) == 0


def test_api_error_envelope_carries_details(client: TestClient) -> None:
    venture_id = create(client)["id"]

    response = start(client, venture_id, "architecture")

    assert response.status_code == 409
    assert response.json() == {
        "error": {
            "code": "stage.prerequisite_not_approved",
            "message": "Earlier stages must be approved first.",
            "details": {"blocking": ["research", "prd"]},
        }
    }


def test_refused_command_persists_no_audit_event(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = create(client)["id"]
    assert start(client, venture_id, "research").status_code == 202
    force_status(session_factory, venture_id, "research", "approved")
    recorded = count(session_factory, AuditEvent)

    error_of(start(client, venture_id, "architecture"), 409, "stage.prerequisite_not_approved")
    error_of(decide(client, venture_id, "prd", "approve"), 409, "stage.not_awaiting_approval")
    # Cancel records run.cancelled before the stage refuses, so this must roll back.
    error_of(cancel(client, venture_id, "research"), 409, "stage.invalid_transition")

    assert count(session_factory, AuditEvent) == recorded
    with session_factory() as session:
        assert session.scalars(select(Run.status)).all() == [RunStatus.QUEUED]


def several_events(client: TestClient) -> str:
    """Six events: two from a start, two from cancelling it, one per other cancelled stage."""
    venture_id: str = create(client)["id"]
    assert start(client, venture_id, "research").status_code == 202
    for kind in ("research", "prd", "staging"):
        assert cancel(client, venture_id, kind).status_code == 200
    return venture_id


def test_events_endpoint_orders_by_sequence(client: TestClient) -> None:
    venture_id = several_events(client)

    items = events(client, venture_id)

    sequences = [item["sequence"] for item in items]
    assert sequences == sorted(set(sequences))
    assert [item["event_type"] for item in items] == [
        "run.queued",
        "stage.transitioned",
        "run.cancelled",
        "stage.transitioned",
        "stage.transitioned",
        "stage.transitioned",
    ]
    assert items[0]["created_at"] == items[1]["created_at"]


def test_events_cursor_round_trip_covers_all_events(client: TestClient) -> None:
    venture_id = several_events(client)
    url = f"/ventures/{venture_id}/events"

    pages: list[list[dict[str, Any]]] = []
    params: dict[str, str | int] = {"limit": 2}
    while True:
        page = client.get(url, params=params).json()
        pages.append(page["items"])
        if page["next_cursor"] is None:
            break
        params["cursor"] = page["next_cursor"]

    assert [len(page) for page in pages] == [2, 2, 2]
    assert [item for page in pages for item in page] == events(client, venture_id)


def test_events_filter_by_stage_and_event_type(client: TestClient) -> None:
    venture_id = several_events(client)
    every = events(client, venture_id)

    by_stage = events(client, venture_id, stage="research")
    by_type = events(client, venture_id, event_type="stage.transitioned")
    both = events(client, venture_id, stage="research", event_type="stage.transitioned")

    assert by_stage == [item for item in every if item["stage_kind"] == "research"]
    assert by_type == [item for item in every if item["event_type"] == "stage.transitioned"]
    assert both == [item for item in by_stage if item["event_type"] == "stage.transitioned"]
    assert (len(by_stage), len(by_type), len(both)) == (4, 4, 2)


@pytest.mark.parametrize(
    ("params", "code"),
    [
        ({"cursor": "not base64!"}, "pagination.invalid_cursor"),
        ({"cursor": "YWJj"}, "pagination.invalid_cursor"),
        ({"limit": 0}, "request.invalid"),
        ({"limit": 201}, "request.invalid"),
        ({"event_type": "nope"}, "request.invalid"),
        ({"stage": "nope"}, "request.invalid"),
    ],
)
def test_events_invalid_cursor_or_limit_returns_422(
    client: TestClient, params: dict[str, Any], code: str
) -> None:
    venture_id = create(client)["id"]

    error_of(client.get(f"/ventures/{venture_id}/events", params=params), 422, code)


def test_events_scoped_to_venture(client: TestClient) -> None:
    first, second = create(client, "One")["id"], create(client, "Two")["id"]
    assert cancel(client, first, "research").status_code == 200
    assert start(client, second, "research").status_code == 202

    assert [item["event_type"] for item in events(client, first)] == ["stage.transitioned"]
    assert [item["event_type"] for item in events(client, second)] == [
        "run.queued",
        "stage.transitioned",
    ]


def test_audit_event_fields_exposed(client: TestClient, session_factory: SessionFactory) -> None:
    venture_id = create(client)["id"]
    assert cancel(client, venture_id, "prd").status_code == 200

    (event,) = events(client, venture_id)

    assert event.pop("sequence") > 0
    assert event.pop("created_at")
    assert event == {
        "event_type": "stage.transitioned",
        "stage_kind": "prd",
        "run_id": None,
        "actor": "api",
        "from_status": "pending",
        "to_status": "cancelled",
        "error_code": None,
        "details": {},
    }
