import base64
import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Query, Response
from sqlalchemy import select, tuple_
from sqlalchemy.orm import Session, selectinload

from agent_workspace_api.db import SessionDep
from agent_workspace_api.errors import ApiError
from agent_workspace_api.models import Stage, StageKind, StageStatus, Venture
from agent_workspace_api.schemas import (
    StageOut,
    StageStatusUpdate,
    VentureCreate,
    VentureList,
    VentureOut,
    VentureUpdate,
)

GATE_DECISIONS = {StageStatus.APPROVED, StageStatus.REJECTED}

router = APIRouter(prefix="/ventures")


def encode_cursor(venture: Venture) -> str:
    position = f"{venture.created_at.isoformat()}|{venture.id}"
    return base64.urlsafe_b64encode(position.encode()).decode()


def decode_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    try:
        position = base64.b64decode(cursor, altchars=b"-_", validate=True).decode()
        created_at, venture_id = position.split("|")
        return datetime.fromisoformat(created_at), uuid.UUID(venture_id)
    except ValueError:
        raise ApiError(
            422, "pagination.invalid_cursor", "The cursor is invalid. Use a returned next_cursor."
        ) from None


def find_venture(session: Session, venture_id: uuid.UUID) -> Venture:
    venture = session.get(Venture, venture_id)
    if venture is None:
        raise ApiError(404, "venture.not_found", "The venture does not exist.")
    return venture


def find_stage(session: Session, venture_id: uuid.UUID, kind: StageKind) -> Stage:
    for stage in find_venture(session, venture_id).stages:
        if stage.kind == kind:
            return stage
    raise ApiError(404, "stage.not_found", "The venture has no stage of this kind.")


@router.post("", status_code=201)
def create_venture(payload: VentureCreate, session: SessionDep, response: Response) -> VentureOut:
    venture = Venture(
        name=payload.name,
        description=payload.description,
        stages=[Stage(kind=kind, status=StageStatus.PENDING) for kind in StageKind],
    )
    session.add(venture)
    session.flush()
    response.headers["Location"] = f"/ventures/{venture.id}"
    return VentureOut.model_validate(venture)


@router.get("")
def list_ventures(
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    cursor: str | None = None,
) -> VentureList:
    query = (
        select(Venture)
        .options(selectinload(Venture.stages))
        .order_by(Venture.created_at, Venture.id)
        # One extra row shows whether another page exists.
        .limit(limit + 1)
    )
    if cursor is not None:
        query = query.where(tuple_(Venture.created_at, Venture.id) > decode_cursor(cursor))
    ventures = session.scalars(query).all()
    page = ventures[:limit]
    return VentureList(
        items=[VentureOut.model_validate(venture) for venture in page],
        next_cursor=encode_cursor(page[-1]) if len(ventures) > limit else None,
    )


@router.get("/{venture_id}")
def get_venture(venture_id: uuid.UUID, session: SessionDep) -> VentureOut:
    return VentureOut.model_validate(find_venture(session, venture_id))


@router.patch("/{venture_id}")
def update_venture(
    venture_id: uuid.UUID, payload: VentureUpdate, session: SessionDep
) -> VentureOut:
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise ApiError(422, "venture.empty_update", "Provide a name or a description to update.")
    venture = find_venture(session, venture_id)
    for field, value in changes.items():
        setattr(venture, field, value)
    session.flush()
    return VentureOut.model_validate(venture)


@router.get("/{venture_id}/stages")
def list_stages(venture_id: uuid.UUID, session: SessionDep) -> list[StageOut]:
    return VentureOut.model_validate(find_venture(session, venture_id)).stages


@router.get("/{venture_id}/stages/{kind}")
def get_stage(venture_id: uuid.UUID, kind: StageKind, session: SessionDep) -> StageOut:
    return StageOut.model_validate(find_stage(session, venture_id, kind))


@router.patch("/{venture_id}/stages/{kind}")
def update_stage_status(
    venture_id: uuid.UUID, kind: StageKind, payload: StageStatusUpdate, session: SessionDep
) -> StageOut:
    if payload.status in GATE_DECISIONS:
        raise ApiError(
            422,
            "stage.gate_decision_not_allowed",
            "Gate decisions cannot be set here. Record them through the approval flow.",
        )
    stage = find_stage(session, venture_id, kind)
    stage.status = payload.status
    session.flush()
    return StageOut.model_validate(stage)
