"""The durable job loop. The `runs` table is the queue and a lease marks a claimed run.

Rows are locked stage first and then run, the same order as the API commands.
"""

import asyncio
import logging
import time
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import cast

from sqlalchemy import String, and_, func, or_, select
from sqlalchemy.orm import Session, sessionmaker
from starlette.datastructures import State

from agent_workspace_api.models import (
    Artifact,
    AuditEventType,
    Run,
    RunStatus,
    Stage,
    StageKind,
    StageStatus,
)
from agent_workspace_api.settings import Settings
from agent_workspace_api.workflow import (
    GATED_STAGES,
    fail_active_change,
    record_event,
    transition_stage,
)

WORKER_ACTOR = "system"
REAP_INTERVAL_SECONDS = 60.0

logger = logging.getLogger(__name__)


@dataclass
class ArtifactDraft:
    kind: str
    title: str
    uri: str | None
    content: str | None
    source_artifact_id: uuid.UUID | None = None


# Called with the stage kind and run id. A reclaimed, retried or pending run calls it again.
Executor = Callable[[StageKind, uuid.UUID], list[ArtifactDraft]]


class PermanentExecutorError(Exception):
    """A failure a retry cannot fix. `code` and `message` are stored, so both are fixed text.

    `drafts` are artifacts that describe the failure and are stored with it.
    """

    def __init__(self, code: str, message: str, *, drafts: Sequence[ArtifactDraft] = ()) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.drafts = drafts


class ExecutorPending(Exception):
    """The work goes on outside the worker, so the run is polled again later."""

    def __init__(self, retry_after_seconds: float) -> None:
        super().__init__(retry_after_seconds)
        self.retry_after_seconds = retry_after_seconds


def stub_executor(kind: StageKind, run_id: uuid.UUID) -> list[ArtifactDraft]:
    content = f"Placeholder output for the {kind.value} stage."
    return [ArtifactDraft("summary", f"{kind.value} summary", None, content)]


def valid_drafts(drafts: list[ArtifactDraft]) -> bool:
    """Whether the drafts fit the artifacts table. Bad ones would fail the finalize commit."""
    columns = Artifact.__table__.c
    return len({draft.kind for draft in drafts}) == len(drafts) and all(
        len(value or "") <= (cast(String, columns[name].type).length or 0)
        for draft in drafts
        for name, value in (("kind", draft.kind), ("title", draft.title), ("uri", draft.uri))
    )


def store_artifacts(session: Session, stage: Stage, run: Run, drafts: list[ArtifactDraft]) -> None:
    # The stage row lock keeps two writers from taking the same number.
    for draft in drafts:
        latest = session.scalar(
            select(func.coalesce(func.max(Artifact.version), 0)).where(
                Artifact.stage_id == stage.id, Artifact.kind == draft.kind
            )
        )
        session.add(
            Artifact(
                stage_id=stage.id,
                run_id=run.id,
                kind=draft.kind,
                title=draft.title,
                uri=draft.uri,
                content=draft.content,
                version=(latest or 0) + 1,
                source_artifact_id=draft.source_artifact_id,
            )
        )


def fail_exhausted_run(session: Session, stage: Stage, run: Run) -> None:
    """Every attempt was claimed and none finished, so running it again would not stop."""
    run.status = RunStatus.FAILED
    run.finished_at = datetime.now(UTC)
    run.lease_expires_at = None
    fail_active_change(session, stage, run)
    record_event(session, stage, AuditEventType.RUN_FAILED, WORKER_ACTOR, run=run)
    transition_stage(session, stage, StageStatus.FAILED, WORKER_ACTOR, run=run)


def cancel_obsolete_run(session: Session, stage: Stage, run: Run) -> None:
    """A manual PATCH moved the stage on, so the run has nothing left to do."""
    run.status = RunStatus.CANCELLED
    run.finished_at = datetime.now(UTC)
    run.lease_expires_at = None
    record_event(session, stage, AuditEventType.RUN_CANCELLED, WORKER_ACTOR, run=run)


def process_next_job(
    session_factory: sessionmaker[Session],
    executor: Executor,
    settings: Settings,
    now: datetime | None = None,
) -> uuid.UUID | None:
    """Runs the oldest due or lease-expired run and returns its id, or None when idle."""
    now = now or datetime.now(UTC)
    with session_factory.begin() as session:
        claimable = or_(
            and_(
                Run.status == RunStatus.QUEUED,
                or_(Run.next_poll_at.is_(None), Run.next_poll_at <= now),
            ),
            and_(Run.status == RunStatus.RUNNING, Run.lease_expires_at < now),
        )
        row = session.execute(
            select(Run, Stage)
            .join(Run.stage)
            .where(claimable)
            .order_by(Run.created_at, Run.id)
            .limit(1)
            .with_for_update(skip_locked=True)
        ).one_or_none()
        if row is None:
            return None
        run, stage = row
        run_id, stage_id, kind = run.id, stage.id, stage.kind
        if stage.status != StageStatus.IN_PROGRESS:
            cancel_obsolete_run(session, stage, run)
            return run_id
        if run.status == RunStatus.RUNNING:
            # The lease expired: the previous attempt died without recording a result.
            run.error_code = "run.lease_expired"
            run.error_message = "The attempt did not finish before its lease expired."
            # SDLC, staging and change runs are claimed once more: their executors stop what
            # they started and fail the run. An SDLC session is also checked for merges.
            cleans_up = kind in (StageKind.SDLC_RUN, StageKind.STAGING, StageKind.CHANGE_REQUEST)
            if run.attempt >= settings.run_max_attempts and not cleans_up:
                fail_exhausted_run(session, stage, run)
                return run_id
            record_event(session, stage, AuditEventType.RUN_ATTEMPT_FAILED, WORKER_ACTOR, run=run)
        # A due poll continues the attempt that is already recorded.
        is_poll = run.status == RunStatus.QUEUED and run.next_poll_at is not None
        run.status = RunStatus.RUNNING
        # Cleared so that a retry after a failed or lost poll counts as a new attempt.
        run.next_poll_at = None
        run.started_at = run.started_at or now
        run.lease_expires_at = now + timedelta(seconds=settings.run_lease_seconds)
        run.error_code = run.error_message = None
        if not is_poll:
            run.attempt += 1
            record_event(session, stage, AuditEventType.RUN_STARTED, WORKER_ACTOR, run=run)
        attempt = run.attempt

    drafts: list[ArtifactDraft] = []
    error_code = None
    error_message = "The stage executor failed."
    permanent = False
    pending = None
    try:
        drafts = executor(kind, run_id)
    except ExecutorPending as error:
        pending = error
    except PermanentExecutorError as error:
        logger.error("Stage executor failed: %s", error.code)
        error_code, error_message, permanent = error.code, error.message, True
        drafts = list(error.drafts) if valid_drafts(list(error.drafts)) else []
    except Exception as error:
        # Only the type name is kept: exception text can carry secrets.
        logger.error("Stage executor failed: %s", type(error).__name__)
        error_code = f"executor.{type(error).__name__}"[:100]
    else:
        if not valid_drafts(drafts):
            logger.error("Stage executor returned invalid artifacts")
            error_code = "executor.invalid_output"

    with session_factory.begin() as session:
        stage = session.get_one(Stage, stage_id, with_for_update=True)
        run = session.get_one(Run, run_id, with_for_update=True)
        if run.status != RunStatus.RUNNING or run.attempt != attempt:
            return run_id
        if stage.status != StageStatus.IN_PROGRESS:
            cancel_obsolete_run(session, stage, run)
            return run_id
        run.lease_expires_at = None
        if pending is not None:
            run.status = RunStatus.QUEUED
            run.next_poll_at = datetime.now(UTC) + timedelta(seconds=pending.retry_after_seconds)
            return run_id
        target = None
        if error_code is None:
            if stage.kind == StageKind.CHANGE_REQUEST:
                # Imported here: it imports this module.
                from agent_workspace_api.change_request import complete_change

                drafts = complete_change(session, stage, drafts)
            store_artifacts(session, stage, run, drafts)
            run.status = RunStatus.SUCCEEDED
            event_type = AuditEventType.RUN_SUCCEEDED
            # Only a change's brief waits for a person, not the run that builds it.
            gated = stage.kind in GATED_STAGES or any(d.kind == "change_brief" for d in drafts)
            target = StageStatus.AWAITING_APPROVAL if gated else StageStatus.APPROVED
        else:
            run.error_code = error_code
            run.error_message = error_message
            if permanent:
                store_artifacts(session, stage, run, drafts)
            if not permanent and run.attempt < settings.run_max_attempts:
                run.status = RunStatus.QUEUED
                event_type = AuditEventType.RUN_ATTEMPT_FAILED
            else:
                run.status = RunStatus.FAILED
                event_type = AuditEventType.RUN_FAILED
                target = StageStatus.FAILED
                fail_active_change(session, stage, run)
        if run.status != RunStatus.QUEUED:
            run.finished_at = datetime.now(UTC)
        record_event(session, stage, event_type, WORKER_ACTOR, run=run)
        if target is not None:
            transition_stage(session, stage, target, WORKER_ACTOR, run=run)
    return run_id


async def run_worker(app_state: State, settings: Settings) -> None:
    """Processes jobs until cancelled, sleeping while there is nothing to do."""
    # Imported here: it imports this module.
    from agent_workspace_api.staging import reap_expired

    next_reap = 0.0
    while True:
        run_id = None
        if settings.staging_docker_path and time.monotonic() >= next_reap:
            next_reap = time.monotonic() + REAP_INTERVAL_SECONDS
            try:
                await asyncio.to_thread(
                    reap_expired, app_state.session_factory, settings, app_state.runner
                )
            except Exception as error:
                logger.error("Staging cleanup failed: %s", type(error).__name__)
        try:
            run_id = await asyncio.to_thread(
                process_next_job, app_state.session_factory, app_state.executor, settings
            )
        except Exception as error:
            # A dead loop would silently stop all jobs, for example after a database outage.
            logger.error("Worker poll failed: %s", type(error).__name__)
        if run_id is None:
            await asyncio.sleep(settings.worker_poll_seconds)
