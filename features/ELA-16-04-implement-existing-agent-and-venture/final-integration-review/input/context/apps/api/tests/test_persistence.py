import uuid
from datetime import UTC, datetime
from typing import Any

import pytest
from pydantic import SecretStr
from sqlalchemy import Engine, delete, func, insert, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from agent_workspace_api.models import (
    Approval,
    ApprovalDecision,
    Artifact,
    Base,
    Run,
    RunStatus,
    Stage,
    StageKind,
    StageStatus,
    Venture,
)
from agent_workspace_api.settings import Settings

ENTITIES: tuple[type[Base], ...] = (Venture, Stage, Artifact, Approval, Run)


def build_venture(name: str = "Acme") -> Venture:
    """A venture with two stages, each holding one artifact, approval and run."""
    return Venture(
        name=name,
        stages=[
            Stage(
                kind=kind,
                status=StageStatus.PENDING,
                artifacts=[Artifact(kind="report", title="Findings")],
                approvals=[Approval(decision=ApprovalDecision.APPROVED, decided_by="reviewer")],
                runs=[Run(status=RunStatus.QUEUED)],
            )
            for kind in (StageKind.RESEARCH, StageKind.PRD)
        ],
    )


def save(session_factory: sessionmaker[Session], *records: Base) -> None:
    with session_factory(expire_on_commit=False) as session, session.begin():
        session.add_all(records)


def ids(session_factory: sessionmaker[Session], entity: type[Any]) -> set[uuid.UUID]:
    with session_factory() as session:
        return set(session.scalars(select(entity.id)))


def assert_rejected(
    session_factory: sessionmaker[Session], entity: type[Base], values: dict[str, Any], match: str
) -> None:
    with pytest.raises(IntegrityError, match=match), session_factory() as session, session.begin():
        session.execute(insert(entity).values(**values))


def valid_values(venture: Venture) -> dict[type[Base], dict[str, Any]]:
    stage_id = venture.stages[0].id
    return {
        Venture: {"name": "Other"},
        Stage: {"venture_id": venture.id, "kind": "staging", "status": "pending"},
        Artifact: {"stage_id": stage_id, "kind": "report", "title": "Findings"},
        Approval: {"stage_id": stage_id, "decision": "approved", "decided_by": "reviewer"},
        Run: {"stage_id": stage_id, "status": "queued"},
    }


def test_all_entities_round_trip_with_relationships(
    session_factory: sessionmaker[Session],
) -> None:
    started_at = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
    finished_at = datetime(2026, 1, 2, 4, 5, 6, tzinfo=UTC)
    artifact = Artifact(kind="prd", title="PRD v1", uri="https://example.test/prd", content="Body")
    approval = Approval(decision=ApprovalDecision.REJECTED, decided_by="dana", comment="Redo")
    run = Run(status=RunStatus.SUCCEEDED, started_at=started_at, finished_at=finished_at)
    stage = Stage(
        kind=StageKind.PRD,
        status=StageStatus.AWAITING_APPROVAL,
        artifacts=[artifact],
        approvals=[approval],
        runs=[run],
    )
    venture = Venture(name="Acme", description="Rockets", stages=[stage])
    save(session_factory, venture)

    with session_factory() as session:
        loaded = session.get_one(Venture, venture.id)
        assert (loaded.name, loaded.description) == ("Acme", "Rockets")
        (loaded_stage,) = loaded.stages
        assert loaded_stage.id == stage.id
        assert loaded_stage.venture_id == venture.id
        assert loaded_stage.venture is loaded
        assert loaded_stage.kind is StageKind.PRD
        assert loaded_stage.status is StageStatus.AWAITING_APPROVAL

        (loaded_artifact,) = loaded_stage.artifacts
        assert loaded_artifact.id == artifact.id
        assert loaded_artifact.stage is loaded_stage
        assert (
            loaded_artifact.kind,
            loaded_artifact.title,
            loaded_artifact.uri,
            loaded_artifact.content,
        ) == ("prd", "PRD v1", "https://example.test/prd", "Body")

        (loaded_approval,) = loaded_stage.approvals
        assert loaded_approval.id == approval.id
        assert loaded_approval.stage is loaded_stage
        assert loaded_approval.decision is ApprovalDecision.REJECTED
        assert (loaded_approval.decided_by, loaded_approval.comment) == ("dana", "Redo")

        (loaded_run,) = loaded_stage.runs
        assert loaded_run.id == run.id
        assert loaded_run.stage is loaded_stage
        assert loaded_run.status is RunStatus.SUCCEEDED
        assert (loaded_run.started_at, loaded_run.finished_at) == (started_at, finished_at)


def test_entities_receive_distinct_uuid_ids_by_default(
    session_factory: sessionmaker[Session],
) -> None:
    save(session_factory, build_venture("One"), build_venture("Two"))

    all_ids: list[uuid.UUID] = []
    for entity in ENTITIES:
        entity_ids = ids(session_factory, entity)
        assert len(entity_ids) >= 2, entity.__name__
        assert all(isinstance(value, uuid.UUID) for value in entity_ids)
        all_ids.extend(entity_ids)
    assert len(all_ids) == len(set(all_ids)) == 2 + 4 * 4


def test_duplicate_primary_key_is_rejected(session_factory: sessionmaker[Session]) -> None:
    venture = Venture(name="Acme")
    save(session_factory, venture)

    with pytest.raises(IntegrityError, match="pk_ventures"):
        save(session_factory, Venture(id=venture.id, name="Copy"))


def test_timestamps_are_server_populated_and_timezone_aware(
    session_factory: sessionmaker[Session],
) -> None:
    save(session_factory, build_venture())

    with session_factory() as session:
        for entity in ENTITIES:
            records: list[Any] = list(session.scalars(select(entity)))
            assert records, entity.__name__
            for record in records:
                assert record.created_at.utcoffset() is not None
                assert record.updated_at.utcoffset() is not None
    for entity in ENTITIES:
        for column in ("created_at", "updated_at"):
            server_default = entity.__table__.columns[column].server_default
            assert server_default is not None, f"{entity.__name__}.{column}"


def test_nullable_columns_accept_null_and_round_trip(
    session_factory: sessionmaker[Session],
) -> None:
    venture = build_venture()
    save(session_factory, venture)

    with session_factory() as session:
        loaded = session.get_one(Venture, venture.id)
        assert loaded.description is None
        stage = loaded.stages[0]
        assert (stage.artifacts[0].uri, stage.artifacts[0].content) == (None, None)
        assert stage.approvals[0].comment is None
        assert (stage.runs[0].started_at, stage.runs[0].finished_at) == (None, None)


@pytest.mark.parametrize(
    ("entity", "column"),
    [
        (Venture, "name"),
        (Stage, "venture_id"),
        (Stage, "kind"),
        (Stage, "status"),
        (Artifact, "stage_id"),
        (Artifact, "kind"),
        (Artifact, "title"),
        (Approval, "stage_id"),
        (Approval, "decision"),
        (Approval, "decided_by"),
        (Run, "stage_id"),
        (Run, "status"),
    ],
)
def test_required_columns_reject_null(
    session_factory: sessionmaker[Session], entity: type[Base], column: str
) -> None:
    venture = build_venture()
    save(session_factory, venture)
    values = valid_values(venture)[entity] | {column: None}

    assert_rejected(session_factory, entity, values, f'null value in column "{column}"')


@pytest.mark.parametrize(
    ("entity", "column", "constraint"),
    [
        (Stage, "venture_id", "fk_stages_venture_id_ventures"),
        (Artifact, "stage_id", "fk_artifacts_stage_id_stages"),
        (Approval, "stage_id", "fk_approvals_stage_id_stages"),
        (Run, "stage_id", "fk_runs_stage_id_stages"),
    ],
)
def test_child_rows_require_existing_parent(
    session_factory: sessionmaker[Session], entity: type[Base], column: str, constraint: str
) -> None:
    venture = build_venture()
    save(session_factory, venture)
    values = valid_values(venture)[entity] | {column: uuid.uuid4()}

    assert_rejected(session_factory, entity, values, constraint)


def test_stage_kind_is_unique_per_venture(session_factory: sessionmaker[Session]) -> None:
    first, second = Venture(name="One"), Venture(name="Two")
    first.stages = [Stage(kind=StageKind.RESEARCH, status=StageStatus.PENDING)]
    save(session_factory, first, second)

    save(
        session_factory,
        Stage(venture_id=second.id, kind=StageKind.RESEARCH, status=StageStatus.PENDING),
    )
    with pytest.raises(IntegrityError, match="uq_stages_venture_id_kind"):
        save(
            session_factory,
            Stage(venture_id=first.id, kind=StageKind.RESEARCH, status=StageStatus.FAILED),
        )


@pytest.mark.parametrize(
    ("entity", "column", "constraint"),
    [(Stage, "kind", "ck_stages_kind"), (Stage, "status", "ck_stages_status")],
)
def test_stage_check_constraints_reject_unknown_kind_and_status(
    session_factory: sessionmaker[Session], entity: type[Base], column: str, constraint: str
) -> None:
    venture = build_venture()
    save(session_factory, venture)
    values = valid_values(venture)[entity] | {column: "bogus"}

    assert_rejected(session_factory, entity, values, constraint)


@pytest.mark.parametrize(
    ("entity", "column", "constraint"),
    [(Approval, "decision", "ck_approvals_decision"), (Run, "status", "ck_runs_status")],
)
def test_approval_and_run_check_constraints_reject_unknown_values(
    session_factory: sessionmaker[Session], entity: type[Base], column: str, constraint: str
) -> None:
    venture = build_venture()
    save(session_factory, venture)
    values = valid_values(venture)[entity] | {column: "bogus"}

    assert_rejected(session_factory, entity, values, constraint)


def test_every_enum_value_is_accepted_by_database(
    session_factory: sessionmaker[Session],
) -> None:
    ventures = [Venture(name=status.value) for status in StageStatus]
    for venture, status in zip(ventures, StageStatus, strict=True):
        venture.stages = [Stage(kind=kind, status=status) for kind in StageKind]
    stage = ventures[0].stages[0]
    stage.approvals = [Approval(decision=value, decided_by="dana") for value in ApprovalDecision]
    stage.runs = [Run(status=value) for value in RunStatus]

    save(session_factory, *ventures)

    with session_factory() as session:
        assert set(session.scalars(select(Stage.kind))) == set(StageKind)
        assert set(session.scalars(select(Stage.status))) == set(StageStatus)
        assert set(session.scalars(select(Approval.decision))) == set(ApprovalDecision)
        assert set(session.scalars(select(Run.status))) == set(RunStatus)


def row_counts(session_factory: sessionmaker[Session]) -> list[int]:
    with session_factory() as session:
        return [
            session.scalar(select(func.count()).select_from(entity)) or 0 for entity in ENTITIES
        ]


def test_cascade_delete_from_venture_removes_all_descendants(
    engine: Engine, session_factory: sessionmaker[Session]
) -> None:
    doomed, kept = build_venture("Doomed"), build_venture("Kept")
    save(session_factory, doomed, kept)
    assert row_counts(session_factory) == [2, 4, 4, 4, 4]

    with engine.begin() as connection:
        connection.execute(delete(Venture).where(Venture.id == doomed.id))

    assert row_counts(session_factory) == [1, 2, 2, 2, 2]
    assert ids(session_factory, Venture) == {kept.id}
    assert ids(session_factory, Stage) == {stage.id for stage in kept.stages}
    for entity, attribute in ((Artifact, "artifacts"), (Approval, "approvals"), (Run, "runs")):
        assert ids(session_factory, entity) == {
            child.id for stage in kept.stages for child in getattr(stage, attribute)
        }


def test_cascade_delete_from_stage_removes_its_records(
    session_factory: sessionmaker[Session],
) -> None:
    venture = build_venture()
    save(session_factory, venture)
    doomed, kept = venture.stages

    with session_factory() as session, session.begin():
        session.delete(session.get_one(Stage, doomed.id))

    assert row_counts(session_factory) == [1, 1, 1, 1, 1]
    assert ids(session_factory, Stage) == {kept.id}
    assert ids(session_factory, Artifact) == {kept.artifacts[0].id}
    assert ids(session_factory, Approval) == {kept.approvals[0].id}
    assert ids(session_factory, Run) == {kept.runs[0].id}


def test_settings_never_render_database_password() -> None:
    settings = Settings(
        database_url=SecretStr("postgresql+psycopg://user:hunter2@db.internal:5432/app")
    )

    rendered = [
        str(settings),
        repr(settings),
        str(settings.model_dump()),
        str(settings.model_dump(mode="json")),
        settings.model_dump_json(),
    ]

    for text_form in rendered:
        assert "hunter2" not in text_form
        assert "db.internal" not in text_form
