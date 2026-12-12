import base64
import uuid
from typing import Annotated

from fastapi import APIRouter, Header, Query, Response
from sqlalchemy import select

from agent_workspace_api.db import SessionDep
from agent_workspace_api.errors import ApiError
from agent_workspace_api.models import (
    ApprovalDecision,
    Artifact,
    AuditEvent,
    AuditEventType,
    Run,
    Stage,
    StageKind,
)
from agent_workspace_api.routes.ventures import find_stage
from agent_workspace_api.schemas import (
    ArtifactOut,
    AuditEventList,
    AuditEventOut,
    RunOut,
    StageDecision,
    StageOut,
)
from agent_workspace_api.workflow import (
    cancel_stage,
    find_venture,
    lock_stage,
    record_decision,
    start_run,
)

# There is no authentication yet, so commands other than decisions are attributed to the API.
API_ACTOR = "api"

router = APIRouter(prefix="/ventures")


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
    record_decision(session, stage, decision, payload.decided_by, payload.comment)
    session.flush()
    return StageOut.model_validate(stage)


@router.post("/{venture_id}/stages/{kind}/approve")
def approve_stage(
    venture_id: uuid.UUID, kind: StageKind, payload: StageDecision, session: SessionDep
) -> StageOut:
    return decide(session, venture_id, kind, ApprovalDecision.APPROVED, payload)


@router.post("/{venture_id}/stages/{kind}/reject")
def reject_stage(
    venture_id: uuid.UUID, kind: StageKind, payload: StageDecision, session: SessionDep
) -> StageOut:
    return decide(session, venture_id, kind, ApprovalDecision.REJECTED, payload)


@router.post("/{venture_id}/stages/{kind}/cancel")
def cancel(venture_id: uuid.UUID, kind: StageKind, session: SessionDep) -> StageOut:
    stage = lock_stage(session, venture_id, kind)
    cancel_stage(session, stage, API_ACTOR)
    session.flush()
    return StageOut.model_validate(stage)


@router.get("/{venture_id}/stages/{kind}/artifacts")
def list_artifacts(
    venture_id: uuid.UUID, kind: StageKind, session: SessionDep
) -> list[ArtifactOut]:
    stage = find_stage(session, venture_id, kind)
    artifacts = session.scalars(
        select(Artifact)
        .where(Artifact.stage_id == stage.id)
        .order_by(Artifact.created_at, Artifact.id)
    )
    return [ArtifactOut.model_validate(artifact) for artifact in artifacts]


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
