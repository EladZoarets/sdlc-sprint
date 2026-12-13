import base64
import os
import stat
import uuid
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Header, Query, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from agent_workspace_api.change_request import (
    describe_change,
    list_changes,
    queue_implementation,
    reactivate_failed_change,
    submit_change,
)
from agent_workspace_api.db import SessionDep
from agent_workspace_api.errors import ApiError
from agent_workspace_api.models import (
    Approval,
    ApprovalDecision,
    Artifact,
    AuditEvent,
    AuditEventType,
    ChangeRequestStatus,
    Run,
    SdlcExecution,
    Stage,
    StageKind,
    StageStatus,
    StagingDeployment,
)
from agent_workspace_api.routes.ventures import find_stage
from agent_workspace_api.schemas import (
    PIPELINE_ORDER,
    ApprovalOut,
    ArtifactOut,
    ArtifactVersionCreate,
    AuditEventList,
    AuditEventOut,
    ChangeRequestCreate,
    ChangeRequestOut,
    ChangeSubmitOut,
    LogOut,
    MonitorLogsOut,
    MonitorSdlcOut,
    MonitorStageOut,
    MonitorStagingOut,
    RunMonitorOut,
    RunOut,
    SdlcExecutionOut,
    StageDecision,
    StageOut,
)
from agent_workspace_api.sdlc import (
    check_for_merge,
    cost_complete,
    latest_execution,
    latest_log,
    total_cost_usd,
)
from agent_workspace_api.settings import Settings
from agent_workspace_api.staging import BUILD_LOG
from agent_workspace_api.staging import stop as stop_staging
from agent_workspace_api.workflow import (
    active_change,
    cancel_stage,
    create_artifact_version,
    end_change,
    find_venture,
    lock_stage,
    record_decision,
    start_run,
)

# There is no authentication yet, so commands other than decisions are attributed to the API.
API_ACTOR = "api"
LOG_TAIL_BYTES = 32 * 1024

router = APIRouter(prefix="/ventures")


def get_settings() -> Settings:
    return Settings()


def encode_cursor(sequence: int) -> str:
    return base64.urlsafe_b64encode(str(sequence).encode()).decode()


def decode_cursor(cursor: str) -> int:
    try:
        return int(base64.b64decode(cursor, altchars=b"-_", validate=True).decode())
    except ValueError:
        raise ApiError(
            422, "pagination.invalid_cursor", "The cursor is invalid. Use a returned next_cursor."
        ) from None


@router.post("/{venture_id}/stages/{kind}/runs", status_code=202)
def start_stage_run(
    venture_id: uuid.UUID,
    kind: StageKind,
    session: SessionDep,
    response: Response,
    idempotency_key: Annotated[str | None, Header(min_length=1, max_length=200)] = None,
) -> RunOut:
    stage = lock_stage(session, venture_id, kind)
    run, replayed = start_run(session, stage, idempotency_key, API_ACTOR)
    if replayed:
        response.status_code = 200
    elif kind == StageKind.CHANGE_REQUEST:
        reactivate_failed_change(session, stage)
    session.flush()
    return RunOut.model_validate(run)


@router.get("/{venture_id}/stages/{kind}/runs")
def list_runs(venture_id: uuid.UUID, kind: StageKind, session: SessionDep) -> list[RunOut]:
    stage = find_stage(session, venture_id, kind)
    runs = session.scalars(
        select(Run).where(Run.stage_id == stage.id).order_by(Run.created_at.desc(), Run.id.desc())
    )
    return [RunOut.model_validate(run) for run in runs]


def decide(
    session: SessionDep,
    venture_id: uuid.UUID,
    kind: StageKind,
    decision: ApprovalDecision,
    payload: StageDecision,
) -> StageOut:
    stage = lock_stage(session, venture_id, kind)
    record_decision(
        session, stage, decision, payload.decided_by, payload.comment, payload.artifact_id
    )
    session.flush()
    return StageOut.model_validate(stage)


@router.post("/{venture_id}/stages/{kind}/approve")
def approve_stage(
    venture_id: uuid.UUID, kind: StageKind, payload: StageDecision, session: SessionDep
) -> StageOut:
    approved = decide(session, venture_id, kind, ApprovalDecision.APPROVED, payload)
    if kind != StageKind.CHANGE_REQUEST:
        return approved
    # In the same transaction: an approved brief always has its implementation run.
    stage = lock_stage(session, venture_id, kind)
    queue_implementation(session, stage, payload.decided_by)
    session.flush()
    return StageOut.model_validate(stage)


@router.post("/{venture_id}/stages/{kind}/reject")
def reject_stage(
    venture_id: uuid.UUID, kind: StageKind, payload: StageDecision, session: SessionDep
) -> StageOut:
    return decide(session, venture_id, kind, ApprovalDecision.REJECTED, payload)


def find_execution(session: Session, venture_id: uuid.UUID) -> SdlcExecution | None:
    return latest_execution(session, venture_id)


@router.post("/{venture_id}/stages/{kind}/cancel")
def cancel(
    venture_id: uuid.UUID,
    kind: StageKind,
    session: SessionDep,
    request: Request,
    background: BackgroundTasks,
    settings: Annotated[Settings, Depends(get_settings)],
) -> StageOut:
    stage = lock_stage(session, venture_id, kind)
    stops_sdlc = kind == StageKind.SDLC_RUN and stage.status != StageStatus.CANCELLED
    stops_staging = kind == StageKind.STAGING and stage.status != StageStatus.CANCELLED
    cancel_stage(session, stage, API_ACTOR)
    change_id = None
    if kind == StageKind.CHANGE_REQUEST:
        # Also on a stage already cancelled, so that no change is left active behind it.
        change = active_change(session, venture_id, lock=True)
        if change is not None:
            stops_sdlc = change.status == ChangeRequestStatus.IMPLEMENTING
            stops_staging = change.status == ChangeRequestStatus.DEPLOYING
            change_id = change.id
            end_change(change, ChangeRequestStatus.CANCELLED)
    session.flush()
    if stops_sdlc:
        # A cancelled run is never claimed again, so its session is stopped and checked here,
        # after the response and so after the cancellation is committed.
        background.add_task(
            check_for_merge,
            settings,
            request.app.state.session_factory,
            request.app.state.runner,
            venture_id,
            change_id,
        )
    if stops_staging:
        background.add_task(
            stop_staging,
            settings,
            request.app.state.session_factory,
            request.app.state.runner,
            venture_id,
            kind == StageKind.CHANGE_REQUEST,
        )
    return StageOut.model_validate(stage)


@router.post("/{venture_id}/staging/stop", status_code=204)
def stop_deployment(
    venture_id: uuid.UUID,
    session: SessionDep,
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> None:
    """Remove the venture's deployment, whatever the status of its stage."""
    find_venture(session, venture_id)
    state = request.app.state
    if not stop_staging(settings, state.session_factory, state.runner, venture_id):
        raise ApiError(502, "staging.stop_failed", "The containers could not be removed.")


@router.post("/{venture_id}/change-requests", status_code=201)
def submit_change_request(
    venture_id: uuid.UUID, payload: ChangeRequestCreate, session: SessionDep
) -> ChangeSubmitOut:
    stage = lock_stage(session, venture_id, StageKind.CHANGE_REQUEST)
    change, run = submit_change(session, stage, payload.text, payload.requested_by, API_ACTOR)
    session.flush()
    return ChangeSubmitOut(
        change_request=describe_change(session, stage, change), run=RunOut.model_validate(run)
    )


@router.get("/{venture_id}/change-requests")
def list_change_requests(venture_id: uuid.UUID, session: SessionDep) -> list[ChangeRequestOut]:
    stage = find_stage(session, venture_id, StageKind.CHANGE_REQUEST)
    return list_changes(session, stage)


@router.get("/{venture_id}/sdlc-execution")
def get_sdlc_execution(venture_id: uuid.UUID, session: SessionDep) -> SdlcExecutionOut:
    find_venture(session, venture_id)
    execution = find_execution(session, venture_id)
    if execution is None:
        raise ApiError(404, "sdlc.execution_not_found", "The venture has no SDLC execution.")
    run_id = execution.plugin_state.get("run_id")
    return SdlcExecutionOut.model_validate(execution).model_copy(
        update={"run_id": None if run_id is None else uuid.UUID(run_id)}
    )


def read_log_tail(path: Path) -> LogOut | None:
    """The end of a log. A session can write beside it, so links and pipes are not read."""

    def opener(name: str, flags: int) -> int:
        return os.open(name, flags | os.O_NOFOLLOW | os.O_NONBLOCK)

    if os.path.realpath(path) != str(path):
        return None
    try:
        with open(path, "rb", opener=opener) as log:
            status = os.fstat(log.fileno())
            if not stat.S_ISREG(status.st_mode):
                return None
            log.seek(max(status.st_size - LOG_TAIL_BYTES, 0))
            text = log.read(LOG_TAIL_BYTES).decode(errors="replace")
    except OSError:
        return None
    return LogOut(name=path.name, text=text, truncated=status.st_size > LOG_TAIL_BYTES)


@router.get("/{venture_id}/run-monitor")
def get_run_monitor(
    venture_id: uuid.UUID,
    session: SessionDep,
    settings: Annotated[Settings, Depends(get_settings)],
) -> RunMonitorOut:
    """Read-only, and runs no command, so it is cheap to poll."""
    stages = sorted(
        find_venture(session, venture_id).stages, key=lambda stage: PIPELINE_ORDER[stage.kind]
    )
    runs = session.scalars(
        select(Run)
        .where(Run.stage_id.in_([stage.id for stage in stages]))
        .order_by(Run.created_at, Run.id)
    )
    # Later rows win, which leaves each stage's newest run.
    latest = {run.stage_id: RunOut.model_validate(run) for run in runs}

    sdlc = sdlc_log = None
    execution = find_execution(session, venture_id)
    if execution is not None:
        product = f"https://github.com/{execution.service_repo}/pull/"
        sprint = f"https://github.com/{execution.sprint_repo}/pull/"
        sdlc = MonitorSdlcOut(
            phase=execution.phase,
            product_prs=[url for url in execution.pr_urls if url.startswith(product)],
            sprint_prs=[url for url in execution.pr_urls if url.startswith(sprint)],
            linear_issues=execution.linear_issues,
            total_cost_usd=total_cost_usd(execution),
            cost_complete=cost_complete(execution),
            error_code=execution.error_code,
            error_message=execution.error_message,
        )
        if (path := latest_log(execution)) is not None:
            sdlc_log = read_log_tail(path)

    staging_log = None
    deployment = session.scalar(
        select(StagingDeployment)
        .where(StagingDeployment.venture_id == venture_id)
        .order_by(StagingDeployment.created_at.desc(), StagingDeployment.id.desc())
        .limit(1)
    )
    if deployment is not None:
        root = settings.staging_workspace_dir.resolve()
        path = root / str(venture_id) / str(deployment.run_id) / BUILD_LOG
        staging_log = read_log_tail(path)

    return RunMonitorOut(
        stages=[
            MonitorStageOut(kind=stage.kind, status=stage.status, latest_run=latest.get(stage.id))
            for stage in stages
        ],
        sdlc=sdlc,
        staging=None if deployment is None else MonitorStagingOut.model_validate(deployment),
        logs=MonitorLogsOut(sdlc=sdlc_log, staging=staging_log),
    )


@router.get("/{venture_id}/stages/{kind}/artifacts")
def list_artifacts(
    venture_id: uuid.UUID, kind: StageKind, session: SessionDep
) -> list[ArtifactOut]:
    stage = find_stage(session, venture_id, kind)
    artifacts = session.scalars(
        select(Artifact)
        .where(Artifact.stage_id == stage.id)
        .order_by(Artifact.version, Artifact.created_at, Artifact.id)
    )
    return [ArtifactOut.model_validate(artifact) for artifact in artifacts]


@router.post("/{venture_id}/stages/{kind}/artifacts/{artifact_id}/versions", status_code=201)
def edit_artifact(
    venture_id: uuid.UUID,
    kind: StageKind,
    artifact_id: uuid.UUID,
    payload: ArtifactVersionCreate,
    session: SessionDep,
) -> ArtifactOut:
    stage = lock_stage(session, venture_id, kind)
    artifact = create_artifact_version(
        session, stage, artifact_id, payload.content, payload.edited_by, payload.comment
    )
    return ArtifactOut.model_validate(artifact)


@router.get("/{venture_id}/stages/{kind}/approvals")
def list_approvals(
    venture_id: uuid.UUID, kind: StageKind, session: SessionDep
) -> list[ApprovalOut]:
    stage = find_stage(session, venture_id, kind)
    approvals = session.scalars(
        select(Approval)
        .where(Approval.stage_id == stage.id)
        .order_by(Approval.created_at, Approval.id)
    )
    return [ApprovalOut.model_validate(approval) for approval in approvals]


@router.get("/{venture_id}/events")
def list_events(
    venture_id: uuid.UUID,
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    cursor: str | None = None,
    stage: StageKind | None = None,
    event_type: AuditEventType | None = None,
) -> AuditEventList:
    find_venture(session, venture_id)
    query = (
        select(AuditEvent, Stage.kind)
        .outerjoin(Stage, Stage.id == AuditEvent.stage_id)
        .where(AuditEvent.venture_id == venture_id)
        .order_by(AuditEvent.sequence)
        # One extra row shows whether another page exists.
        .limit(limit + 1)
    )
    if cursor is not None:
        query = query.where(AuditEvent.sequence > decode_cursor(cursor))
    if stage is not None:
        query = query.where(Stage.kind == stage)
    if event_type is not None:
        query = query.where(AuditEvent.event_type == event_type)
    rows = session.execute(query).all()
    items = [
        AuditEventOut.model_validate(event).model_copy(update={"stage_kind": stage_kind})
        for event, stage_kind in rows[:limit]
    ]
    return AuditEventList(
        items=items,
        next_cursor=encode_cursor(items[-1].sequence) if len(rows) > limit else None,
    )
