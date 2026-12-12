import asyncio
import logging
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import Engine, event, select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker
from starlette.datastructures import State
from test_ventures_api import create, statuses
from test_workflow_api import (
    cancel,
    count,
    decide,
    events,
    force_status,
    stage_row,
    start,
)

from agent_workspace_api.main import create_app
from agent_workspace_api.models import Approval, Artifact, AuditEvent, Run, RunStatus, StageKind
from agent_workspace_api.settings import Settings
from agent_workspace_api.worker import (
    ArtifactDraft,
    process_next_job,
    run_worker,
    stub_executor,
)

SessionFactory = sessionmaker[Session]

SECRET = "hunter2-secret-token"


@pytest.fixture
def settings(database_url: SecretStr) -> Settings:
    return Settings(database_url=database_url, worker_enabled=False, worker_poll_seconds=0.01)


def queue(client: TestClient, kind: str = "research") -> tuple[str, uuid.UUID]:
    venture_id: str = create(client)["id"]
    response = start(client, venture_id, kind)
    assert response.status_code == 202, response.text
    return venture_id, uuid.UUID(response.json()["id"])


def load_run(session_factory: SessionFactory, run_id: uuid.UUID) -> Run:
    with session_factory() as session:
        return session.get_one(Run, run_id)


def artifacts(session_factory: SessionFactory) -> list[Artifact]:
    with session_factory() as session:
        return list(session.scalars(select(Artifact)))


def event_types(client: TestClient, venture_id: str) -> list[str]:
    return [item["event_type"] for item in events(client, venture_id)]


def failing_executor(kind: StageKind, run_id: uuid.UUID) -> list[ArtifactDraft]:
    raise RuntimeError(SECRET)


def claim_and_crash(
    session_factory: SessionFactory, settings: Settings, now: datetime | None = None
) -> None:
    """Claims the next run and dies during execution, leaving it `running` under its lease."""

    class Crash(BaseException):
        pass

    def crash(kind: StageKind, run_id: uuid.UUID) -> list[ArtifactDraft]:
        raise Crash

    with pytest.raises(Crash):
        process_next_job(session_factory, crash, settings, now)


def test_worker_moves_gated_stage_to_awaiting_approval(
    client: TestClient, session_factory: SessionFactory, settings: Settings
) -> None:
    venture_id, run_id = queue(client)

    assert process_next_job(session_factory, stub_executor, settings) == run_id

    run = load_run(session_factory, run_id)
    assert (run.status, run.attempt, run.lease_expires_at) == (RunStatus.SUCCEEDED, 1, None)
    assert run.started_at is not None and run.finished_at is not None
    assert [(item.run_id, item.kind) for item in artifacts(session_factory)] == [
        (run_id, "summary")
    ]
    assert statuses(client, venture_id)["research"] == "awaiting_approval"


def test_worker_self_approves_non_gated_stage(
    client: TestClient, session_factory: SessionFactory, settings: Settings
) -> None:
    venture_id = create(client)["id"]
    for kind in ("research", "prd", "architecture"):
        force_status(session_factory, venture_id, kind, "approved")
    assert start(client, venture_id, "sdlc_run").status_code == 202

    process_next_job(session_factory, stub_executor, settings)

    assert statuses(client, venture_id)["sdlc_run"] == "approved"
    last = events(client, venture_id)[-1]
    assert (last["event_type"], last["to_status"], last["actor"]) == (
        "stage.transitioned",
        "approved",
        "system",
    )
    assert count(session_factory, Approval) == 0


def test_expired_lease_running_run_is_reclaimed_once(
    client: TestClient, session_factory: SessionFactory, settings: Settings
) -> None:
    _, run_id = queue(client)
    claim_and_crash(session_factory, settings)
    later = datetime.now(UTC) + timedelta(seconds=settings.run_lease_seconds + 1)

    assert process_next_job(session_factory, stub_executor, settings, later) == run_id
    assert process_next_job(session_factory, stub_executor, settings, later) is None

    run = load_run(session_factory, run_id)
    assert (run.status, run.attempt) == (RunStatus.SUCCEEDED, 2)
    assert [item.run_id for item in artifacts(session_factory)] == [run_id]


def test_unexpired_lease_running_run_is_not_reclaimed(
    client: TestClient, session_factory: SessionFactory, settings: Settings
) -> None:
    _, run_id = queue(client)
    claimed_at = datetime.now(UTC)
    claim_and_crash(session_factory, settings, claimed_at)
    lease = claimed_at + timedelta(seconds=settings.run_lease_seconds)

    assert process_next_job(session_factory, stub_executor, settings, lease) is None

    run = load_run(session_factory, run_id)
    assert (run.status, run.attempt, run.lease_expires_at) == (RunStatus.RUNNING, 1, lease)


def test_reclaim_preserves_original_started_at(
    client: TestClient, session_factory: SessionFactory, settings: Settings
) -> None:
    _, run_id = queue(client)
    claimed_at = datetime.now(UTC)
    claim_and_crash(session_factory, settings, claimed_at)

    later = claimed_at + timedelta(seconds=settings.run_lease_seconds + 1)
    process_next_job(session_factory, stub_executor, settings, later)

    assert load_run(session_factory, run_id).started_at == claimed_at


def test_stale_finalize_discarded_when_attempt_changed(
    client: TestClient, session_factory: SessionFactory, settings: Settings
) -> None:
    venture_id, run_id = queue(client)

    def reclaimed_by_another(kind: StageKind, claimed: uuid.UUID) -> list[ArtifactDraft]:
        with session_factory.begin() as session:
            session.get_one(Run, claimed).attempt += 1
        return stub_executor(kind, claimed)

    process_next_job(session_factory, reclaimed_by_another, settings)

    run = load_run(session_factory, run_id)
    assert (run.status, run.attempt, run.finished_at) == (RunStatus.RUNNING, 2, None)
    assert artifacts(session_factory) == []
    assert statuses(client, venture_id)["research"] == "in_progress"
    assert "run.succeeded" not in event_types(client, venture_id)


def test_stale_finalize_discarded_when_cancelled_mid_execution(
    client: TestClient, session_factory: SessionFactory, settings: Settings
) -> None:
    venture_id, run_id = queue(client)

    def cancelled_while_running(kind: StageKind, claimed: uuid.UUID) -> list[ArtifactDraft]:
        assert cancel(client, venture_id, "research").status_code == 200
        return stub_executor(kind, claimed)

    process_next_job(session_factory, cancelled_while_running, settings)

    assert load_run(session_factory, run_id).status == RunStatus.CANCELLED
    assert artifacts(session_factory) == []
    assert statuses(client, venture_id)["research"] == "cancelled"
    assert "run.succeeded" not in event_types(client, venture_id)


def test_concurrent_claim_only_one_session_wins(
    client: TestClient, session_factory: SessionFactory, settings: Settings, engine: Engine
) -> None:
    _, run_id = queue(client)
    claiming, release = threading.Event(), threading.Event()
    paused_factory = sessionmaker(engine)

    def pause_first_commit(_: Session) -> None:
        if not claiming.is_set():
            claiming.set()
            release.wait(10)

    event.listen(paused_factory, "before_commit", pause_first_commit)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(process_next_job, paused_factory, stub_executor, settings)
        try:
            assert claiming.wait(5)
            second = pool.submit(process_next_job, session_factory, stub_executor, settings)
            assert second.result(timeout=5) is None
        finally:
            release.set()
        assert first.result(timeout=5) == run_id

    assert load_run(session_factory, run_id).attempt == 1


def test_claim_order_is_oldest_first(
    client: TestClient, session_factory: SessionFactory, settings: Settings
) -> None:
    run_ids = [queue(client)[1] for _ in range(3)]
    expected = [run_ids[2], run_ids[0], run_ids[1]]
    with session_factory.begin() as session:
        for age, run_id in enumerate(reversed(expected)):
            session.get_one(Run, run_id).created_at = datetime.now(UTC) - timedelta(hours=age + 1)

    claimed = [process_next_job(session_factory, stub_executor, settings) for _ in run_ids]

    assert claimed == expected


def test_process_next_job_returns_none_when_queue_empty(
    session_factory: SessionFactory, settings: Settings
) -> None:
    assert process_next_job(session_factory, stub_executor, settings) is None
    assert count(session_factory, AuditEvent) == 0


def test_executor_runs_outside_transaction(
    client: TestClient, session_factory: SessionFactory, settings: Settings
) -> None:
    venture_id, _ = queue(client)
    locked: list[str] = []

    def lock_from_another_session(kind: StageKind, run_id: uuid.UUID) -> list[ArtifactDraft]:
        with session_factory.begin() as session:
            session.execute(text("SET LOCAL lock_timeout = '2s'"))
            stage_row(session, venture_id, kind)
            session.get_one(Run, run_id, with_for_update=True)
            session.execute(text("SELECT id FROM stages FOR UPDATE"))
            locked.append(session.get_one(Run, run_id).status)
        return []

    process_next_job(session_factory, lock_from_another_session, settings)

    assert locked == [RunStatus.RUNNING]


def test_run_worker_survives_operational_error(
    client: TestClient,
    session_factory: SessionFactory,
    settings: Settings,
    engine: Engine,
    caplog: pytest.LogCaptureFixture,
) -> None:
    _, run_id = queue(client)

    class FailsOnce(sessionmaker[Session]):
        failed = False

        def begin(self) -> Any:
            if not self.failed:
                self.failed = True
                raise OperationalError("SELECT 1", {}, Exception(SECRET))
            return super().begin()

    state = State({"session_factory": FailsOnce(engine), "executor": stub_executor})

    async def poll_until_succeeded() -> None:
        task = asyncio.create_task(run_worker(state, settings))
        try:
            deadline = time.monotonic() + 5
            while load_run(session_factory, run_id).status != RunStatus.SUCCEEDED:
                assert not task.done() and time.monotonic() < deadline
                await asyncio.sleep(0.02)
        finally:
            task.cancel()

    with caplog.at_level(logging.ERROR):
        asyncio.run(poll_until_succeeded())

    assert "OperationalError" in caplog.text
    assert SECRET not in caplog.text


def test_worker_task_not_started_when_disabled(
    client: TestClient, session_factory: SessionFactory, settings: Settings
) -> None:
    _, run_id = queue(client)

    with TestClient(create_app(settings)):
        time.sleep(0.3)

    assert load_run(session_factory, run_id).status == RunStatus.QUEUED


def test_cancel_stage_with_queued_run(
    client: TestClient, session_factory: SessionFactory, settings: Settings
) -> None:
    venture_id, run_id = queue(client)
    executed: list[uuid.UUID] = []

    def recording_executor(kind: StageKind, claimed: uuid.UUID) -> list[ArtifactDraft]:
        executed.append(claimed)
        return []

    response = cancel(client, venture_id, "research")

    assert (response.status_code, response.json()["status"]) == (200, "cancelled")
    assert load_run(session_factory, run_id).status == RunStatus.CANCELLED
    assert "run.cancelled" in event_types(client, venture_id)
    assert process_next_job(session_factory, recording_executor, settings) is None
    assert executed == []


def test_list_artifacts_returns_run_linked_artifacts(
    client: TestClient, session_factory: SessionFactory, settings: Settings
) -> None:
    venture_id, run_id = queue(client)
    process_next_job(session_factory, stub_executor, settings)

    response = client.get(f"/ventures/{venture_id}/stages/research/artifacts")

    assert response.status_code == 200, response.text
    assert [(item["run_id"], item["kind"], item["title"]) for item in response.json()] == [
        (str(run_id), "summary", "research summary")
    ]


def test_executor_failure_below_max_requeues_with_error_code(
    client: TestClient, session_factory: SessionFactory, settings: Settings
) -> None:
    venture_id, run_id = queue(client)

    assert process_next_job(session_factory, failing_executor, settings) == run_id

    run = load_run(session_factory, run_id)
    assert (run.status, run.attempt, run.lease_expires_at) == (RunStatus.QUEUED, 1, None)
    assert run.error_code == "executor.RuntimeError"
    assert run.error_message == "The stage executor failed."
    assert statuses(client, venture_id)["research"] == "in_progress"
    last = events(client, venture_id)[-1]
    assert (last["event_type"], last["error_code"]) == (
        "run.attempt_failed",
        "executor.RuntimeError",
    )


def test_executor_failure_on_final_attempt_fails_run_and_stage(
    client: TestClient, session_factory: SessionFactory, settings: Settings
) -> None:
    venture_id, run_id = queue(client)

    claimed = [process_next_job(session_factory, failing_executor, settings) for _ in range(4)]

    assert claimed == [run_id, run_id, run_id, None]
    assert statuses(client, venture_id)["research"] == "failed"
    [run] = client.get(f"/ventures/{venture_id}/stages/research/runs").json()
    assert (run["status"], run["attempt"], run["error_code"]) == (
        "failed",
        3,
        "executor.RuntimeError",
    )
    assert run["finished_at"] is not None
    [failed] = events(client, venture_id, event_type="run.failed")
    assert failed["error_code"] == "executor.RuntimeError"


def test_executor_error_text_never_persisted_or_logged(
    client: TestClient,
    session_factory: SessionFactory,
    settings: Settings,
    caplog: pytest.LogCaptureFixture,
) -> None:
    venture_id, _ = queue(client)

    with caplog.at_level(logging.DEBUG):
        for _ in range(settings.run_max_attempts):
            process_next_job(session_factory, failing_executor, settings)

    with session_factory() as session:
        stored = [str(session.scalars(select(Run.error_message)).one())]
        stored += [str(details) for details in session.scalars(select(AuditEvent.details))]
    responses = client.get(f"/ventures/{venture_id}/stages/research/runs").text
    responses += client.get(f"/ventures/{venture_id}/events").text
    assert SECRET not in "".join(stored) + responses + caplog.text
    assert "RuntimeError" in caplog.text


def test_long_exception_type_name_truncated_to_100(
    client: TestClient, session_factory: SessionFactory, settings: Settings
) -> None:
    _, run_id = queue(client)
    long_error = type("E" * 150, (Exception,), {})

    def raise_long(kind: StageKind, claimed: uuid.UUID) -> list[ArtifactDraft]:
        raise long_error

    process_next_job(session_factory, raise_long, settings)

    run = load_run(session_factory, run_id)
    assert (run.status, run.error_code) == (RunStatus.QUEUED, "executor." + "E" * 91)


def test_successful_retry_after_failure_keeps_single_artifact_set(
    client: TestClient, session_factory: SessionFactory, settings: Settings
) -> None:
    venture_id, run_id = queue(client)
    process_next_job(session_factory, failing_executor, settings)

    process_next_job(session_factory, stub_executor, settings)

    run = load_run(session_factory, run_id)
    assert (run.status, run.attempt, run.error_code, run.error_message) == (
        RunStatus.SUCCEEDED,
        2,
        None,
        None,
    )
    assert [(item.run_id, item.kind) for item in artifacts(session_factory)] == [
        (run_id, "summary")
    ]
    types = event_types(client, venture_id)
    assert types.index("run.attempt_failed") < types.index("run.succeeded")


def test_full_lifecycle_audit_trail(
    client: TestClient, session_factory: SessionFactory, settings: Settings
) -> None:
    venture_id, _ = queue(client)
    process_next_job(session_factory, stub_executor, settings)
    assert decide(client, venture_id, "research", "approve").status_code == 200

    assert [
        (item["event_type"], item["to_status"], item["actor"])
        for item in events(client, venture_id)
    ] == [
        ("run.queued", None, "api"),
        ("stage.transitioned", "in_progress", "api"),
        ("run.started", None, "system"),
        ("run.succeeded", None, "system"),
        ("stage.transitioned", "awaiting_approval", "system"),
        ("approval.recorded", None, "Dana"),
        ("stage.transitioned", "approved", "Dana"),
    ]
