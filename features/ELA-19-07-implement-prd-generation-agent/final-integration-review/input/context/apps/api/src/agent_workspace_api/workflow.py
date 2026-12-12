"""The stage state machine. Every stage write goes through here, in the caller's transaction."""

import json
import uuid
from datetime import UTC, datetime
from typing import Any

from psycopg.errors import UniqueViolation
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from agent_workspace_api.errors import ApiError
from agent_workspace_api.models import (
    Approval,
    ApprovalDecision,
    Artifact,
    AuditEvent,
    AuditEventType,
    Run,
    RunStatus,
    Stage,
    StageKind,
    StageStatus,
    Venture,
)

GATED_STAGES = frozenset({StageKind.RESEARCH, StageKind.PRD, StageKind.ARCHITECTURE})

TRANSITIONS: dict[StageStatus, frozenset[StageStatus]] = {
    StageStatus.PENDING: frozenset({StageStatus.IN_PROGRESS, StageStatus.CANCELLED}),
    StageStatus.IN_PROGRESS: frozenset(
        {
            StageStatus.AWAITING_APPROVAL,
            StageStatus.APPROVED,
            StageStatus.FAILED,
            StageStatus.CANCELLED,
        }
    ),
    StageStatus.AWAITING_APPROVAL: frozenset(
        {StageStatus.APPROVED, StageStatus.REJECTED, StageStatus.CANCELLED}
    ),
    StageStatus.FAILED: frozenset({StageStatus.IN_PROGRESS, StageStatus.CANCELLED}),
    StageStatus.REJECTED: frozenset({StageStatus.IN_PROGRESS, StageStatus.CANCELLED}),
    StageStatus.APPROVED: frozenset(),
    StageStatus.CANCELLED: frozenset(),
}

STARTABLE = frozenset({StageStatus.PENDING, StageStatus.FAILED, StageStatus.REJECTED})
ACTIVE_RUN_STATUSES = (RunStatus.QUEUED, RunStatus.RUNNING)


def invalid_transition(current: StageStatus, target: StageStatus) -> ApiError:
    return ApiError(
        409,
        "stage.invalid_transition",
        "The stage cannot move to this status.",
        {"from": current.value, "to": target.value},
    )


def run_already_active() -> ApiError:
    return ApiError(409, "run.already_active", "The stage already has a queued or running run.")


def find_venture(session: Session, venture_id: uuid.UUID) -> Venture:
    venture = session.get(Venture, venture_id)
    if venture is None:
        raise ApiError(404, "venture.not_found", "The venture does not exist.")
    return venture


def stage_not_found() -> ApiError:
    return ApiError(404, "stage.not_found", "The venture has no stage of this kind.")


def lock_stage(session: Session, venture_id: uuid.UUID, kind: StageKind) -> Stage:
    stage = session.scalars(
        select(Stage).where(Stage.venture_id == venture_id, Stage.kind == kind).with_for_update()
    ).one_or_none()
    if stage is None:
        find_venture(session, venture_id)
        raise stage_not_found()
    return stage


def record_event(
    session: Session,
    stage: Stage,
    event_type: AuditEventType,
    actor: str,
    run: Run | None = None,
    from_status: StageStatus | None = None,
    to_status: StageStatus | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    """`run` must already be flushed, so that it has an id.

    The per-venture lock is held until commit, so `sequence` order is commit order and the
    events cursor cannot skip a row. Take stage and run row locks before the first event.
    """
    session.execute(select(func.pg_advisory_xact_lock(func.hashtext(str(stage.venture_id)))))
    session.add(
        AuditEvent(
            venture_id=stage.venture_id,
            stage_id=stage.id,
            run_id=None if run is None else run.id,
            event_type=event_type,
            actor=actor,
            from_status=from_status,
            to_status=to_status,
            error_code=None if run is None else run.error_code,
            details=details or {},
        )
    )


def transition_stage(
    session: Session,
    stage: Stage,
    target: StageStatus,
    actor: str,
    run: Run | None = None,
    approval: bool = False,
) -> Stage:
    """Moves a locked stage. A gated stage is only approved with `approval=True`."""
    current = stage.status
    if current == target:
        return stage
    gate_skipped = target == StageStatus.APPROVED and stage.kind in GATED_STAGES and not approval
    if target not in TRANSITIONS[current] or gate_skipped:
        raise invalid_transition(current, target)
    stage.status = target
    record_event(
        session,
        stage,
        AuditEventType.STAGE_TRANSITIONED,
        actor,
        run=run,
        from_status=current,
        to_status=target,
    )
    return stage


def ensure_predecessors_approved(session: Session, stage: Stage) -> None:
    # No row locks: `approved` is terminal, and locking earlier stages after this one could
    # deadlock two starts.
    statuses = {
        kind: status
        for kind, status in session.execute(
            select(Stage.kind, Stage.status).where(Stage.venture_id == stage.venture_id)
        )
    }
    pipeline = list(StageKind)
    blocking = [
        kind.value
        for kind in pipeline[: pipeline.index(stage.kind)]
        if statuses.get(kind) != StageStatus.APPROVED
    ]
    if blocking:
        raise ApiError(
            409,
            "stage.prerequisite_not_approved",
            "Earlier stages must be approved first.",
            {"blocking": blocking},
        )


def find_active_run(session: Session, stage: Stage) -> Run | None:
    return session.scalars(
        select(Run)
        .where(Run.stage_id == stage.id, Run.status.in_(ACTIVE_RUN_STATUSES))
        .with_for_update()
    ).one_or_none()


def start_run(
    session: Session, stage: Stage, idempotency_key: str | None, actor: str
) -> tuple[Run, bool]:
    """Queues a run for a locked stage. The flag is true when the key replayed an earlier run."""
    if idempotency_key is not None:
        existing = session.scalars(
            select(Run).where(Run.stage_id == stage.id, Run.idempotency_key == idempotency_key)
        ).one_or_none()
        if existing is not None:
            return existing, True
    if stage.status not in STARTABLE:
        if find_active_run(session, stage) is not None:
            raise run_already_active()
        raise invalid_transition(stage.status, StageStatus.IN_PROGRESS)
    ensure_predecessors_approved(session, stage)

    run = Run(stage_id=stage.id, status=RunStatus.QUEUED, idempotency_key=idempotency_key)
    session.add(run)
    try:
        session.flush()
    except IntegrityError as error:
        # A manual PATCH can fail or reject a stage while its run is still active.
        if not (
            isinstance(error.orig, UniqueViolation)
            and error.orig.diag.constraint_name == "uq_runs_stage_id_active"
        ):
            raise
        raise run_already_active() from None
    record_event(session, stage, AuditEventType.RUN_QUEUED, actor, run=run)
    transition_stage(session, stage, StageStatus.IN_PROGRESS, actor, run=run)
    return run, False


def latest_run(session: Session, stage: Stage) -> Run | None:
    return session.scalars(
        select(Run)
        .where(Run.stage_id == stage.id)
        .order_by(Run.created_at.desc(), Run.id.desc())
        .limit(1)
    ).one_or_none()


def run_artifact(session: Session, run: Run | None, kind: str) -> Artifact | None:
    """The artifact of this kind that a succeeded run stored."""
    if run is None or run.status != RunStatus.SUCCEEDED:
        return None
    return session.scalars(
        select(Artifact).where(Artifact.run_id == run.id, Artifact.kind == kind)
    ).one_or_none()


def require_run_artifact(
    session: Session, run: Run | None, kind: str, code: str, message: str
) -> Artifact:
    """A manual PATCH can reach `awaiting_approval` with nothing to approve."""
    artifact = run_artifact(session, run, kind)
    if artifact is None:
        raise ApiError(409, code, message)
    return artifact


def latest_artifact(session: Session, stage: Stage, kind: str) -> Artifact | None:
    return session.scalars(
        select(Artifact)
        .where(Artifact.stage_id == stage.id, Artifact.kind == kind)
        .order_by(Artifact.version.desc())
        .limit(1)
    ).one_or_none()


def require_latest_version(latest: Artifact | None, artifact_id: uuid.UUID) -> Artifact:
    """A decision applies to the version the reviewer saw."""
    if latest is None or latest.id != artifact_id:
        details = (
            {}
            if latest is None
            else {"latest_artifact_id": str(latest.id), "latest_version": latest.version}
        )
        raise ApiError(409, "prd.version_stale", "A newer version of the PRD exists.", details)
    return latest


def require_prd_version(
    session: Session, stage: Stage, run: Run | None, artifact_id: uuid.UUID | None
) -> Artifact:
    require_run_artifact(
        session,
        run,
        "prd",
        "prd.document_missing",
        "A PRD can only be approved with a document from a succeeded run.",
    )
    if artifact_id is None:
        raise ApiError(
            422, "prd.artifact_id_required", "Name the PRD version that is being approved."
        )
    return require_latest_version(latest_artifact(session, stage, "prd"), artifact_id)


def record_decision(
    session: Session,
    stage: Stage,
    decision: ApprovalDecision,
    decided_by: str,
    comment: str | None,
    artifact_id: uuid.UUID | None = None,
) -> None:
    """`artifact_id` names a PRD version. Research binds the report of its latest run."""
    if stage.status != StageStatus.AWAITING_APPROVAL:
        raise ApiError(
            409, "stage.not_awaiting_approval", "The stage is not waiting for an approval."
        )
    run = latest_run(session, stage)
    artifact = None
    if stage.kind == StageKind.RESEARCH:
        if decision == ApprovalDecision.APPROVED:
            artifact = require_run_artifact(
                session,
                run,
                "market_research",
                "research.report_missing",
                "Research can only be approved with a report from a succeeded run.",
            )
        else:
            artifact = run_artifact(session, run, "market_research")
    elif stage.kind == StageKind.PRD:
        if decision == ApprovalDecision.APPROVED:
            artifact = require_prd_version(session, stage, run, artifact_id)
        else:
            artifact = latest_artifact(session, stage, "prd")
            if artifact_id is not None:
                require_latest_version(artifact, artifact_id)
    session.add(
        Approval(
            stage_id=stage.id,
            decision=decision,
            decided_by=decided_by,
            comment=comment,
            artifact_id=None if artifact is None else artifact.id,
        )
    )
    details: dict[str, Any] = {"decision": decision.value}
    if run is not None:
        details["run_id"] = str(run.id)
    if artifact is not None:
        details |= {"artifact_id": str(artifact.id), "version": artifact.version}
    record_event(
        session,
        stage,
        AuditEventType.APPROVAL_RECORDED,
        decided_by,
        details=details,
    )
    transition_stage(session, stage, StageStatus(decision.value), decided_by, approval=True)


def create_artifact_version(
    session: Session,
    stage: Stage,
    base_artifact_id: uuid.UUID,
    content: dict[str, Any],
    edited_by: str,
    comment: str | None = None,
) -> Artifact:
    """Stores an edit of a locked stage's latest PRD as a new version."""
    # Imported here: prd imports the worker, which imports this module.
    from agent_workspace_api.prd import PrdOutputError, edit_document

    if stage.status != StageStatus.AWAITING_APPROVAL:
        raise ApiError(
            409, "stage.not_awaiting_approval", "The stage is not waiting for an approval."
        )
    if stage.kind != StageKind.PRD:
        raise ApiError(409, "artifact.edit_not_supported", "Only a PRD can be edited.")
    conflict = ApiError(
        409, "artifact.version_conflict", "Only the latest version of the PRD can be edited."
    )
    base = latest_artifact(session, stage, "prd")
    if base is None or base.id != base_artifact_id:
        raise conflict
    try:
        document = edit_document(base.content or "", content)
    except PrdOutputError:
        raise ApiError(422, "prd.invalid_content", "The PRD content is invalid.") from None
    artifact = Artifact(
        stage_id=stage.id,
        kind=base.kind,
        title=base.title,
        content=json.dumps(document),
        version=base.version + 1,
        parent_id=base.id,
        created_by=edited_by,
        source_artifact_id=base.source_artifact_id,
    )
    session.add(artifact)
    try:
        session.flush()
    except IntegrityError as error:
        if not (
            isinstance(error.orig, UniqueViolation)
            and error.orig.diag.constraint_name == "uq_artifacts_stage_id_kind_version"
        ):
            raise
        raise conflict from None
    details: dict[str, Any] = {
        "artifact_id": str(artifact.id),
        "parent_id": str(base.id),
        "version": artifact.version,
    }
    if comment is not None:
        details["comment"] = comment
    record_event(session, stage, AuditEventType.ARTIFACT_EDITED, edited_by, details=details)
    return artifact


def cancel_stage(session: Session, stage: Stage, actor: str) -> None:
    if stage.status == StageStatus.CANCELLED:
        return
    run = find_active_run(session, stage)
    if run is not None:
        run.status = RunStatus.CANCELLED
        run.finished_at = datetime.now(UTC)
        record_event(session, stage, AuditEventType.RUN_CANCELLED, actor, run=run)
    transition_stage(session, stage, StageStatus.CANCELLED, actor, run=run)
