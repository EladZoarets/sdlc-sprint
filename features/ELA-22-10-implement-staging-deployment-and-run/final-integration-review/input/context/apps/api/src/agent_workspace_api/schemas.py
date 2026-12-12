import uuid
from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from agent_workspace_api.models import (
    ApprovalDecision,
    AuditEventType,
    RunStatus,
    SdlcPhase,
    StageKind,
    StageStatus,
    StagingPhase,
)

PIPELINE_ORDER = {kind: position for position, kind in enumerate(StageKind)}

Name = Annotated[str, Field(min_length=1, max_length=200)]
Description = Annotated[str, Field(max_length=5000)]


class RequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class VentureCreate(RequestModel):
    name: Name
    description: Description | None = None


class VentureUpdate(RequestModel):
    """A partial update: only the fields present in the request are applied."""

    name: Name | None = None
    description: Description | None = None

    # Validators skip defaults, so this rejects an explicit null and allows an omitted name.
    @field_validator("name")
    @classmethod
    def name_is_not_null(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("name cannot be null")
        return value


class StageStatusUpdate(RequestModel):
    status: StageStatus


class StageDecision(RequestModel):
    decided_by: Name
    comment: Description | None = None
    # The PRD version the reviewer saw. Required to approve a PRD.
    artifact_id: uuid.UUID | None = None


class ArtifactVersionCreate(RequestModel):
    edited_by: Name
    content: dict[str, Any]
    comment: Description | None = None


class ResponseModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class StageOut(ResponseModel):
    id: uuid.UUID
    venture_id: uuid.UUID
    kind: StageKind
    status: StageStatus
    created_at: datetime
    updated_at: datetime


class VentureOut(ResponseModel):
    id: uuid.UUID
    name: str
    description: str | None
    created_at: datetime
    updated_at: datetime
    stages: list[StageOut]

    @field_validator("stages")
    @classmethod
    def stages_in_pipeline_order(cls, stages: list[StageOut]) -> list[StageOut]:
        return sorted(stages, key=lambda stage: PIPELINE_ORDER[stage.kind])


class VentureList(BaseModel):
    items: list[VentureOut]
    next_cursor: str | None


class RunOut(ResponseModel):
    id: uuid.UUID
    stage_id: uuid.UUID
    status: RunStatus
    attempt: int
    error_code: str | None
    error_message: str | None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime
    updated_at: datetime


class SdlcExecutionOut(ResponseModel):
    venture_id: uuid.UUID
    # The run that last worked on the execution.
    run_id: uuid.UUID | None = None
    feature_id: str
    service_repo: str
    sprint_repo: str
    phase: SdlcPhase
    session_id: uuid.UUID | None
    pr_urls: list[str]
    linear_issues: dict[str, Any] | None
    error_code: str | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime


class MonitorStageOut(BaseModel):
    kind: StageKind
    status: StageStatus
    latest_run: RunOut | None


class MonitorSdlcOut(BaseModel):
    phase: SdlcPhase
    product_prs: list[str]
    sprint_prs: list[str]
    linear_issues: dict[str, Any] | None
    total_cost_usd: float | None
    error_code: str | None
    error_message: str | None


class MonitorStagingOut(ResponseModel):
    phase: StagingPhase
    staging_url: str | None
    head_sha: str | None
    pr_url: str | None
    smoke: dict[str, Any] | None
    error_code: str | None
    error_message: str | None
    # Set while the containers may exist.
    expires_at: datetime | None


class LogOut(BaseModel):
    name: str
    text: str
    truncated: bool


class MonitorLogsOut(BaseModel):
    sdlc: LogOut | None
    staging: LogOut | None


class RunMonitorOut(BaseModel):
    stages: list[MonitorStageOut]
    sdlc: MonitorSdlcOut | None
    staging: MonitorStagingOut | None
    logs: MonitorLogsOut


class ArtifactOut(ResponseModel):
    id: uuid.UUID
    run_id: uuid.UUID | None
    kind: str
    title: str
    uri: str | None
    content: str | None
    version: int
    parent_id: uuid.UUID | None
    created_by: str | None
    source_artifact_id: uuid.UUID | None
    created_at: datetime


class ApprovalOut(ResponseModel):
    id: uuid.UUID
    decision: ApprovalDecision
    decided_by: str
    comment: str | None
    artifact_id: uuid.UUID | None
    created_at: datetime


class AuditEventOut(ResponseModel):
    sequence: int
    event_type: AuditEventType
    stage_kind: StageKind | None = None
    run_id: uuid.UUID | None
    actor: str
    from_status: StageStatus | None
    to_status: StageStatus | None
    error_code: str | None
    details: dict[str, Any]
    created_at: datetime


class AuditEventList(BaseModel):
    items: list[AuditEventOut]
    next_cursor: str | None
