import fcntl
import json
import subprocess
import uuid
from collections.abc import Mapping, Sequence
from itertools import permutations
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, sessionmaker
from test_ventures_api import create, set_status, statuses

from agent_workspace_api.errors import ApiError
from agent_workspace_api.models import (
    Approval,
    ApprovalDecision,
    Artifact,
    AuditEvent,
    Run,
    RunStatus,
    SdlcExecution,
    SdlcPhase,
    Stage,
    StageKind,
    StageStatus,
)
from agent_workspace_api.routes import workflow
from agent_workspace_api.settings import Settings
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
    run = start(client, venture_id, kind)
    assert run.status_code == 202
    finish_run(session_factory, venture_id, kind, RunStatus.SUCCEEDED, "awaiting_approval")
    if kind == "research":
        store_report(session_factory, venture_id, run.json()["id"])
    if kind == "prd":
        store_prd(session_factory, venture_id, run.json()["id"])
    if kind == "architecture":
        store_architecture(session_factory, venture_id, run.json()["id"])


def store_report(session_factory: SessionFactory, venture_id: str, run_id: str) -> None:
    """Research can only be approved when its run stored a report."""
    with session_factory.begin() as session:
        session.add(
            Artifact(
                stage_id=stage_row(session, venture_id, "research").id,
                run_id=uuid.UUID(run_id),
                kind="market_research",
                title="Market research",
                content="{}",
            )
        )


def prd_body(**changes: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "summary": "A tool for teams",
        "problem": "Work gets lost",
        "target_users": ["Team leads"],
        "features": [
            {
                "id": f"F{number}",
                "title": f"Feature {number}",
                "description": "Does it",
                "priority": priority,
                "rationale": "Asked for",
            }
            for number, priority in enumerate(("P0", "P1", "P2"), start=1)
        ],
        "user_flows": [
            {
                "id": "U1",
                "title": "First use",
                "actor": "Lead",
                "steps": ["Sign in"],
                "feature_ids": ["F1"],
            }
        ],
        "acceptance_criteria": [
            {"id": f"C{number}", "feature_id": f"F{number}", "given": "g", "when": "w", "then": "t"}
            for number in (1, 2, 3)
        ],
        "non_goals": ["Billing"],
        "scope": {"mvp_feature_ids": ["F1"], "later_feature_ids": ["F2", "F3"]},
        "open_questions": [],
    }
    return body | changes


def prd_server_fields(run_id: str) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "run_id": run_id,
        "generated_at": "2026-01-01T00:00:00+00:00",
        "model": "model-x",
        "source": {"venture_id": "v", "research_artifact_id": "a", "research_run_id": "r"},
    }


def store_prd(session_factory: SessionFactory, venture_id: str, run_id: str) -> None:
    """Stands in for the worker: stores the run's PRD as the next version."""
    with session_factory.begin() as session:
        stage_id = stage_row(session, venture_id, "prd").id
        latest = session.scalar(
            select(func.max(Artifact.version)).where(Artifact.stage_id == stage_id)
        )
        session.add(
            Artifact(
                stage_id=stage_id,
                run_id=uuid.UUID(run_id),
                kind="prd",
                title="PRD: Acme",
                version=(latest or 0) + 1,
                content=json.dumps(prd_server_fields(run_id) | prd_body()),
            )
        )


def architecture_body(**changes: Any) -> dict[str, Any]:
    area = {
        "choice": "FastAPI",
        "rationale": "Small team",
        "alternatives": [
            {"option": "Django", "tradeoff": "More built in", "rejected_because": "Too heavy"}
        ],
    }
    names = (
        "frontend",
        "backend",
        "data",
        "auth",
        "hosting",
        "ci",
        "deployment",
        "security",
    )
    body: dict[str, Any] = {
        "summary": "A small web app",
        **{name: area for name in names},
        "risks": [{"risk": "Lock-in", "impact": "Costly move", "mitigation": "Use containers"}],
        "cost": {
            "currency": "USD",
            "basis": "Low traffic",
            "components": [{"component": "Database", "monthly_low": 10, "monthly_high": 30}],
        },
        "bootstrap": {
            "repository_name": "acme",
            "file_tree": ["README.md"],
            "steps": [{"title": "Init", "commands": ["git init"], "notes": "Once"}],
        },
        "open_questions": [],
    }
    return body | changes


def store_architecture(session_factory: SessionFactory, venture_id: str, run_id: str) -> None:
    """Stands in for the worker: stores the run's architecture as the next version."""
    server_fields = prd_server_fields(run_id) | {
        "source": {"venture_id": "v", "prd_artifact_id": "a", "prd_run_id": "r"}
    }
    with session_factory.begin() as session:
        stage_id = stage_row(session, venture_id, "architecture").id
        latest = session.scalar(
            select(func.max(Artifact.version)).where(Artifact.stage_id == stage_id)
        )
        session.add(
            Artifact(
                stage_id=stage_id,
                run_id=uuid.UUID(run_id),
                kind="architecture",
                title="Architecture: Acme",
                version=(latest or 0) + 1,
                content=json.dumps(server_fields | architecture_body()),
            )
        )


def awaiting_architecture(client: TestClient, session_factory: SessionFactory) -> str:
    venture_id: str = create(client)["id"]
    force_status(session_factory, venture_id, "research", "approved")
    force_status(session_factory, venture_id, "prd", "approved")
    await_approval(client, session_factory, venture_id, "architecture")
    return venture_id


def architecture_versions(client: TestClient, venture_id: str) -> list[dict[str, Any]]:
    response = client.get(stage_url(venture_id, "architecture", "artifacts"))
    assert response.status_code == 200, response.text
    items: list[dict[str, Any]] = response.json()
    return items


def approve_architecture(client: TestClient, venture_id: str, artifact_id: str | None) -> Any:
    body = {"decided_by": "Dana"} | ({} if artifact_id is None else {"artifact_id": artifact_id})
    return client.post(stage_url(venture_id, "architecture", "approve"), json=body)


def awaiting_prd(client: TestClient, session_factory: SessionFactory) -> str:
    venture_id: str = create(client)["id"]
    force_status(session_factory, venture_id, "research", "approved")
    await_approval(client, session_factory, venture_id, "prd")
    return venture_id


def prd_versions(client: TestClient, venture_id: str) -> list[dict[str, Any]]:
    response = client.get(stage_url(venture_id, "prd", "artifacts"))
    assert response.status_code == 200, response.text
    items: list[dict[str, Any]] = response.json()
    return items


def edit(
    client: TestClient,
    venture_id: str,
    artifact_id: str,
    content: dict[str, Any],
    kind: str = "prd",
    **fields: Any,
) -> Any:
    return client.post(
        stage_url(venture_id, kind, f"artifacts/{artifact_id}/versions"),
        json={"edited_by": "Erin", "content": content} | fields,
    )


def approve_prd(client: TestClient, venture_id: str, artifact_id: str | None) -> Any:
    body = {"decided_by": "Dana"} | ({} if artifact_id is None else {"artifact_id": artifact_id})
    return client.post(stage_url(venture_id, "prd", "approve"), json=body)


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


def test_approve_research_with_report_records_run(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = create(client)["id"]
    await_approval(client, session_factory, venture_id, "research")
    (run,) = client.get(stage_url(venture_id, "research", "runs")).json()

    response = decide(client, venture_id, "research", "approve")

    assert (response.status_code, response.json()["status"]) == (200, "approved")
    (recorded,) = events(client, venture_id, event_type="approval.recorded")
    (report,) = client.get(stage_url(venture_id, "research", "artifacts")).json()
    assert recorded["details"] == {
        "decision": "approved",
        "run_id": run["id"],
        "artifact_id": report["id"],
        "version": 1,
    }


def test_approve_research_without_report_conflicts(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = create(client)["id"]
    set_status(client, venture_id, "research", "in_progress")
    set_status(client, venture_id, "research", "awaiting_approval")

    error_of(decide(client, venture_id, "research", "approve"), 409, "research.report_missing")

    # A succeeded run without a report is refused too.
    force_status(session_factory, venture_id, "research", "pending")
    assert start(client, venture_id, "research").status_code == 202
    finish_run(session_factory, venture_id, "research", RunStatus.SUCCEEDED, "awaiting_approval")
    error_of(decide(client, venture_id, "research", "approve"), 409, "research.report_missing")
    assert statuses(client, venture_id)["research"] == "awaiting_approval"
    assert count(session_factory, Approval) == 0
    assert events(client, venture_id, event_type="approval.recorded") == []


def test_approve_research_ignores_report_from_older_run(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = create(client)["id"]
    await_approval(client, session_factory, venture_id, "research")
    assert decide(client, venture_id, "research", "reject").status_code == 200
    assert start(client, venture_id, "research").status_code == 202
    finish_run(session_factory, venture_id, "research", RunStatus.FAILED, "awaiting_approval")

    error_of(decide(client, venture_id, "research", "approve"), 409, "research.report_missing")


def test_reject_research_without_report_is_allowed(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = create(client)["id"]
    run = start(client, venture_id, "research").json()
    finish_run(session_factory, venture_id, "research", RunStatus.FAILED, "awaiting_approval")

    response = decide(client, venture_id, "research", "reject")

    assert (response.status_code, response.json()["status"]) == (200, "rejected")
    (recorded,) = events(client, venture_id, event_type="approval.recorded")
    assert recorded["details"] == {"decision": "rejected", "run_id": run["id"]}


def test_approval_guard_does_not_apply_to_other_stages(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = create(client)["id"]
    force_status(session_factory, venture_id, "staging", "awaiting_approval")

    response = decide(client, venture_id, "staging", "approve")

    assert (response.status_code, response.json()["status"]) == (200, "approved")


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


@pytest.mark.parametrize("research", ["pending", "rejected"])
def test_prd_run_refused_until_research_approved(
    client: TestClient, session_factory: SessionFactory, research: str
) -> None:
    venture_id = create(client)["id"]
    force_status(session_factory, venture_id, "research", research)

    error = error_of(start(client, venture_id, "prd"), 409, "stage.prerequisite_not_approved")

    assert error["details"] == {"blocking": ["research"]}
    assert count(session_factory, Run) == 0


def test_prd_approval_requires_a_generated_document(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = create(client)["id"]
    force_status(session_factory, venture_id, "research", "approved")
    set_status(client, venture_id, "prd", "in_progress")
    set_status(client, venture_id, "prd", "awaiting_approval")
    patched = client.patch(f"/ventures/{venture_id}/stages/prd", json={"status": "approved"})
    error_of(patched, 422, "stage.gate_decision_not_allowed")

    error_of(approve_prd(client, venture_id, str(uuid.uuid4())), 409, "prd.document_missing")

    # An earlier success does not count once the latest run failed.
    force_status(session_factory, venture_id, "prd", "pending")
    await_approval(client, session_factory, venture_id, "prd")
    (document,) = prd_versions(client, venture_id)
    assert decide(client, venture_id, "prd", "reject").status_code == 200
    assert start(client, venture_id, "prd").status_code == 202
    finish_run(session_factory, venture_id, "prd", RunStatus.FAILED, "awaiting_approval")
    error_of(approve_prd(client, venture_id, document["id"]), 409, "prd.document_missing")

    assert statuses(client, venture_id)["prd"] == "awaiting_approval"


def test_prd_approval_requires_the_latest_version_id(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = awaiting_prd(client, session_factory)
    other_id = awaiting_prd(client, session_factory)
    (first,) = prd_versions(client, venture_id)
    (foreign,) = prd_versions(client, other_id)
    second = edit(client, venture_id, first["id"], prd_body()).json()

    error_of(approve_prd(client, venture_id, None), 422, "prd.artifact_id_required")
    for wrong in (first["id"], foreign["id"], str(uuid.uuid4())):
        error = error_of(approve_prd(client, venture_id, wrong), 409, "prd.version_stale")
        assert error["details"] == {"latest_artifact_id": second["id"], "latest_version": 2}
    rejected = client.post(
        stage_url(venture_id, "prd", "reject"),
        json={"decided_by": "Dana", "artifact_id": first["id"]},
    )
    error_of(rejected, 409, "prd.version_stale")

    assert statuses(client, venture_id)["prd"] == "awaiting_approval"
    assert count(session_factory, Approval) == 0


@pytest.mark.parametrize("edited", [False, True])
def test_prd_approval_of_latest_version_succeeds_and_is_bound(
    client: TestClient, session_factory: SessionFactory, edited: bool
) -> None:
    venture_id = awaiting_prd(client, session_factory)
    (latest,) = prd_versions(client, venture_id)
    if edited:
        latest = edit(client, venture_id, latest["id"], prd_body(summary="Sharper")).json()
        assert latest["run_id"] is None

    response = approve_prd(client, venture_id, latest["id"])

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "approved"
    with session_factory() as session:
        assert str(session.scalars(select(Approval.artifact_id)).one()) == latest["id"]


def test_edit_creates_new_version_and_keeps_the_original(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = awaiting_prd(client, session_factory)
    (original,) = prd_versions(client, venture_id)

    response = edit(
        client, venture_id, original["id"], prd_body(summary="Sharper"), comment="Tightened"
    )

    assert response.status_code == 201, response.text
    created = response.json()
    assert (created["version"], created["parent_id"], created["created_by"]) == (
        2,
        original["id"],
        "Erin",
    )
    assert (created["run_id"], created["title"]) == (None, original["title"])
    assert json.loads(created["content"])["summary"] == "Sharper"
    assert prd_versions(client, venture_id) == [original, created]
    (recorded,) = events(client, venture_id, event_type="artifact.edited")
    assert recorded["actor"] == "Erin"
    assert recorded["details"] == {
        "artifact_id": created["id"],
        "parent_id": original["id"],
        "version": 2,
        "comment": "Tightened",
    }
    assert statuses(client, venture_id)["prd"] == "awaiting_approval"


def test_edit_rejected_for_stale_base_wrong_state_or_wrong_stage(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = awaiting_prd(client, session_factory)
    (first,) = prd_versions(client, venture_id)
    assert edit(client, venture_id, first["id"], prd_body()).status_code == 201
    stored = prd_versions(client, venture_id)

    stale = edit(client, venture_id, first["id"], prd_body())
    error_of(stale, 409, "artifact.version_conflict")
    force_status(session_factory, venture_id, "prd", "rejected")
    late = edit(client, venture_id, stored[-1]["id"], prd_body())
    error_of(late, 409, "stage.not_awaiting_approval")
    other_id = create(client)["id"]
    await_approval(client, session_factory, other_id, "research")
    (report,) = client.get(stage_url(other_id, "research", "artifacts")).json()
    research = edit(client, other_id, report["id"], prd_body(), kind="research")
    error_of(research, 409, "artifact.edit_not_supported")

    assert prd_versions(client, venture_id) == stored
    assert len(events(client, venture_id, event_type="artifact.edited")) == 1
    assert client.get(stage_url(other_id, "research", "artifacts")).json() == [report]


def test_edit_with_invalid_body_is_refused_and_server_fields_are_kept(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = awaiting_prd(client, session_factory)
    (original,) = prd_versions(client, venture_id)
    features = prd_body()["features"]
    too_many = [features[0]] + [features[0] | {"id": f"X{number}"} for number in range(10)]

    for content in (
        prd_body(non_goals=[]),
        prd_body(acceptance_criteria=[]),
        prd_body(scope={"mvp_feature_ids": ["nope"], "later_feature_ids": []}),
        prd_body(surprise="field"),
        prd_body(features=too_many),
        prd_body(summary="s" * 2001),
    ):
        error_of(edit(client, venture_id, original["id"], content), 422, "prd.invalid_content")
    assert prd_versions(client, venture_id) == [original]

    forged = prd_body() | {"schema_version": 9, "run_id": "forged", "source": {"venture_id": "x"}}
    created = edit(client, venture_id, original["id"], forged).json()

    stored, kept = json.loads(created["content"]), json.loads(original["content"])
    for field in ("schema_version", "run_id", "generated_at", "model", "source"):
        assert stored[field] == kept[field]


def test_decisions_are_listed_with_the_version_they_apply_to(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = awaiting_prd(client, session_factory)
    (first,) = prd_versions(client, venture_id)
    rejected = client.post(
        stage_url(venture_id, "prd", "reject"),
        json={"decided_by": "Dana", "comment": "Too broad", "artifact_id": first["id"]},
    )
    assert rejected.status_code == 200, rejected.text
    await_approval(client, session_factory, venture_id, "prd")
    second = prd_versions(client, venture_id)[-1]
    assert approve_prd(client, venture_id, second["id"]).status_code == 200

    response = client.get(stage_url(venture_id, "prd", "approvals"))

    assert response.status_code == 200, response.text
    assert [
        (item["decision"], item["decided_by"], item["comment"], item["artifact_id"])
        for item in response.json()
    ] == [
        ("rejected", "Dana", "Too broad", first["id"]),
        ("approved", "Dana", None, second["id"]),
    ]
    assert all(item["id"] and item["created_at"] for item in response.json())
    recorded = events(client, venture_id, event_type="approval.recorded")
    assert [(e["details"]["artifact_id"], e["details"]["version"]) for e in recorded] == [
        (first["id"], 1),
        (second["id"], 2),
    ]


def test_reject_without_artifact_id_binds_latest_version(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = awaiting_prd(client, session_factory)
    (first,) = prd_versions(client, venture_id)
    second = edit(client, venture_id, first["id"], prd_body()).json()

    assert decide(client, venture_id, "prd", "reject").status_code == 200

    with session_factory() as session:
        assert str(session.scalars(select(Approval.artifact_id)).one()) == second["id"]


def test_edit_creates_new_version_and_keeps_server_fields(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = awaiting_architecture(client, session_factory)
    (original,) = architecture_versions(client, venture_id)
    forged = architecture_body(summary="Leaner") | {"run_id": "forged", "schema_version": 9}

    response = edit(client, venture_id, original["id"], forged, kind="architecture")

    assert response.status_code == 201, response.text
    created = response.json()
    assert (created["version"], created["parent_id"], created["kind"]) == (
        2,
        original["id"],
        "architecture",
    )
    stored, kept = json.loads(created["content"]), json.loads(original["content"])
    assert stored["summary"] == "Leaner"
    for field in ("schema_version", "run_id", "generated_at", "model", "source"):
        assert stored[field] == kept[field]
    assert architecture_versions(client, venture_id) == [original, created]


def test_invalid_edit_is_refused(client: TestClient, session_factory: SessionFactory) -> None:
    venture_id = awaiting_architecture(client, session_factory)
    (original,) = architecture_versions(client, venture_id)
    no_security = {k: v for k, v in architecture_body().items() if k != "security"}

    for content in (
        no_security,
        architecture_body(surprise="field"),
        architecture_body(summary="s" * 8001),
        architecture_body(summary="a\x00b"),
        architecture_body(risks=[]),
    ):
        response = edit(client, venture_id, original["id"], content, kind="architecture")
        error_of(response, 422, "architecture.invalid_content")

    assert architecture_versions(client, venture_id) == [original]
    assert events(client, venture_id, event_type="artifact.edited") == []


@pytest.mark.parametrize("status", ["pending", "awaiting_approval", "rejected"])
def test_sdlc_run_blocked_until_architecture_approved(
    client: TestClient, session_factory: SessionFactory, status: str
) -> None:
    venture_id = create(client)["id"]
    for kind in ("research", "prd"):
        force_status(session_factory, venture_id, kind, "approved")
    force_status(session_factory, venture_id, "architecture", status)

    error = error_of(start(client, venture_id, "sdlc_run"), 409, "stage.prerequisite_not_approved")

    assert error["details"] == {"blocking": ["architecture"]}
    assert count(session_factory, Run) == 0


@pytest.mark.parametrize("bound_kind", [None, "summary"])
def test_sdlc_run_blocked_for_unbound_or_wrong_kind_approval(
    client: TestClient, session_factory: SessionFactory, bound_kind: str | None
) -> None:
    venture_id = create(client)["id"]
    for kind in ("research", "prd", "architecture"):
        force_status(session_factory, venture_id, kind, "approved")
    with session_factory.begin() as session:
        stage_id = stage_row(session, venture_id, "architecture").id
        artifact = None
        if bound_kind is not None:
            artifact = Artifact(stage_id=stage_id, kind=bound_kind, title="Old", content="x")
            session.add(artifact)
            session.flush()
        session.add(
            Approval(
                stage_id=stage_id,
                decision=ApprovalDecision.APPROVED,
                decided_by="Dana",
                artifact_id=None if artifact is None else artifact.id,
            )
        )

    error = error_of(start(client, venture_id, "sdlc_run"), 409, "sdlc.architecture_not_approved")

    assert error["details"] == {"blocking": ["architecture"]}
    assert count(session_factory, Run) == 0
    assert statuses(client, venture_id)["sdlc_run"] == "pending"


def test_sdlc_run_accepted_after_bound_approval(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = awaiting_architecture(client, session_factory)
    (first,) = architecture_versions(client, venture_id)
    latest = edit(client, venture_id, first["id"], architecture_body(), kind="architecture").json()
    assert approve_architecture(client, venture_id, latest["id"]).status_code == 200

    response = start(client, venture_id, "sdlc_run")

    assert response.status_code == 202, response.text
    with session_factory() as session:
        assert str(session.scalars(select(Approval.artifact_id)).one()) == latest["id"]


def test_approval_requires_current_architecture_document(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = create(client)["id"]
    for kind in ("research", "prd"):
        force_status(session_factory, venture_id, kind, "approved")
    set_status(client, venture_id, "architecture", "in_progress")
    set_status(client, venture_id, "architecture", "awaiting_approval")
    missing = approve_architecture(client, venture_id, str(uuid.uuid4()))
    error_of(missing, 409, "architecture.document_missing")

    force_status(session_factory, venture_id, "architecture", "pending")
    await_approval(client, session_factory, venture_id, "architecture")
    (first,) = architecture_versions(client, venture_id)
    edit(client, venture_id, first["id"], architecture_body(), kind="architecture")

    without_id = approve_architecture(client, venture_id, None)
    error_of(without_id, 422, "architecture.artifact_id_required")
    stale = approve_architecture(client, venture_id, first["id"])
    error_of(stale, 409, "architecture.version_stale")
    assert statuses(client, venture_id)["architecture"] == "awaiting_approval"
    assert count(session_factory, Approval) == 0


def store_execution(session_factory: SessionFactory, venture_id: str, **fields: Any) -> None:
    """Stands in for the SDLC executor: the venture's execution row."""
    with session_factory.begin() as session:
        values: dict[str, Any] = {
            "stage_id": stage_row(session, venture_id, "sdlc_run").id,
            "venture_id": uuid.UUID(venture_id),
            "feature_id": "VW-1",
            "service_repo": "acme/idea",
            "sprint_repo": "acme/idea-sprint",
            "workspace_dir": "/nowhere",
            "phase": SdlcPhase.PLANNING,
        }
        session.add(SdlcExecution(**values | fields))


def execution_row(session_factory: SessionFactory) -> SdlcExecution:
    with session_factory() as session:
        return session.scalars(select(SdlcExecution)).one()


def test_execution_endpoint_shows_identifiers_or_not_found(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = create(client)["id"]
    url = f"/ventures/{venture_id}/sdlc-execution"
    error_of(client.get(url), 404, "sdlc.execution_not_found")
    error_of(client.get(f"/ventures/{uuid.uuid4()}/sdlc-execution"), 404, "venture.not_found")

    run_id, session_id = str(uuid.uuid4()), str(uuid.uuid4())
    linear = {"status": "linked", "parent": "ELA-1", "tasks": {"T-01": "ELA-2"}}
    store_execution(
        session_factory,
        venture_id,
        session_id=uuid.UUID(session_id),
        pr_urls=["https://github.com/acme/idea/pull/1"],
        linear_issues=linear,
        plugin_state={"run_id": run_id, "denied_tools": ["WebFetch"]},
    )
    running = client.get(url)

    assert running.status_code == 200, running.text
    body = running.json()
    assert body.pop("created_at") and body.pop("updated_at")
    assert body == {
        "venture_id": venture_id,
        "run_id": run_id,
        "feature_id": "VW-1",
        "service_repo": "acme/idea",
        "sprint_repo": "acme/idea-sprint",
        "phase": "planning",
        "session_id": session_id,
        "pr_urls": ["https://github.com/acme/idea/pull/1"],
        "linear_issues": linear,
        "error_code": None,
        "error_message": None,
    }

    with session_factory.begin() as session:
        row = session.scalars(select(SdlcExecution)).one()
        row.phase = SdlcPhase.FAILED
        row.error_code, row.error_message = "sdlc.timeout", "The SDLC session ran out of time."
    failed = client.get(url).json()

    assert (failed["phase"], failed["error_code"], failed["error_message"]) == (
        "failed",
        "sdlc.timeout",
        "The SDLC session ran out of time.",
    )


class GitHubStub:
    """Answers the merge check's `gh` calls with one SHA for every main branch."""

    def __init__(self, sha: str) -> None:
        self.sha = sha

    def run(
        self, argv: Sequence[str], cwd: Path, env: Mapping[str, str] | None, timeout: float
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(list(argv), 0, json.dumps({"sha": self.sha}), "")


@pytest.mark.parametrize(
    ("alive", "main_sha", "terminations", "error_code"),
    [
        (True, "base", 1, None),
        (True, "moved", 1, "sdlc.unexpected_merge"),
        (False, "moved", 0, "sdlc.unexpected_merge"),
    ],
)
def test_cancel_running_sdlc_stage_stops_session_and_checks_for_merge(
    app: FastAPI,
    client: TestClient,
    session_factory: SessionFactory,
    database_url: SecretStr,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    alive: bool,
    main_sha: str,
    terminations: int,
    error_code: str | None,
) -> None:
    venture_id = create(client)["id"]
    force_status(session_factory, venture_id, "sdlc_run", "in_progress")
    with session_factory.begin() as session:
        stage_id = stage_row(session, venture_id, "sdlc_run").id
        session.add(Run(stage_id=stage_id, status=RunStatus.QUEUED))
    store_execution(
        session_factory,
        venture_id,
        workspace_dir=str(tmp_path),
        process_group_id=4321,
        base_shas={"acme/idea": "base", "acme/idea-sprint": "base"},
        plugin_state={"sessions": [{"phase": "planning", "session_id": "s"}]},
    )
    settings = Settings(database_url=database_url, sdlc_gh_path="/stub/gh")
    app.dependency_overrides[workflow.get_settings] = lambda: settings
    app.state.runner = GitHubStub(main_sha)
    terminated: list[tuple[int, str]] = []

    def terminate(group: int) -> None:
        with session_factory() as session:
            terminated.append((group, stage_row(session, venture_id, "sdlc_run").status))

    monkeypatch.setattr(workflow, "terminate", terminate)

    with (tmp_path / "execution.lock").open("a") as lock:
        if alive:
            fcntl.flock(lock, fcntl.LOCK_EX)
        responses = [cancel(client, venture_id, "sdlc_run") for _ in range(2)]

    assert [response.status_code for response in responses] == [200, 200]
    assert terminated == [(4321, "cancelled")] * terminations
    execution = execution_row(session_factory)
    assert execution.error_code == error_code
    assert execution.plugin_state["merge_check"] == ("merged" if error_code else "clean")
