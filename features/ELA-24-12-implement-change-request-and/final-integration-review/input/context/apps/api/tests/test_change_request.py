"""The change request flow, with GitHub, git, Docker, the sessions and the model all stubbed."""

import fcntl
import json
import subprocess
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker
from test_sdlc import OWNER, FakeRunner, Spawn, approved_venture, write_result
from test_sdlc import Venture as SdlcVenture
from test_ventures_api import create, statuses
from test_worker import artifacts, claim_and_crash, load_run
from test_workflow_api import cancel, decide, error_of, force_status, start

from agent_workspace_api import change_request, sdlc, staging
from agent_workspace_api.models import (
    ChangeRequest,
    ChangeRequestStatus,
    Run,
    RunStatus,
    SdlcExecution,
    StagingDeployment,
)
from agent_workspace_api.research import make_executor
from agent_workspace_api.routes import workflow
from agent_workspace_api.sdlc_runtime import LOCK_NAME
from agent_workspace_api.settings import Settings
from agent_workspace_api.worker import process_next_job

SessionFactory = sessionmaker[Session]

BRIEF = {
    "title": "Export to CSV",
    "summary": "Users download their list as CSV",
    "acceptance_criteria": ["A CSV file downloads", "It has a header row"],
    "affected_areas": ["list page"],
    "regression_checks": ["The list still loads"],
}
SHA = "a" * 40


@pytest.fixture(autouse=True)
def no_processes(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*args: Any, **kwargs: Any) -> None:
        raise AssertionError(f"a real process was started: {args}")

    monkeypatch.setattr(subprocess, "run", refuse)
    monkeypatch.setattr(subprocess, "Popen", refuse)


@pytest.fixture(autouse=True)
def terminated(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    groups: list[int] = []

    def terminate(group: int, lock_path: Path) -> bool:
        groups.append(group)
        return True

    monkeypatch.setattr(sdlc, "terminate", terminate)
    monkeypatch.setattr(staging, "terminate", terminate)
    return groups


class Runner(FakeRunner):
    """The SDLC fake, plus Docker and the commands staging runs."""

    def __init__(self) -> None:
        super().__init__()
        self.builds: list[list[str]] = []
        self.checked_out = ""

    def respond(self, call: list[str], cwd: Path) -> tuple[int, str]:
        program, words = Path(call[0]).name, call[1:]
        if program == "git" and "checkout" in words:
            self.checked_out = words[-1]
        if program == "git" and "rev-parse" in words:
            return 0, f"{self.checked_out}\n"
        if program == "docker":
            if words[:2] == ["image", "inspect"]:
                return 0, json.dumps({"8080/tcp": {}})
            if words[0] == "inspect":
                return 0, "true\n"
            if words[0] == "port":
                return 0, "127.0.0.1:49200\n"
            return 0, ""
        code, out = super().respond(call, cwd)
        if words[:2] == ["repo", "clone"]:
            (Path(words[3]) / "Dockerfile").write_text("FROM scratch\n")
        if words[:2] == ["pr", "view"]:
            out = json.dumps(json.loads(out) | {"headRefOid": SHA})
        return code, out

    def spawn_detached(
        self,
        argv: Sequence[str],
        cwd: Path,
        env: Any,
        log_path: Path,
        lock_path: Path,
    ) -> int:
        if Path(argv[0]).name != "docker":
            return super().spawn_detached(argv, cwd, env, log_path, lock_path)
        self.builds.append(list(argv))
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.touch()
        return 5000 + len(self.builds)


class App:
    """A delivered venture whose staging is approved, with its model and staged app."""

    def __init__(
        self,
        client: TestClient,
        session_factory: SessionFactory,
        settings: Settings,
        venture_id: str,
        runner: Runner,
    ) -> None:
        self.client = client
        self.session_factory = session_factory
        self.settings = settings
        self.venture_id = venture_id
        self.runner = runner
        self.prompts: list[dict[str, Any]] = []
        self.brief: dict[str, Any] = dict(BRIEF)
        self.model_status = 200
        self.model_cost: float | None = 0.25
        self.smoke_status = 200

    def respond(self, request: httpx.Request) -> httpx.Response:
        if request.url.host != "openrouter.ai":
            return httpx.Response(self.smoke_status)
        self.prompts.append(json.loads(request.content))
        if self.model_status != 200:
            return httpx.Response(self.model_status)
        body: dict[str, Any] = {"choices": [{"message": {"content": json.dumps(self.brief)}}]}
        if self.model_cost is not None:
            body["usage"] = {"cost": self.model_cost}
        return httpx.Response(200, json=body)

    def step(self) -> uuid.UUID | None:
        executor = make_executor(
            self.settings,
            self.session_factory,
            httpx.MockTransport(self.respond),
            runner=self.runner,
        )
        later = datetime.now(UTC) + timedelta(hours=1)
        return process_next_job(self.session_factory, executor, self.settings, later)

    def drive(self, run_id: uuid.UUID, until: Any = None) -> Run:
        for _ in range(40):
            if until is not None and until():
                break
            assert self.step()
            if load_run(self.session_factory, run_id).status != RunStatus.QUEUED:
                break
        else:
            raise AssertionError("the run did not finish")
        return load_run(self.session_factory, run_id)

    def submit(self, text: str = "Add CSV export") -> Any:
        return self.client.post(
            f"/ventures/{self.venture_id}/change-requests",
            json={"text": text, "requested_by": "ana"},
        )

    def submitted(self) -> uuid.UUID:
        """Submit a change and wire the plugin fake to it. Returns the brief run."""
        response = self.submit()
        assert response.status_code == 201, response.text
        self.follow(response.json()["change_request"]["number"])
        return uuid.UUID(response.json()["run"]["id"])

    def follow(self, number: int) -> None:
        self.number = number
        base = SdlcVenture(
            self.client,
            self.session_factory,
            self.settings,
            self.runner,
            self.venture_id,
            uuid.uuid4(),
        )
        feature = f"{base.feature_id}{number:03d}"
        folder = base.directory / "worktrees" / "w" / "worktree" / "features"
        folder = folder / f"{feature}-{base.slug}"
        url = f"https://github.com/{OWNER}/{base.slug}/pull/{number + 1}"
        self.pr_url = url
        self.runner.prs[url] = {"headRefName": f"feature/change-{number}"}

        def succeed(spawn: Spawn) -> None:
            if spawn.phase == "planning":
                (folder / ".sdlc-runtime").mkdir(parents=True, exist_ok=True)
                (folder / "tasks").mkdir(exist_ok=True)
                (folder / "plan-approval.md").write_text("gate: approved\n")
                state = {"phase": "completed", "pr_urls": [url]}
                (folder / ".sdlc-runtime" / "run-state.json").write_text(json.dumps(state))
                (folder / "tasks" / "T-01-only.md").write_text("---\nreview_status: passed\n---\n")
                write_result(spawn, total_cost_usd=1.0)
            elif spawn.phase == "linking":
                mapping = {"parent": "ELA-7", "tasks": {"T-01": "ELA-8"}}
                write_result(spawn, result=json.dumps(mapping), total_cost_usd=0.5)
            else:
                write_result(spawn, total_cost_usd=0.5)

        self.runner.on_spawn = succeed

    def briefed(self) -> uuid.UUID:
        run_id = self.submitted()
        run = self.drive(run_id)
        assert run.status == RunStatus.SUCCEEDED, run.error_code
        return run_id

    def approve(self) -> uuid.UUID:
        response = decide(self.client, self.venture_id, "change_request", "approve")
        assert response.status_code == 200, response.text
        return self.newest_run()

    def restart(self) -> uuid.UUID:
        response = start(self.client, self.venture_id, "change_request")
        assert response.status_code == 202, response.text
        return uuid.UUID(response.json()["id"])

    def delivered_change(self) -> None:
        self.briefed()
        run = self.drive(self.approve())
        assert run.status == RunStatus.SUCCEEDED, run.error_code

    def cancel(self) -> None:
        response = cancel(self.client, self.venture_id, "change_request")
        assert response.status_code == 200, response.text

    def newest_run(self) -> uuid.UUID:
        runs = self.client.get(f"/ventures/{self.venture_id}/stages/change_request/runs").json()
        return uuid.UUID(runs[0]["id"])

    def run_count(self) -> int:
        return len(
            self.client.get(f"/ventures/{self.venture_id}/stages/change_request/runs").json()
        )

    def stage(self) -> str:
        return statuses(self.client, self.venture_id)["change_request"]

    def change(self, number: int | None = None) -> ChangeRequest:
        with self.session_factory() as session:
            query = select(ChangeRequest).order_by(ChangeRequest.number.desc())
            if number is not None:
                query = query.where(ChangeRequest.number == number)
            return session.scalars(query.limit(1)).one()

    def changes(self) -> list[dict[str, Any]]:
        response = self.client.get(f"/ventures/{self.venture_id}/change-requests")
        assert response.status_code == 200, response.text
        items: list[dict[str, Any]] = response.json()
        return items

    def status(self) -> ChangeRequestStatus:
        return self.change().status

    def executions(self) -> list[SdlcExecution]:
        with self.session_factory() as session:
            query = select(SdlcExecution).order_by(SdlcExecution.created_at)
            return list(session.scalars(query))

    def deployments(self) -> list[StagingDeployment]:
        with self.session_factory() as session:
            query = select(StagingDeployment).order_by(StagingDeployment.created_at)
            return list(session.scalars(query))

    def stored(self, run_id: uuid.UUID) -> dict[str, dict[str, Any]]:
        return {
            item.kind: json.loads(item.content or "{}")
            for item in artifacts(self.session_factory)
            if item.run_id == run_id
        }

    def lock_session(self, name: str) -> Path:
        directory = self.settings.sdlc_workspace_dir.resolve() / self.venture_id
        directory.mkdir(parents=True, exist_ok=True)
        return directory / name


@pytest.fixture
def settings(database_url: SecretStr, tmp_path: Path) -> Settings:
    return Settings(
        database_url=database_url,
        worker_enabled=False,
        openrouter_api_key=SecretStr("sk-test"),
        sdlc_execution_enabled=True,
        sdlc_github_owner=OWNER,
        sdlc_workspace_dir=tmp_path / "ventures",
        sdlc_claude_path="/stub/claude",
        sdlc_gh_path="/stub/gh",
        sdlc_plugin_dir="/stub/plugin",
        staging_enabled=True,
        staging_docker_path="/stub/bin/docker",
        staging_workspace_dir=tmp_path / "staging",
    )


@pytest.fixture
def venture_app(
    app: FastAPI, client: TestClient, session_factory: SessionFactory, settings: Settings
) -> App:
    runner = Runner()
    venture_id = approved_venture(client, session_factory)
    response = start(client, venture_id, "sdlc_run")
    assert response.status_code == 202, response.text
    first = SdlcVenture(
        client,
        session_factory,
        settings,
        runner,
        venture_id,
        uuid.UUID(response.json()["id"]),
    )
    runner.on_spawn = first.session_succeeds
    assert first.drive().status == RunStatus.SUCCEEDED
    force_status(session_factory, venture_id, "staging", "approved")
    # What a cancel uses in its background task.
    app.state.runner = runner
    app.dependency_overrides[workflow.get_settings] = lambda: settings
    return App(client, session_factory, settings, venture_id, runner)


class Crash(BaseException):
    pass


# Submit


def test_submit_creates_drafting_change_and_queues_brief_run(venture_app: App) -> None:
    response = venture_app.submit("  Add CSV export  ")

    assert response.status_code == 201, response.text
    body = response.json()
    change = body["change_request"]
    assert (change["number"], change["status"], change["text"]) == (1, "drafting", "Add CSV export")
    assert change["requested_by"] == "ana"
    assert body["run"]["status"] == "queued"
    assert venture_app.stage() == "in_progress"
    assert venture_app.run_count() == 1
    assert len(venture_app.changes()) == 1


def test_submit_refused_until_staging_approved(
    client: TestClient, session_factory: SessionFactory
) -> None:
    venture_id = create(client)["id"]
    for kind in ("research", "prd", "architecture"):
        force_status(session_factory, venture_id, kind, "approved")

    response = client.post(
        f"/ventures/{venture_id}/change-requests", json={"text": "x", "requested_by": "ana"}
    )

    error = error_of(response, 409, "stage.prerequisite_not_approved")
    assert error["details"]["blocking"] == ["sdlc_run", "staging"]
    assert client.get(f"/ventures/{venture_id}/change-requests").json() == []


@pytest.mark.parametrize(
    ("length", "accepted"), [(0, False), (1, True), (4000, True), (4001, False)]
)
def test_submit_rejects_empty_or_oversized_text(
    venture_app: App, length: int, accepted: bool
) -> None:
    response = venture_app.submit("x" * length)

    if accepted:
        assert response.status_code == 201, response.text
    else:
        error_of(response, 422, "request.invalid")
        assert venture_app.changes() == []


@pytest.mark.parametrize("racing", [False, True])
def test_only_one_active_change_per_venture(
    venture_app: App, monkeypatch: pytest.MonkeyPatch, racing: bool
) -> None:
    venture_app.submitted()
    if racing:
        # Both submits passed the check before either wrote: only the index can tell.
        monkeypatch.setattr(change_request, "active_change", lambda *args, **kwargs: None)

    response = venture_app.submit("Another")

    error_of(response, 409, "change_request.already_active")
    assert [item["number"] for item in venture_app.changes()] == [1]
    assert venture_app.run_count() == 1


def test_change_number_limit_is_refused(venture_app: App) -> None:
    with venture_app.session_factory.begin() as session:
        session.add(
            ChangeRequest(
                venture_id=uuid.UUID(venture_app.venture_id),
                number=999,
                text="Last",
                status=ChangeRequestStatus.LIVE,
                requested_by="ana",
            )
        )

    error_of(venture_app.submit(), 409, "change_request.limit_reached")

    assert [item["number"] for item in venture_app.changes()] == [999]
    assert venture_app.run_count() == 0


# The brief


def test_brief_run_uses_stored_context_and_awaits_approval(venture_app: App) -> None:
    run_id = venture_app.briefed()

    [request] = venture_app.prompts
    assert request["model"] == venture_app.settings.prd_model
    data = json.loads(request["messages"][1]["content"])
    [first] = venture_app.executions()
    assert data["change_request"] == "Add CSV export"
    assert "A tool for teams" in data["prd"]
    assert data["architecture"]
    assert data["repositories"] == [first.service_repo, first.sprint_repo]
    assert data["pull_requests"] == first.pr_urls != []
    assert first.linear_issues is not None
    assert data["linear_issues"] == first.linear_issues
    assert venture_app.stored(run_id) == {"change_brief": BRIEF}
    assert load_run(venture_app.session_factory, run_id).cost_usd == pytest.approx(0.25)
    assert venture_app.stage() == "awaiting_approval"
    assert venture_app.status() == ChangeRequestStatus.DRAFTING


def test_brief_context_comes_from_latest_completed_delivery(venture_app: App) -> None:
    venture_app.briefed()
    venture_app.runner.on_spawn = lambda spawn: write_result(spawn, is_error=True)
    failed = venture_app.drive(venture_app.approve())
    assert failed.status == RunStatus.FAILED
    assert len(venture_app.executions()) == 2

    venture_app.drive(venture_app.submitted())

    data = json.loads(venture_app.prompts[-1]["messages"][1]["content"])
    assert data["pull_requests"] == venture_app.executions()[0].pr_urls != []


def test_brief_run_without_api_key_fails_cleanly(venture_app: App) -> None:
    venture_app.settings = venture_app.settings.model_copy(update={"openrouter_api_key": None})

    run = venture_app.drive(venture_app.submitted())

    assert (run.status, run.error_code) == (RunStatus.FAILED, "change_request.not_configured")
    assert venture_app.prompts == []
    assert venture_app.status() == ChangeRequestStatus.FAILED
    venture_app.restart()
    assert venture_app.status() == ChangeRequestStatus.DRAFTING


@pytest.mark.parametrize("criteria", [None, [], ["  "]])
def test_invalid_brief_output_is_rejected_and_restartable(
    venture_app: App, criteria: list[str] | None
) -> None:
    if criteria is None:
        del venture_app.brief["acceptance_criteria"]
    else:
        venture_app.brief["acceptance_criteria"] = criteria

    run = venture_app.drive(venture_app.submitted())

    assert (run.status, run.error_code) == (RunStatus.FAILED, "change_request.invalid_brief")
    change = venture_app.change()
    assert (change.status, change.error_code) == (
        ChangeRequestStatus.FAILED,
        "change_request.invalid_brief",
    )
    assert change.ended_at is not None
    venture_app.brief = dict(BRIEF)

    again = venture_app.drive(venture_app.restart())

    assert again.status == RunStatus.SUCCEEDED, again.error_code
    change = venture_app.change()
    assert (change.number, change.status) == (1, ChangeRequestStatus.DRAFTING)
    assert (change.ended_at, change.error_code) == (None, None)
    assert venture_app.stage() == "awaiting_approval"


@pytest.mark.parametrize("ended", ["cancelled", "failed"])
def test_run_without_active_change_fails(venture_app: App, ended: str) -> None:
    venture_app.submitted()
    venture_app.cancel()
    with venture_app.session_factory.begin() as session:
        session.execute(update(ChangeRequest).values(status=ChangeRequestStatus(ended)))
    force_status(venture_app.session_factory, venture_app.venture_id, "change_request", "pending")
    response = start(venture_app.client, venture_app.venture_id, "change_request")
    run_id = uuid.UUID(response.json()["id"])
    if ended == "failed":
        # A restart revives a failed change, so put it back before the worker claims the run.
        with venture_app.session_factory.begin() as session:
            session.execute(update(ChangeRequest).values(status=ChangeRequestStatus.FAILED))
    calls = len(venture_app.runner.calls)

    run = venture_app.drive(run_id)

    assert (run.status, run.error_code) == (RunStatus.FAILED, "change_request.none_active")
    assert (venture_app.prompts, len(venture_app.runner.calls)) == ([], calls)
    assert venture_app.status() == ChangeRequestStatus(ended)


# Approval


@pytest.mark.parametrize("brief", ["none", "older_run"])
def test_approve_requires_brief_from_latest_run(venture_app: App, brief: str) -> None:
    if brief == "older_run":
        venture_app.briefed()
        decide(venture_app.client, venture_app.venture_id, "change_request", "reject")
        venture_app.restart()
    else:
        venture_app.submitted()
    force_status(
        venture_app.session_factory,
        venture_app.venture_id,
        "change_request",
        "awaiting_approval",
    )
    runs = venture_app.run_count()

    response = decide(venture_app.client, venture_app.venture_id, "change_request", "approve")

    error_of(response, 409, "change_request.brief_missing")
    assert venture_app.run_count() == runs
    assert venture_app.status() == ChangeRequestStatus.DRAFTING


def test_brief_approval_queues_exactly_one_implementation_run(venture_app: App) -> None:
    venture_app.briefed()

    venture_app.approve()
    replay = decide(venture_app.client, venture_app.venture_id, "change_request", "approve")

    error_of(replay, 409, "stage.not_awaiting_approval")
    assert venture_app.run_count() == 2
    assert venture_app.status() == ChangeRequestStatus.APPROVED
    assert venture_app.stage() == "in_progress"


def test_brief_approval_is_atomic(venture_app: App, monkeypatch: pytest.MonkeyPatch) -> None:
    venture_app.briefed()

    def refuse(*args: Any) -> None:
        raise RuntimeError("queue down")

    with monkeypatch.context() as patched:
        patched.setattr(change_request, "start_run", refuse)
        response = decide(venture_app.client, venture_app.venture_id, "change_request", "approve")

    assert response.status_code == 500
    assert venture_app.stage() == "awaiting_approval"
    assert venture_app.status() == ChangeRequestStatus.DRAFTING
    approvals = f"/ventures/{venture_app.venture_id}/stages/change_request/approvals"
    assert venture_app.client.get(approvals).json() == []
    venture_app.approve()
    assert venture_app.status() == ChangeRequestStatus.APPROVED


def test_rejected_brief_can_be_redrafted(venture_app: App) -> None:
    venture_app.briefed()
    spawns = len(venture_app.runner.spawns)

    response = decide(venture_app.client, venture_app.venture_id, "change_request", "reject")

    assert response.status_code == 200, response.text
    assert venture_app.status() == ChangeRequestStatus.DRAFTING
    venture_app.brief["title"] = "Export to CSV, again"
    run_id = venture_app.restart()
    assert venture_app.drive(run_id).status == RunStatus.SUCCEEDED
    assert venture_app.stored(run_id)["change_brief"]["title"] == "Export to CSV, again"
    assert venture_app.stage() == "awaiting_approval"
    assert len(venture_app.runner.spawns) == spawns


# Delivery


def test_redeploy_uses_change_pr_and_goes_live(venture_app: App) -> None:
    venture_app.briefed()
    run_id = venture_app.approve()

    run = venture_app.drive(run_id)

    assert run.status == RunStatus.SUCCEEDED, run.error_code
    change = venture_app.change()
    assert change.status == ChangeRequestStatus.LIVE
    assert change.live_at is not None and change.ended_at == change.live_at
    assert venture_app.stage() == "approved"
    [deployment] = venture_app.deployments()
    assert (deployment.run_id, deployment.pr_url, deployment.head_sha) == (
        run_id,
        venture_app.pr_url,
        SHA,
    )
    stored = venture_app.stored(run_id)
    assert set(stored) == {"staging_url", "smoke_test", "change_report"}
    assert stored["staging_url"]["pr_url"] == venture_app.pr_url
    assert stored["change_report"]["pr_url"] == venture_app.pr_url
    assert venture_app.changes()[0]["pr_urls"] == [venture_app.pr_url]


@pytest.mark.parametrize("crash", ["during_sdlc", "before_deploying"])
def test_pending_polls_and_crash_resume_do_not_repeat_work(
    venture_app: App, monkeypatch: pytest.MonkeyPatch, crash: str
) -> None:
    venture_app.briefed()
    run_id = venture_app.approve()
    spawns = len(venture_app.runner.spawns)
    if crash == "during_sdlc":
        venture_app.drive(run_id, lambda: len(venture_app.runner.spawns) == spawns + 1)
        claim_and_crash(
            venture_app.session_factory,
            venture_app.settings,
            datetime.now(UTC) + timedelta(hours=1),
        )
    else:
        move = change_request._move

        def die(*args: Any) -> None:
            if args[-1] == ChangeRequestStatus.DEPLOYING:
                raise Crash
            move(*args)

        with monkeypatch.context() as patched:
            patched.setattr(change_request, "_move", die)
            with pytest.raises(Crash):
                venture_app.drive(run_id)
        assert venture_app.status() == ChangeRequestStatus.IMPLEMENTING
    # The dead worker's lease runs out.
    with venture_app.session_factory.begin() as session:
        session.execute(
            update(Run).where(Run.id == run_id).values(lease_expires_at=datetime.now(UTC))
        )

    run = venture_app.drive(run_id)

    assert run.status == RunStatus.SUCCEEDED, run.error_code
    assert len(venture_app.executions()) == 2
    assert venture_app.executions()[1].pr_urls == [venture_app.pr_url]
    phases = [spawn.phase for spawn in venture_app.runner.spawns[spawns:]]
    assert phases == ["planning", "linking", "reviewing"]
    assert len(venture_app.runner.builds) == 1


@pytest.mark.parametrize(
    "at", ["drafting", "awaiting_approval", "approved", "implementing", "deploying"]
)
def test_cancel_change_at_each_status(
    venture_app: App, monkeypatch: pytest.MonkeyPatch, at: str
) -> None:
    checked: list[uuid.UUID | None] = []
    stopped: list[bool] = []

    def check(*args: Any) -> None:
        checked.append(args[-1])

    def stop(*args: Any) -> bool:
        stopped.append(True)
        return True

    monkeypatch.setattr(workflow, "check_for_merge", check)
    monkeypatch.setattr(workflow, "stop_staging", stop)
    if at == "drafting":
        venture_app.submitted()
    else:
        venture_app.briefed()
    if at in ("approved", "implementing", "deploying"):
        run_id = venture_app.approve()
        if at != "approved":
            venture_app.drive(run_id, lambda: venture_app.status() == ChangeRequestStatus(at))
    change_id = venture_app.change().id
    spawns = len(venture_app.runner.spawns)

    venture_app.cancel()

    change = venture_app.change()
    assert (change.status, change.live_at) == (ChangeRequestStatus.CANCELLED, None)
    assert change.ended_at is not None
    assert venture_app.stage() == "cancelled"
    assert checked == ([change_id] if at == "implementing" else [])
    assert stopped == ([True] if at == "deploying" else [])
    venture_app.step()
    assert len(venture_app.runner.spawns) == spawns
    assert venture_app.submit("Next").status_code == 201


def test_late_worker_result_does_not_revive_cancelled_change(
    venture_app: App, monkeypatch: pytest.MonkeyPatch
) -> None:
    venture_app.briefed()
    run_id = venture_app.approve()

    def finish_then_cancel(*args: Any) -> Any:
        drafts = staging.run_staging(*args)
        venture_app.cancel()
        return drafts

    monkeypatch.setattr(change_request, "run_staging", finish_then_cancel)

    run = venture_app.drive(run_id)

    assert run.status == RunStatus.CANCELLED
    change = venture_app.change()
    assert (change.status, change.live_at) == (ChangeRequestStatus.CANCELLED, None)
    assert venture_app.stage() == "cancelled"
    assert venture_app.stored(run_id) == {}


@pytest.mark.parametrize("at", ["drafting", "implementing", "deploying"])
def test_exhausted_retries_leave_a_way_out(
    venture_app: App, monkeypatch: pytest.MonkeyPatch, at: str
) -> None:
    def break_down(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("broken")

    if at == "drafting":
        run_id = venture_app.submitted()
        venture_app.model_status = 503
    else:
        venture_app.briefed()
        run_id = venture_app.approve()
        target = sdlc._Flow if at == "implementing" else staging._Flow
        monkeypatch.setattr(target, "step", break_down)

    run = venture_app.drive(run_id)

    assert (run.status, run.attempt) == (RunStatus.FAILED, 3)
    change = venture_app.change()
    assert (change.status, change.error_code) == (ChangeRequestStatus.FAILED, run.error_code)
    assert venture_app.stage() == "failed"
    venture_app.restart()
    assert venture_app.status() in (ChangeRequestStatus.APPROVED, ChangeRequestStatus(at))
    venture_app.cancel()
    assert venture_app.status() == ChangeRequestStatus.CANCELLED
    assert venture_app.submit("Next").status_code == 201


def test_failed_redeploy_retries_on_same_execution(venture_app: App) -> None:
    venture_app.briefed()
    venture_app.smoke_status = 500
    venture_app.settings = venture_app.settings.model_copy(
        update={"staging_smoke_timeout_seconds": 0.000001}
    )

    run = venture_app.drive(venture_app.approve())

    assert (run.status, run.error_code) == (RunStatus.FAILED, "staging.smoke_failed")
    assert venture_app.status() == ChangeRequestStatus.FAILED
    spawns, executions = len(venture_app.runner.spawns), venture_app.executions()
    venture_app.smoke_status = 200
    retry = venture_app.restart()
    assert venture_app.status() == ChangeRequestStatus.DEPLOYING

    again = venture_app.drive(retry)

    assert again.status == RunStatus.SUCCEEDED, again.error_code
    assert venture_app.status() == ChangeRequestStatus.LIVE
    assert [item.run_id for item in venture_app.deployments()] == [run.id, retry]
    assert len(venture_app.runner.spawns) == spawns
    assert [item.id for item in venture_app.executions()] == [item.id for item in executions]


def test_second_change_builds_on_first(venture_app: App) -> None:
    venture_app.delivered_change()
    first_pr = venture_app.pr_url
    # The first delivery's pull request is closed, so only change 1 can be the base.
    venture_app.runner.prs[venture_app.executions()[0].pr_urls[0]] = {"state": "CLOSED"}
    assert venture_app.stage() == "approved"

    venture_app.delivered_change()

    change = venture_app.change()
    assert (change.number, change.status) == (2, ChangeRequestStatus.LIVE)
    assert (change.base_branch, change.stacked) == ("feature/change-1", True)
    data = json.loads(venture_app.prompts[-1]["messages"][1]["content"])
    assert data["pull_requests"] == [first_pr]


def test_change_report_states_regression_evidence_precisely(venture_app: App) -> None:
    venture_app.briefed()
    run_id = venture_app.approve()
    venture_app.drive(run_id)

    report = venture_app.stored(run_id)["change_report"]

    smoke = report["regression"]["smoke_test"]
    assert (smoke["request"], smoke["ok"], smoke["status_code"]) == ("GET /", True, 200)
    build = report["regression"]["docker_build"]
    assert (build["status"], build["commit"]) == ("succeeded", SHA)
    assert "was not checked" in build["meaning"]
    assert report["regression"]["not_verified"].startswith("No tests ran outside the Docker build")
    assert (report["base_branch"], report["stacked"]) == ("feature/first", True)


# Metrics


def test_metrics_after_full_cycle(venture_app: App) -> None:
    run_id = venture_app.submitted()
    venture_app.model_status = 503
    venture_app.step()
    venture_app.model_status = 200
    assert venture_app.drive(run_id).status == RunStatus.SUCCEEDED
    implementation = venture_app.approve()
    assert venture_app.drive(implementation).status == RunStatus.SUCCEEDED

    [item] = venture_app.changes()

    change = venture_app.change()
    assert change.live_at is not None
    metrics = item["metrics"]
    assert metrics["cycle_time_seconds"] == pytest.approx(
        (change.live_at - change.created_at).total_seconds()
    )
    # The brief, and the sessions: planning, linking and one review.
    assert metrics["cost_usd"] == pytest.approx(0.25 + 1.0 + 0.5 + 0.5)
    assert metrics["cost_complete"] is True
    assert (metrics["approvals"], metrics["failures"]) == (1, 1)
    assert venture_app.stored(implementation)["change_report"]["metrics"] == metrics


def test_metrics_do_not_leak_between_changes(venture_app: App) -> None:
    venture_app.delivered_change()
    [before] = venture_app.changes()
    venture_app.model_cost = 7.0

    venture_app.delivered_change()

    second, first = venture_app.changes()
    assert first["metrics"] == before["metrics"]
    assert second["metrics"]["cost_usd"] == pytest.approx(7.0 + 2.0)
    assert second["metrics"]["approvals"] == 1


def test_unknown_metrics_are_never_zero(venture_app: App) -> None:
    run_id = venture_app.submitted()

    [queued] = venture_app.changes()
    assert queued["metrics"] == {
        "cycle_time_seconds": None,
        "cost_usd": None,
        "cost_complete": False,
        "approvals": 0,
        "failures": 0,
    }

    venture_app.model_cost = None
    venture_app.drive(run_id)
    [unpriced] = venture_app.changes()
    assert unpriced["metrics"]["cost_usd"] is None

    assert venture_app.drive(venture_app.approve()).status == RunStatus.SUCCEEDED
    [live] = venture_app.changes()
    # The sessions are known and the brief is not: a partial sum, marked as such.
    assert live["metrics"]["cost_usd"] == pytest.approx(2.0)
    assert live["metrics"]["cost_complete"] is False


def test_failed_and_cancelled_changes_keep_metrics(venture_app: App) -> None:
    venture_app.brief["acceptance_criteria"] = []
    venture_app.drive(venture_app.submitted())
    venture_app.brief = dict(BRIEF)
    venture_app.briefed()
    venture_app.cancel()

    cancelled, failed = venture_app.changes()

    assert (failed["status"], failed["error_code"]) == ("failed", "change_request.invalid_brief")
    assert (cancelled["status"], cancelled["error_code"]) == ("cancelled", None)
    for item, failures in ((failed, 1), (cancelled, 0)):
        assert item["ended_at"] is not None
        assert item["metrics"]["cycle_time_seconds"] is None
        assert item["metrics"]["cost_usd"] == pytest.approx(0.25)
        assert item["metrics"]["failures"] == failures


def test_worker_cleans_up_change_run_processes(venture_app: App, terminated: list[int]) -> None:
    venture_app.briefed()
    run_id = venture_app.approve()
    spawns = len(venture_app.runner.spawns)
    venture_app.runner.on_spawn = lambda spawn: None
    venture_app.drive(run_id, lambda: len(venture_app.runner.spawns) == spawns + 1)
    with venture_app.session_factory.begin() as session:
        session.execute(
            update(Run)
            .where(Run.id == run_id)
            .values(status=RunStatus.RUNNING, attempt=3, lease_expires_at=datetime.now(UTC))
        )
    lock = venture_app.lock_session(LOCK_NAME)

    with lock.open("a") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        venture_app.step()

    assert terminated
    run = load_run(venture_app.session_factory, run_id)
    assert (run.status, run.error_code) == (RunStatus.FAILED, "run.lease_expired")
    assert venture_app.status() == ChangeRequestStatus.FAILED
