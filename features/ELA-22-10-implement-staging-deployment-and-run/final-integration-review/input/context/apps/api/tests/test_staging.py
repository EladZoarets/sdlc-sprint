import fcntl
import json
import subprocess
import uuid
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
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
from test_ventures_api import create, statuses
from test_worker import artifacts, claim_and_crash, load_run
from test_workflow_api import cancel, force_status, stage_row, start

from agent_workspace_api import staging
from agent_workspace_api.models import (
    Run,
    RunStatus,
    SdlcExecution,
    SdlcPhase,
    StageKind,
    StagingDeployment,
    StagingPhase,
)
from agent_workspace_api.research import make_executor
from agent_workspace_api.routes import workflow
from agent_workspace_api.sdlc_runtime import LockHeldError, is_alive
from agent_workspace_api.settings import Settings
from agent_workspace_api.worker import process_next_job, stub_executor

SessionFactory = sessionmaker[Session]

REPO = "acme/idea"
PR = f"https://github.com/{REPO}/pull/1"
SECOND_PR = f"https://github.com/{REPO}/pull/2"
SPRINT_PR = f"https://github.com/{REPO}-sprint/pull/1"
SHA = "a" * 40
NEW_SHA = "b" * 40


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

    monkeypatch.setattr(staging, "terminate", terminate)
    return groups


@dataclass
class Spawn:
    argv: list[str]
    cwd: Path
    env: dict[str, str]
    log_path: Path
    lock_path: Path


class FakeRunner:
    """Docker, gh and git. No process is ever started."""

    def __init__(self) -> None:
        self.calls: list[list[str]] = []
        self.envs: list[Mapping[str, str] | None] = []
        self.spawns: list[Spawn] = []
        self.prs: dict[str, tuple[str, str]] = {PR: ("OPEN", SHA)}
        self.broken: set[str] = set()
        self.dockerfile = True
        self.image_built = True
        self.ports: Any = {"8080/tcp": {}}
        self.address = "127.0.0.1:49200"
        self.running = "true"
        self.head: str | None = None
        self.checked_out = ""

    def docker(self, *words: str) -> list[list[str]]:
        return [
            call
            for call in self.calls
            if Path(call[0]).name == "docker" and call[1 : 1 + len(words)] == list(words)
        ]

    def run(
        self, argv: Sequence[str], cwd: Path, env: Mapping[str, str] | None, timeout: float
    ) -> subprocess.CompletedProcess[str]:
        call = list(argv)
        self.calls.append(call)
        self.envs.append(env)
        code, out = self.respond(Path(call[0]).name, call[1:])
        return subprocess.CompletedProcess(call, code, out, "")

    def respond(self, program: str, words: list[str]) -> tuple[int, str]:
        line = f"{program} {' '.join(words)}"
        if any(line.startswith(prefix) for prefix in self.broken):
            return 1, ""
        if program == "gh" and words[:2] == ["pr", "view"]:
            state, sha = self.prs[words[2]]
            return 0, json.dumps({"state": state, "headRefOid": sha})
        if program == "gh" and words[:2] == ["repo", "clone"]:
            source = Path(words[3])
            source.mkdir(parents=True)
            if self.dockerfile:
                (source / "Dockerfile").write_text("FROM scratch\n")
        if program == "git" and "checkout" in words:
            self.checked_out = words[-1]
        if program == "git" and "rev-parse" in words:
            return 0, f"{self.head or self.checked_out}\n"
        if program == "docker" and words[:2] == ["image", "inspect"]:
            return int(not self.image_built), json.dumps(self.ports)
        if program == "docker" and words[0] == "inspect":
            return 0, f"{self.running}\n"
        if program == "docker" and words[0] == "port":
            return 0, f"{self.address}\n"
        return 0, ""

    def spawn_detached(
        self,
        argv: Sequence[str],
        cwd: Path,
        env: Mapping[str, str],
        log_path: Path,
        lock_path: Path,
    ) -> int:
        if is_alive(lock_path):
            raise LockHeldError(f"{lock_path} is locked")
        self.spawns.append(Spawn(list(argv), cwd, dict(env), log_path, lock_path))
        group = 5000 + len(self.spawns)
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        lock_path.write_text(str(group))
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.touch()
        return group


@dataclass
class Deployment:
    """A venture with a queued staging run, and the worker steps that drive it."""

    client: TestClient
    session_factory: SessionFactory
    settings: Settings
    venture_id: str
    run_id: uuid.UUID
    runner: FakeRunner = field(default_factory=FakeRunner)
    status: int | Exception = 200
    requests: list[str] = field(default_factory=list)

    def respond(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(str(request.url))
        if isinstance(self.status, Exception):
            raise self.status
        return httpx.Response(self.status, headers={"location": "http://127.0.0.1:1/other"})

    @property
    def directory(self) -> Path:
        return self.settings.staging_workspace_dir.resolve() / self.venture_id

    def step(self) -> None:
        executor = make_executor(
            self.settings,
            self.session_factory,
            httpx.MockTransport(self.respond),
            runner=self.runner,
        )
        later = datetime.now(UTC) + timedelta(hours=1)
        assert process_next_job(self.session_factory, executor, self.settings, later)

    def run(self) -> Run:
        return load_run(self.session_factory, self.run_id)

    def row(self) -> StagingDeployment:
        with self.session_factory() as session:
            return session.scalars(
                select(StagingDeployment).where(StagingDeployment.run_id == self.run_id)
            ).one()

    def rows(self) -> list[StagingDeployment]:
        with self.session_factory() as session:
            query = select(StagingDeployment).order_by(StagingDeployment.created_at)
            return list(session.scalars(query))

    def drive(self, until: Callable[[], bool] | None = None) -> Run:
        for _ in range(12):
            if until is not None and until():
                return self.run()
            self.step()
            if self.run().status != RunStatus.QUEUED:
                return self.run()
        raise AssertionError("the run did not finish")

    def reach(self, phase: StagingPhase) -> None:
        def reached() -> bool:
            rows = [row for row in self.rows() if row.run_id == self.run_id]
            return bool(rows) and rows[0].phase == phase

        self.drive(reached)

    def build_launched(self) -> None:
        self.drive(lambda: len(self.runner.spawns) == 1)

    def age(self, **values: Any) -> None:
        with self.session_factory.begin() as session:
            session.execute(update(StagingDeployment).values(**values))

    def age_smoke(self) -> None:
        long_ago = datetime.now(UTC) - timedelta(days=1)
        self.age(smoke={"started_at": long_ago.isoformat()})

    def retry(self) -> None:
        response = start(self.client, self.venture_id, "staging")
        assert response.status_code == 202, response.text
        self.run_id = uuid.UUID(response.json()["id"])

    def configure(self, **values: Any) -> None:
        self.settings = self.settings.model_copy(update=values)

    def stored(self) -> dict[str, tuple[str | None, dict[str, Any]]]:
        """The artifacts of the current run: kind to uri and content."""
        return {
            item.kind: (item.uri, json.loads(item.content or "{}"))
            for item in artifacts(self.session_factory)
            if item.run_id == self.run_id
        }

    def outcome(self) -> tuple[RunStatus, str | None]:
        run = self.run()
        return run.status, run.error_code


@contextmanager
def held_lock(deployment: Deployment) -> Iterator[None]:
    deployment.directory.mkdir(parents=True, exist_ok=True)
    with (deployment.directory / "execution.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


@pytest.fixture
def settings(database_url: SecretStr, tmp_path: Path) -> Settings:
    return Settings(
        database_url=database_url,
        worker_enabled=False,
        staging_enabled=True,
        staging_docker_path="/stub/bin/docker",
        staging_workspace_dir=tmp_path / "staging",
        sdlc_workspace_dir=tmp_path / "ventures",
        sdlc_gh_path="/stub/gh",
    )


def sdlc_done(
    client: TestClient, session_factory: SessionFactory, pr_urls: list[str] | None
) -> str:
    venture_id: str = create(client)["id"]
    for kind in ("research", "prd", "architecture", "sdlc_run"):
        force_status(session_factory, venture_id, kind, "approved")
    if pr_urls is not None:
        with session_factory.begin() as session:
            session.add(
                SdlcExecution(
                    venture_id=uuid.UUID(venture_id),
                    stage_id=stage_row(session, venture_id, "sdlc_run").id,
                    feature_id="VW-1",
                    service_repo=REPO,
                    sprint_repo=f"{REPO}-sprint",
                    workspace_dir="/stub/workspace",
                    phase=SdlcPhase.COMPLETED,
                    pr_urls=pr_urls,
                    base_shas={},
                    plugin_state={},
                )
            )
    return venture_id


def queued(
    client: TestClient,
    session_factory: SessionFactory,
    settings: Settings,
    pr_urls: list[str] | None,
) -> Deployment:
    venture_id = sdlc_done(client, session_factory, pr_urls)
    response = start(client, venture_id, "staging")
    assert response.status_code == 202, response.text
    run_id = uuid.UUID(response.json()["id"])
    return Deployment(client, session_factory, settings, venture_id, run_id)


@pytest.fixture
def deployment(
    client: TestClient, session_factory: SessionFactory, settings: Settings
) -> Deployment:
    return queued(client, session_factory, settings, [SPRINT_PR, PR])


def assert_nothing_was_done(deployment: Deployment, code: str) -> None:
    assert deployment.outcome() == (RunStatus.FAILED, code)
    assert (deployment.runner.calls, deployment.runner.spawns) == ([], [])
    assert deployment.stored() == {}
    assert deployment.rows() == []


def test_staging_disabled_by_default_refuses_without_commands(deployment: Deployment) -> None:
    default = Settings.model_fields["staging_enabled"].default
    assert default is False
    deployment.configure(staging_enabled=default)

    deployment.step()

    assert_nothing_was_done(deployment, "staging.disabled")


@pytest.mark.parametrize(
    "change", ["no_docker", "empty_docker", "no_gh", "root_in_workspace", "daemon_down"]
)
def test_unconfigured_or_unavailable_docker_fails_safely(
    deployment: Deployment, change: str
) -> None:
    inside = deployment.settings.sdlc_workspace_dir / "staging"
    changes: dict[str, dict[str, Any]] = {
        "no_docker": {"staging_docker_path": None},
        "empty_docker": {"staging_docker_path": ""},
        "no_gh": {"sdlc_gh_path": None},
        "root_in_workspace": {"staging_workspace_dir": inside},
    }
    if change == "daemon_down":
        deployment.runner.broken.add("docker version")
    else:
        deployment.configure(**changes[change])

    deployment.step()

    if change != "daemon_down":
        assert_nothing_was_done(deployment, "staging.not_configured")
        return
    assert deployment.outcome() == (RunStatus.FAILED, "staging.docker_unavailable")
    assert [call[1] for call in deployment.runner.calls] == ["version"]
    assert deployment.runner.spawns == []


@pytest.mark.parametrize(
    ("pr_urls", "prs", "code"),
    [
        (None, {}, "staging.no_sdlc_execution"),
        ([SPRINT_PR], {}, "staging.no_pull_request"),
        ([PR], {PR: ("CLOSED", SHA)}, "staging.no_pull_request"),
        (
            [PR, SECOND_PR],
            {PR: ("OPEN", SHA), SECOND_PR: ("OPEN", SHA)},
            "staging.multiple_pull_requests",
        ),
        ([SPRINT_PR, PR, SECOND_PR], {PR: ("OPEN", SHA), SECOND_PR: ("MERGED", SHA)}, None),
    ],
)
def test_resolve_requires_one_open_product_pr(
    client: TestClient,
    session_factory: SessionFactory,
    settings: Settings,
    pr_urls: list[str] | None,
    prs: dict[str, tuple[str, str]],
    code: str | None,
) -> None:
    item = queued(client, session_factory, settings, pr_urls)
    item.runner.prs = prs

    item.step()

    viewed = [call[3] for call in item.runner.calls if call[1:3] == ["pr", "view"]]
    assert SPRINT_PR not in viewed
    if code is None:
        assert (item.row().pr_url, item.row().phase) == (PR, StagingPhase.BUILDING)
    else:
        assert item.outcome() == (RunStatus.FAILED, code)
        assert item.stored() == {}
        assert not [call for call in item.runner.calls if "clone" in call]


@pytest.mark.parametrize("head", [None, NEW_SHA])
def test_clone_is_pinned_outside_session_workspace(
    deployment: Deployment, head: str | None
) -> None:
    deployment.runner.head = head

    deployment.step()

    source = deployment.directory / str(deployment.run_id) / "src"
    assert not source.is_relative_to(deployment.settings.sdlc_workspace_dir.resolve())
    calls = deployment.runner.calls
    assert ["/stub/gh", "repo", "clone", REPO, str(source), "--", "--no-checkout"] in calls
    checkout = ["git", "-c", "core.hooksPath=/dev/null", "-C", str(source)]
    assert [*checkout, "checkout", "--detach", SHA] in calls
    if head is None:
        assert deployment.row().head_sha == SHA
    else:
        assert deployment.outcome() == (RunStatus.FAILED, "staging.sha_mismatch")
        assert deployment.runner.spawns == []


def test_missing_dockerfile_fails(deployment: Deployment) -> None:
    deployment.runner.dockerfile = False

    deployment.step()

    assert deployment.outcome() == (RunStatus.FAILED, "staging.no_dockerfile")
    assert deployment.runner.spawns == []
    assert deployment.stored()["smoke_test"][1]["ok"] is False


def test_build_argv_grants_no_extra_privileges() -> None:
    argv = staging.build_argv("/stub/docker", Path("/src"), "image:1", {"label": "v"})

    assert argv[:2] == ["/stub/docker", "build"] and argv[-1] == "/src"
    assert argv[argv.index("--tag") + 1] == "image:1"
    flags = {token.split("=")[0] for token in argv}
    assert not flags & {"--build-arg", "--secret", "--ssh", "--allow", "--network"}


def app_argv() -> list[str]:
    return staging.run_app_argv(
        "/stub/docker",
        name="aws-v-app",
        network="aws-v-net",
        image="image:1",
        venture_id="v",
        memory="512m",
        cpus=1.0,
        pids_limit=256,
    )


def option(argv: list[str], flag: str) -> str:
    return argv[argv.index(flag) + 1]


def test_app_container_argv_enforces_isolation_flags() -> None:
    argv = app_argv()

    assert argv[:3] == ["/stub/docker", "run", "-d"] and argv[-1] == "image:1"
    expected = {
        "--name": "aws-v-app",
        "--label": "agent-workspace.staging=v",
        "--network": "aws-v-net",
        "--user": "10001:10001",
        "--cap-drop": "ALL",
        "--security-opt": "no-new-privileges",
        "--memory": "512m",
        "--memory-swap": "512m",
        "--cpus": "1.0",
        "--pids-limit": "256",
        "--restart": "no",
        "--log-opt": "max-size=10m",
    }
    assert {flag: option(argv, flag) for flag in expected} == expected


def test_app_container_argv_has_no_host_access() -> None:
    argv = app_argv()

    forbidden = {
        "-v",
        "--volume",
        "--mount",
        "-e",
        "--env",
        "--env-file",
        "--privileged",
        "-p",
        "--publish",
        "-P",
        "--publish-all",
        "--cap-add",
        "--device",
    }
    assert not forbidden & {token.split("=")[0] for token in argv}
    assert "host" not in argv and "--network=host" not in argv
    assert not [token for token in argv if "docker.sock" in token]


def test_relay_publishes_loopback_only_and_is_hardened(deployment: Deployment) -> None:
    image = Settings.model_fields["staging_proxy_image"].default
    assert ":" in image and not image.endswith(":latest")

    argv = staging.run_relay_argv(
        "/stub/docker", name="aws-v-relay", image=image, app="aws-v-app", port=3000, venture_id="v"
    )

    assert argv.count("-p") == 1 and option(argv, "-p") == "127.0.0.1::8080"
    assert "--publish" not in argv and "--read-only" in argv
    assert (option(argv, "--cap-drop"), option(argv, "--user")) == ("ALL", "65534")
    assert (option(argv, "--memory"), option(argv, "--pids-limit")) == ("64m", "64")
    assert option(argv, "--network") == "bridge"
    assert argv[argv.index(image) - 2 :] == [
        "--entrypoint",
        "socat",
        image,
        "TCP-LISTEN:8080,fork,reuseaddr",
        "TCP:aws-v-app:3000",
    ]


def test_network_is_internal_and_relay_attached(deployment: Deployment) -> None:
    deployment.reach(StagingPhase.SMOKE_TESTING)

    row = deployment.row()
    docker = deployment.runner.docker
    [created] = docker("network", "create")
    assert "--internal" in created and created[-1] == row.network
    app, relay = docker("run")
    assert (option(app, "--name"), option(relay, "--name")) == (
        row.app_container,
        row.relay_container,
    )
    [connected] = docker("network", "connect")
    assert connected[-2:] == [row.network, row.relay_container]
    order = [deployment.runner.calls.index(call) for call in (created, app, relay, connected)]
    assert order == sorted(order)
    assert (row.host_port, row.staging_url) == (49200, "http://127.0.0.1:49200/")


def test_subprocess_env_is_path_and_home_only(
    deployment: Deployment, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ("DATABASE_URL", "OPENROUTER_API_KEY", "GH_TOKEN", "DOCKER_HOST"):
        monkeypatch.setenv(name, "secret")

    assert deployment.drive().status == RunStatus.SUCCEEDED

    environments = [*deployment.runner.envs, *(spawn.env for spawn in deployment.runner.spawns)]
    assert environments and all(env is not None for env in environments)
    assert {frozenset(env or {}) for env in environments} == {frozenset({"PATH", "HOME"})}
    assert "secret" not in str(environments)


def test_build_stays_pending_while_alive_without_exhausting_run(deployment: Deployment) -> None:
    deployment.build_launched()

    with held_lock(deployment):
        for _ in range(deployment.settings.run_max_attempts + 2):
            deployment.step()

    assert len(deployment.runner.spawns) == 1
    run = deployment.run()
    assert (run.status, run.attempt, run.error_code) == (RunStatus.QUEUED, 1, None)
    [spawn] = deployment.runner.spawns
    assert spawn.lock_path == deployment.directory / "execution.lock"
    assert spawn.log_path == deployment.directory / str(deployment.run_id) / "staging.log"


@pytest.mark.parametrize(
    ("change", "code"), [("timeout", "staging.build_timeout"), ("attempts", "run.lease_expired")]
)
def test_build_timeout_and_exhaustion_terminate_build(
    deployment: Deployment, terminated: list[int], change: str, code: str
) -> None:
    deployment.build_launched()
    if change == "timeout":
        deployment.age(process_started_at=datetime.now(UTC) - timedelta(days=1))
    else:
        with deployment.session_factory.begin() as session:
            session.execute(update(Run).values(attempt=deployment.settings.run_max_attempts + 1))

    with held_lock(deployment):
        deployment.step()

    assert terminated == [5001]
    assert deployment.outcome() == (RunStatus.FAILED, code)
    assert deployment.row().phase == StagingPhase.FAILED


def test_held_build_lock_terminates_stale_group_and_requeues(
    deployment: Deployment, terminated: list[int]
) -> None:
    deployment.reach(StagingPhase.BUILDING)

    with held_lock(deployment):
        (deployment.directory / "execution.lock").write_text("777")
        deployment.step()

    assert terminated == [777]
    assert deployment.runner.spawns == []
    assert deployment.outcome() == (RunStatus.QUEUED, None)
    deployment.build_launched()


@pytest.mark.parametrize(
    ("image_built", "ports", "code"),
    [
        (False, None, "staging.build_failed"),
        (True, None, "staging.no_port"),
        (True, {"80/tcp": {}, "81/tcp": {}}, "staging.no_port"),
        (True, {"53/udp": {}}, "staging.no_port"),
        (True, {"70000/tcp": {}}, "staging.no_port"),
    ],
)
def test_missing_image_or_bad_port_count_fails(
    deployment: Deployment, image_built: bool, ports: Any, code: str
) -> None:
    deployment.runner.image_built = image_built
    deployment.runner.ports = ports

    deployment.drive()

    assert deployment.outcome() == (RunStatus.FAILED, code)
    assert deployment.runner.docker("run") == []


@pytest.mark.parametrize("address", ["0.0.0.0:49200", "[::]:49200", "nonsense", ""])
def test_non_loopback_relay_address_is_rejected(deployment: Deployment, address: str) -> None:
    deployment.runner.address = address

    deployment.drive()

    assert deployment.outcome() == (RunStatus.FAILED, "staging.port_unsafe")
    row = deployment.row()
    assert (row.staging_url, row.host_port, row.expires_at) == (None, None, None)
    assert deployment.stored()["staging_url"][0] is None
    removals = deployment.runner.docker("rm", "-f")
    assert len(removals) == 2 and deployment.runner.calls[-2] == removals[-1]


def test_expired_containers_are_reaped_even_with_flag_off(
    deployment: Deployment, session_factory: SessionFactory
) -> None:
    deployment.drive()
    deployment.configure(staging_enabled=False)
    before = len(deployment.runner.calls)

    staging.reap_expired(session_factory, deployment.settings, deployment.runner)

    assert len(deployment.runner.calls) == before
    assert deployment.row().phase == StagingPhase.LIVE

    deployment.age(expires_at=datetime.now(UTC) - timedelta(seconds=1))
    deployment.runner.broken.add("docker rm")
    staging.reap_expired(session_factory, deployment.settings, deployment.runner)
    assert deployment.row().phase == StagingPhase.LIVE

    deployment.runner.broken.clear()
    staging.reap_expired(session_factory, deployment.settings, deployment.runner)

    row = deployment.row()
    assert (row.phase, row.expires_at) == (StagingPhase.STOPPED, None)
    removal = ["/stub/bin/docker", "rm", "-f", row.app_container, row.relay_container]
    assert deployment.runner.calls[-2:] == [
        removal,
        ["/stub/bin/docker", "network", "rm", row.network],
    ]


def cancel_during_network_connect(deployment: Deployment) -> None:
    respond = deployment.runner.respond

    def cancel_first(program: str, words: list[str]) -> tuple[int, str]:
        if words[:2] == ["network", "connect"]:
            with deployment.session_factory.begin() as session:
                session.execute(update(Run).values(status=RunStatus.CANCELLED))
        return respond(program, words)

    deployment.runner.respond = cancel_first  # type: ignore[method-assign]


@pytest.mark.parametrize("moment", ["building", "smoke_testing", "failed_smoke", "mid_step"])
def test_cancel_stops_build_and_containers(
    app: FastAPI, deployment: Deployment, terminated: list[int], moment: str
) -> None:
    app.dependency_overrides[workflow.get_settings] = lambda: deployment.settings
    app.state.runner = deployment.runner
    if moment == "building":
        deployment.build_launched()
    elif moment == "mid_step":
        # The run is cancelled while the step is still starting containers.
        deployment.reach(StagingPhase.STARTING)
        cancel_during_network_connect(deployment)
    else:
        deployment.status = 500
        deployment.reach(StagingPhase.SMOKE_TESTING)
        if moment == "failed_smoke":
            deployment.age_smoke()
            deployment.step()

    if moment == "mid_step":
        deployment.step()
    else:
        before = len(deployment.runner.calls)
        if moment == "building":
            with held_lock(deployment):
                response = cancel(deployment.client, deployment.venture_id, "staging")
        else:
            response = cancel(deployment.client, deployment.venture_id, "staging")
        assert response.status_code == 200, response.text
        assert len(deployment.runner.calls) == before + 2

    assert terminated == ([5001] if moment == "building" else [])
    row = deployment.row()
    assert (row.phase, row.expires_at) == (StagingPhase.STOPPED, None)
    assert [call[1:] for call in deployment.runner.calls[-2:]] == [
        ["rm", "-f", row.app_container, row.relay_container],
        ["network", "rm", row.network],
    ]


def stop_deployment(client: TestClient, venture_id: str, **headers: str) -> Any:
    return client.post(f"/ventures/{venture_id}/staging/stop", headers=headers)


def interrupt_relay_start(
    deployment: Deployment, interrupt: Callable[[], None], failing: str = "docker network connect"
) -> list[int]:
    """Run `interrupt` while the relay is being started, then make `failing` fail.

    Returns how many commands had run when `interrupt` was done.
    """
    respond = deployment.runner.respond
    interrupted: list[int] = []

    def interrupt_first(program: str, words: list[str]) -> tuple[int, str]:
        if words[:1] == ["run"] and "socat" in words:
            interrupt()
            interrupted.append(len(deployment.runner.calls))
            deployment.runner.broken.add(failing)
        return respond(program, words)

    deployment.runner.respond = interrupt_first  # type: ignore[method-assign]
    return interrupted


def assert_removed_after(deployment: Deployment, interrupted: list[int]) -> None:
    calls = [call[1:] for call in deployment.runner.calls[interrupted[0] :]]
    row = deployment.row()
    assert ["rm", "-f", row.app_container, row.relay_container] in calls


@pytest.mark.parametrize("max_attempts", [1, 3])
@pytest.mark.parametrize("failing", ["docker network connect", "docker port"])
def test_cancel_before_a_failing_start_step_removes_containers(
    app: FastAPI, deployment: Deployment, max_attempts: int, failing: str
) -> None:
    app.dependency_overrides[workflow.get_settings] = lambda: deployment.settings
    app.state.runner = deployment.runner
    deployment.configure(run_max_attempts=max_attempts)
    deployment.reach(StagingPhase.STARTING)

    def interrupt() -> None:
        assert cancel(deployment.client, deployment.venture_id, "staging").status_code == 200

    interrupted = interrupt_relay_start(deployment, interrupt, failing)
    deployment.step()

    assert_removed_after(deployment, interrupted)
    row = deployment.row()
    assert (row.phase, row.expires_at) == (StagingPhase.STOPPED, None)
    assert deployment.run().status == RunStatus.CANCELLED


def test_cancel_before_a_permanent_start_failure_removes_containers(
    app: FastAPI, deployment: Deployment
) -> None:
    app.dependency_overrides[workflow.get_settings] = lambda: deployment.settings
    app.state.runner = deployment.runner
    deployment.runner.address = "0.0.0.0:49200"
    deployment.reach(StagingPhase.STARTING)

    def interrupt() -> None:
        assert cancel(deployment.client, deployment.venture_id, "staging").status_code == 200

    interrupted = interrupt_relay_start(deployment, interrupt, failing="nothing")
    deployment.step()

    assert_removed_after(deployment, interrupted)
    row = deployment.row()
    assert (row.phase, row.expires_at) == (StagingPhase.STOPPED, None)


def test_failed_cleanup_after_cancel_is_left_to_the_reaper(
    app: FastAPI, deployment: Deployment, session_factory: SessionFactory
) -> None:
    app.dependency_overrides[workflow.get_settings] = lambda: deployment.settings
    app.state.runner = deployment.runner
    deployment.reach(StagingPhase.STARTING)

    def interrupt() -> None:
        assert cancel(deployment.client, deployment.venture_id, "staging").status_code == 200
        deployment.runner.broken.add("docker rm")

    interrupt_relay_start(deployment, interrupt)
    deployment.step()

    row = deployment.row()
    assert row.phase != StagingPhase.STOPPED
    assert row.expires_at is not None

    deployment.runner.broken.clear()
    staging.reap_expired(session_factory, deployment.settings, deployment.runner)

    assert (deployment.row().phase, deployment.row().expires_at) == (StagingPhase.STOPPED, None)


def test_stop_removes_a_live_deployment(app: FastAPI, deployment: Deployment) -> None:
    app.dependency_overrides[workflow.get_settings] = lambda: deployment.settings
    app.state.runner = deployment.runner
    deployment.drive()
    before = len(deployment.runner.calls)

    response = stop_deployment(deployment.client, deployment.venture_id)

    assert response.status_code == 204, response.text
    row = deployment.row()
    assert (row.phase, row.expires_at) == (StagingPhase.STOPPED, None)
    assert [call[1:] for call in deployment.runner.calls[before:]] == [
        ["rm", "-f", row.app_container, row.relay_container],
        ["network", "rm", row.network],
    ]
    assert statuses(deployment.client, deployment.venture_id)["staging"] == "approved"


def test_stop_reports_containers_that_could_not_be_removed(
    app: FastAPI, deployment: Deployment
) -> None:
    app.dependency_overrides[workflow.get_settings] = lambda: deployment.settings
    app.state.runner = deployment.runner
    deployment.drive()
    deployment.runner.broken.add("docker rm")

    response = stop_deployment(deployment.client, deployment.venture_id)

    assert response.status_code == 502, response.text
    assert response.json()["error"]["code"] == "staging.stop_failed"
    assert deployment.row().expires_at is not None


def test_stop_refuses_foreign_origins_and_unknown_ventures(
    app: FastAPI, deployment: Deployment
) -> None:
    app.dependency_overrides[workflow.get_settings] = lambda: deployment.settings
    app.state.runner = deployment.runner
    deployment.drive()
    before = len(deployment.runner.calls)

    foreign = stop_deployment(
        deployment.client, deployment.venture_id, Origin="http://127.0.0.1:49200"
    )
    unknown = stop_deployment(deployment.client, str(uuid.uuid4()))

    assert (foreign.status_code, unknown.status_code) == (403, 404)
    assert len(deployment.runner.calls) == before
    assert deployment.row().phase == StagingPhase.LIVE


@pytest.mark.parametrize("failing", ["docker network connect", "nothing"])
def test_stop_during_a_start_step_removes_containers(
    app: FastAPI, deployment: Deployment, failing: str
) -> None:
    app.dependency_overrides[workflow.get_settings] = lambda: deployment.settings
    app.state.runner = deployment.runner
    deployment.reach(StagingPhase.STARTING)

    def interrupt() -> None:
        assert stop_deployment(deployment.client, deployment.venture_id).status_code == 204

    interrupted = interrupt_relay_start(deployment, interrupt, failing)
    deployment.step()

    assert_removed_after(deployment, interrupted)
    row = deployment.row()
    assert (row.phase, row.expires_at) == (StagingPhase.STOPPED, None)

    deployment.drive()

    assert deployment.outcome() == (RunStatus.FAILED, "staging.stopped")
    assert deployment.row().expires_at is None


def test_successful_smoke_stores_both_artifacts(deployment: Deployment) -> None:
    run = deployment.drive()

    assert (run.status, run.attempt) == (RunStatus.SUCCEEDED, 1)
    assert statuses(deployment.client, deployment.venture_id)["staging"] == "approved"
    stored = deployment.stored()
    uri, content = stored["staging_url"]
    assert uri == content["url"] == "http://127.0.0.1:49200/"
    row = deployment.row()
    assert (content["head_sha"], content["pr_url"], content["image"]) == (SHA, PR, row.image_tag)
    assert datetime.fromisoformat(content["expires_at"]) > datetime.now(UTC)
    _, smoke = stored["smoke_test"]
    assert (smoke["url"], smoke["ok"], smoke["status_code"], smoke["error_code"]) == (
        uri,
        True,
        200,
        None,
    )
    assert smoke["duration_ms"] >= 0 and smoke["checked_at"]
    assert "Build-time tests" in smoke["tested"] and "smoke check" in smoke["tested"]
    assert (row.phase, deployment.requests) == (StagingPhase.LIVE, [uri])
    assert not (deployment.directory / str(deployment.run_id) / "src").exists()


@pytest.mark.parametrize("status", [500, 302, httpx.ConnectError("refused")])
def test_non_2xx_or_redirect_polls_then_fails(
    deployment: Deployment, status: int | Exception
) -> None:
    deployment.status = status
    deployment.reach(StagingPhase.SMOKE_TESTING)

    for _ in range(deployment.settings.run_max_attempts + 1):
        deployment.step()

    assert deployment.outcome() == (RunStatus.QUEUED, None)
    assert deployment.requests == ["http://127.0.0.1:49200/"] * len(deployment.requests)

    deployment.age_smoke()
    deployment.step()

    assert deployment.outcome() == (RunStatus.FAILED, "staging.smoke_failed")
    # The containers stay up until the TTL, so the URL can be inspected.
    assert len(deployment.runner.docker("rm", "-f")) == 1
    assert deployment.row().expires_at is not None


@pytest.mark.parametrize(
    ("change", "code", "started"),
    [
        ("dockerfile", "staging.no_dockerfile", False),
        ("image", "staging.build_failed", False),
        ("exited", "staging.container_exited", True),
        ("smoke", "staging.smoke_failed", True),
        ("run", "staging.step_failed", False),
    ],
)
def test_failed_deploy_attaches_both_artifacts(
    deployment: Deployment, change: str, code: str, started: bool
) -> None:
    deployment.runner.dockerfile = change != "dockerfile"
    deployment.runner.image_built = change != "image"
    if change == "exited":
        deployment.runner.running = "false"
    if change == "run":
        deployment.runner.broken.add("docker run")
    if change == "smoke":
        deployment.status = 503
        deployment.configure(staging_smoke_timeout_seconds=1e-9)

    deployment.drive()

    assert deployment.outcome() == (RunStatus.FAILED, code)
    stored = deployment.stored()
    url = "http://127.0.0.1:49200/" if started else None
    assert stored["staging_url"][0] == stored["staging_url"][1]["url"] == url
    smoke = stored["smoke_test"][1]
    assert (smoke["ok"], smoke["error_code"]) == (False, code)
    if change == "run":
        assert deployment.row().expires_at is None


def test_retry_replaces_previous_deployment(deployment: Deployment) -> None:
    deployment.status = 500
    deployment.reach(StagingPhase.SMOKE_TESTING)
    deployment.age_smoke()
    deployment.step()
    first_run, first = deployment.run_id, deployment.row()
    deployment.runner.prs[PR] = ("OPEN", NEW_SHA)
    deployment.status = 200
    before = len(deployment.runner.calls)

    deployment.retry()
    assert deployment.drive().status == RunStatus.SUCCEEDED

    later = [call[1:] for call in deployment.runner.calls[before:]]
    removal = later.index(["rm", "-f", first.app_container, first.relay_container])
    network = later.index(["network", "rm", first.network])
    started = next(number for number, call in enumerate(later) if call[0] == "run")
    assert removal < started and network < started
    assert ["image", "rm", first.image_tag] in later
    old, new = deployment.rows()
    assert (old.run_id, old.head_sha, old.phase, old.expires_at) == (
        first_run,
        SHA,
        StagingPhase.FAILED,
        None,
    )
    assert (new.head_sha, new.image_tag == old.image_tag) == (NEW_SHA, False)
    kinds = [item.kind for item in artifacts(deployment.session_factory)]
    assert sorted(kinds) == ["smoke_test", "smoke_test", "staging_url", "staging_url"]


def test_retry_tolerates_nothing_to_remove(deployment: Deployment) -> None:
    deployment.runner.dockerfile = False
    deployment.drive()
    deployment.runner.dockerfile = True
    deployment.runner.broken |= {"docker rm", "docker network rm", "docker image rm"}
    deployment.retry()
    deployment.runner.broken.add("docker network connect")
    deployment.reach(StagingPhase.STARTING)
    deployment.step()  # the start phase fails once and is repeated
    deployment.runner.broken.remove("docker network connect")

    assert deployment.drive().status == RunStatus.SUCCEEDED

    assert len(deployment.runner.docker("run")) == 4
    assert len(deployment.runner.docker("rm", "-f")) == 2


def test_exited_container_fails_with_clear_code(deployment: Deployment) -> None:
    deployment.runner.running = "false"

    deployment.drive()

    assert deployment.outcome() == (RunStatus.FAILED, "staging.container_exited")
    assert deployment.requests == []


def exhaust(deployment: Deployment) -> None:
    """Every attempt dies holding its lease, so the next claim is past the limit."""
    settings, factory = deployment.settings, deployment.session_factory
    later = datetime.now(UTC) + timedelta(hours=1)
    for _ in range(settings.run_max_attempts):
        claim_and_crash(factory, settings, later)
        later += timedelta(seconds=settings.run_lease_seconds + 1)
    executor = make_executor(settings, factory, runner=deployment.runner)
    assert process_next_job(factory, executor, settings, later) == deployment.run_id


@pytest.mark.parametrize("phase", [StagingPhase.BUILDING, StagingPhase.SMOKE_TESTING])
def test_lease_exhausted_staging_run_is_cleaned_up(
    deployment: Deployment, terminated: list[int], phase: StagingPhase
) -> None:
    deployment.status = 500
    if phase == StagingPhase.BUILDING:
        deployment.build_launched()
        with held_lock(deployment):
            exhaust(deployment)
    else:
        deployment.reach(phase)
        exhaust(deployment)

    assert deployment.outcome() == (RunStatus.FAILED, "run.lease_expired")
    assert statuses(deployment.client, deployment.venture_id)["staging"] == "failed"
    assert terminated == ([5001] if phase == StagingPhase.BUILDING else [])
    removals = len(deployment.runner.docker("rm", "-f"))
    assert removals == (0 if phase == StagingPhase.BUILDING else 2)
    assert deployment.row().expires_at is None


def test_no_flow_merges_or_pushes(
    app: FastAPI, client: TestClient, session_factory: SessionFactory, settings: Settings
) -> None:
    item = queued(client, session_factory, settings, [PR])
    app.dependency_overrides[workflow.get_settings] = lambda: settings
    app.state.runner = item.runner

    item.status = 500
    item.reach(StagingPhase.SMOKE_TESTING)
    item.age_smoke()
    item.step()
    item.retry()
    item.reach(StagingPhase.SMOKE_TESTING)
    assert cancel(client, item.venture_id, "staging").status_code == 200
    other = queued(client, session_factory, settings, [PR])
    other.runner = item.runner
    assert other.drive().status == RunStatus.SUCCEEDED

    argv = [*item.runner.calls, *(spawn.argv for spawn in item.runner.spawns)]
    assert not {"merge", "push", "--force"} & {token for call in argv for token in call}
    assert {tuple(call[1:3]) for call in argv if Path(call[0]).name == "gh"} == {
        ("pr", "view"),
        ("repo", "clone"),
    }


def test_staging_is_never_queued_automatically(
    client: TestClient, session_factory: SessionFactory, settings: Settings
) -> None:
    venture_id = sdlc_done(client, session_factory, [PR])
    force_status(session_factory, venture_id, "sdlc_run", "in_progress")
    with session_factory.begin() as session:
        stage_id = stage_row(session, venture_id, "sdlc_run").id
        session.add(Run(stage_id=stage_id, status=RunStatus.QUEUED))
    kinds: list[StageKind] = []

    def record(kind: StageKind, run_id: uuid.UUID) -> Any:
        kinds.append(kind)
        return stub_executor(kind, run_id)

    while process_next_job(session_factory, record, settings):
        pass

    assert kinds == [StageKind.SDLC_RUN]
    stages = statuses(client, venture_id)
    assert (stages["sdlc_run"], stages["staging"]) == ("approved", "pending")
    assert client.get(f"/ventures/{venture_id}/stages/staging/runs").json() == []
