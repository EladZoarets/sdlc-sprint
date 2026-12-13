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
    ChangeRequest,
    ChangeRequestStatus,
    Run,
    RunStatus,
    Stage,
    StageKind,
    StageStatus,
    Venture,
)

GATED_STAGES = frozenset({StageKind.RESEARCH, StageKind.PRD, StageKind.ARCHITECTURE})
# Stages whose approval binds a versioned, editable document. The value is both the artifact
# kind and the prefix of the error codes.
DOCUMENT_STAGES = {StageKind.PRD: "prd", StageKind.ARCHITECTURE: "architecture"}
DOCUMENT_NAMES = {"prd": "PRD", "architecture": "architecture document"}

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
ACTIVE_CHANGE_STATUSES = (
    ChangeRequestStatus.DRAFTING,
    ChangeRequestStatus.APPROVED,
    ChangeRequestStatus.IMPLEMENTING,
    ChangeRequestStatus.DEPLOYING,
)
REOPENABLE = frozenset(
    {StageStatus.APPROVED, StageStatus.CANCELLED, StageStatus.FAILED, StageStatus.REJECTED}
)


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


def reopen_change_stage(session: Session, stage: Stage, actor: str) -> None:
    """Return a locked change-request stage to `pending` for its next run.

    Every change uses the same stage, so this is the only way out of `approved` and `cancelled`.
    """
    current = stage.status
    if stage.kind != StageKind.CHANGE_REQUEST or current not in REOPENABLE:
        raise invalid_transition(current, StageStatus.PENDING)
    stage.status = StageStatus.PENDING
    record_event(
        session,
        stage,
        AuditEventType.STAGE_TRANSITIONED,
        actor,
        from_status=current,
        to_status=StageStatus.PENDING,
    )


def active_change(
    session: Session, venture_id: uuid.UUID, *, lock: bool = False
) -> ChangeRequest | None:
    query = select(ChangeRequest).where(
        ChangeRequest.venture_id == venture_id, ChangeRequest.status.in_(ACTIVE_CHANGE_STATUSES)
    )
    return session.scalars(query.with_for_update() if lock else query).one_or_none()


def end_change(change: ChangeRequest, status: ChangeRequestStatus) -> None:
    """`ended_at` comes from the database clock, as do the runs and events the metrics count."""
    change.status = status
    change.ended_at = func.now()


def fail_active_change(session: Session, stage: Stage, run: Run) -> None:
    """A change whose run ended for good is no longer active."""
    if stage.kind != StageKind.CHANGE_REQUEST:
        return
    change = active_change(session, stage.venture_id, lock=True)
    if change is None:
        return
    end_change(change, ChangeRequestStatus.FAILED)
    change.error_code, change.error_message = run.error_code, run.error_message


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


def ensure_architecture_document_approved(session: Session, stage: Stage) -> None:
    """A stage status alone does not show that a person approved an architecture document."""
    approved = session.scalar(
        select(Approval.id)
        .join(Stage, Stage.id == Approval.stage_id)
        .join(Artifact, Artifact.id == Approval.artifact_id)
        .where(
            Stage.venture_id == stage.venture_id,
            Stage.kind == StageKind.ARCHITECTURE,
            Approval.decision == ApprovalDecision.APPROVED,
            Artifact.kind == "architecture",
        )
        .limit(1)
    )
    if approved is None:
        raise ApiError(
            409,
            "sdlc.architecture_not_approved",
            "Approve an architecture document before starting SDLC.",
            {"blocking": [StageKind.ARCHITECTURE.value]},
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
    if stage.kind == StageKind.SDLC_RUN:
        ensure_architecture_document_approved(session, stage)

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


def require_latest_version(latest: Artifact | None, artifact_id: uuid.UUID, kind: str) -> Artifact:
    """A decision applies to the version the reviewer saw."""
    if latest is None or latest.id != artifact_id:
        details = (
            {}
            if latest is None
            else {"latest_artifact_id": str(latest.id), "latest_version": latest.version}
        )
        raise ApiError(
            409,
            f"{kind}.version_stale",
            f"A newer version of the {DOCUMENT_NAMES[kind]} exists.",
            details,
        )
    return latest


def require_document_version(
    session: Session, stage: Stage, run: Run | None, artifact_id: uuid.UUID | None, kind: str
) -> Artifact:
    name = DOCUMENT_NAMES[kind]
    article = "An" if kind == "architecture" else "A"
    require_run_artifact(
        session,
        run,
        kind,
        f"{kind}.document_missing",
        f"{article} {name} can only be approved with a document from a succeeded run.",
    )
    if artifact_id is None:
        raise ApiError(
            422, f"{kind}.artifact_id_required", f"Name the {name} version that is being approved."
        )
    return require_latest_version(latest_artifact(session, stage, kind), artifact_id, kind)


def record_decision(
    session: Session,
    stage: Stage,
    decision: ApprovalDecision,
    decided_by: str,
    comment: str | None,
    artifact_id: uuid.UUID | None = None,
) -> None:
    """`artifact_id` names a document version. Research binds the report of its latest run."""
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
    elif stage.kind == StageKind.CHANGE_REQUEST:
        if decision == ApprovalDecision.APPROVED:
            artifact = require_run_artifact(
                session,
                run,
                "change_brief",
                "change_request.brief_missing",
                "A change can only be approved with a brief from a succeeded run.",
            )
        else:
            artifact = run_artifact(session, run, "change_brief")
    elif stage.kind in DOCUMENT_STAGES:
        kind = DOCUMENT_STAGES[stage.kind]
        if decision == ApprovalDecision.APPROVED:
            artifact = require_document_version(session, stage, run, artifact_id, kind)
        else:
            artifact = latest_artifact(session, stage, kind)
            if artifact_id is not None:
                require_latest_version(artifact, artifact_id, kind)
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
    """Stores an edit of a locked stage's latest document as a new version."""
    # Imported here: these import the worker, which imports this module.
    from agent_workspace_api import architecture, prd

    if stage.status != StageStatus.AWAITING_APPROVAL:
        raise ApiError(
            409, "stage.not_awaiting_approval", "The stage is not waiting for an approval."
        )
    if stage.kind not in DOCUMENT_STAGES:
        raise ApiError(
            409,
            "artifact.edit_not_supported",
            "Only a PRD or an architecture document can be edited.",
        )
    kind = DOCUMENT_STAGES[stage.kind]
    name = DOCUMENT_NAMES[kind]
    edit_document, output_error = {
        StageKind.PRD: (prd.edit_document, prd.PrdOutputError),
        StageKind.ARCHITECTURE: (architecture.edit_document, architecture.ArchitectureOutputError),
    }[stage.kind]
    conflict = ApiError(
        409, "artifact.version_conflict", f"Only the latest version of the {name} can be edited."
    )
    base = latest_artifact(session, stage, kind)
    if base is None or base.id != base_artifact_id:
        raise conflict
    try:
        document = edit_document(base.content or "", content)
    except output_error:
        raise ApiError(422, f"{kind}.invalid_content", f"The {name} content is invalid.") from None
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
