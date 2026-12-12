"""The mock idea-to-staging run, the report rules and the live script's guards.

Every process and network call is refused; the live script only ever meets a mock transport.
"""

import json
import re
import subprocess
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from idea_to_staging import (
    DOCUMENTS,
    LIVE_ONLY,
    MOCK_REVIEWER,
    PIPELINE,
    REQUIRED_CHECKS,
    UI_SUITE,
    UI_TESTS,
    Check,
    Evidence,
    PipelineStopped,
    Report,
    Step,
    approve_stage,
    build_report,
    collect_evidence,
    create_idea,
    run_pipeline,
    run_stage,
    ui_check,
    write_report,
)
from live_idea_to_staging import (
    LiveClient,
    RefusedAction,
    await_approval,
    main,
    verify_links,
)
from pydantic import SecretStr
from sqlalchemy.orm import Session, sessionmaker
from test_prd import reply
from test_research import billed, completion, run_job
from test_sdlc import OWNER, Spawn, Venture, write_result
from test_sdlc import FakeRunner as SdlcFakeRunner
from test_staging import PR as STAGING_FAKE_PR
from test_staging import SHA, queued
from test_staging import FakeRunner as StagingFakeRunner
from test_worker import load_run, queue
from test_workflow_api import architecture_body, force_status, prd_body, start

from agent_workspace_api.models import Run, RunStatus
from agent_workspace_api.research import make_executor
from agent_workspace_api.settings import Settings
from agent_workspace_api.worker import (
    ArtifactDraft,
    Executor,
    process_next_job,
)

SessionFactory = sessionmaker[Session]

VENTURE_ID = "11111111-1111-1111-1111-111111111111"
PR = "https://github.com/acme/idea/pull/1"
STAGING_URL = "http://127.0.0.1:49200/"
API = "http://api.test"


@pytest.fixture(autouse=True)
def attempts(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[list[str]]:
    """No `.env`, no provider keys, and every real process or network call is refused."""
    monkeypatch.chdir(tmp_path)
    for name in ("DATABASE_URL", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GH_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    for name, value in {
        "OPENROUTER_API_KEY": "test-key",
        "SDLC_EXECUTION_ENABLED": "true",
        "SDLC_GITHUB_OWNER": OWNER,
        "SDLC_WORKSPACE_DIR": str(tmp_path / "ventures"),
        "SDLC_CLAUDE_PATH": "/stub/claude",
        "SDLC_GH_PATH": "/stub/gh",
        "SDLC_PLUGIN_DIR": "/stub/plugin",
        "STAGING_ENABLED": "true",
        "STAGING_DOCKER_PATH": "/stub/bin/docker",
        "STAGING_WORKSPACE_DIR": str(tmp_path / "staging"),
    }.items():
        monkeypatch.setenv(name, value)

    refused: list[str] = []

    def refuse(what: str) -> Callable[..., None]:
        def blocked(*args: Any, **kwargs: Any) -> None:
            refused.append(what)
            raise AssertionError(f"a real {what} was attempted")

        return blocked

    monkeypatch.setattr(subprocess, "Popen", refuse("process"))
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", refuse("network call"))
    yield refused
    assert refused == []


def mock_settings(database_url: SecretStr) -> Settings:
    values: dict[str, Any] = {
        "_env_file": None,
        "database_url": database_url,
        "worker_enabled": False,
    }
    return Settings(**values)


class PilotRunner:
    """The SDLC fake until the staging run, then the staging fake; their commands overlap."""

    def __init__(self) -> None:
        self.sdlc = SdlcFakeRunner()
        self.staging = StagingFakeRunner()
        self.active: SdlcFakeRunner | StagingFakeRunner = self.sdlc

    def run(self, *args: Any) -> subprocess.CompletedProcess[str]:
        return self.active.run(*args)

    def spawn_detached(self, *args: Any) -> int:
        return self.active.spawn_detached(*args)


def pilot_replies(request: httpx.Request) -> httpx.Response:
    if request.url.host != "openrouter.ai":
        assert str(request.url) == STAGING_URL
        return httpx.Response(200)
    name = json.loads(request.content)["response_format"]["json_schema"]["name"]
    handler = {
        "market_research": billed(completion(), 0.01),
        "prd": billed(reply(json.dumps(prd_body())), 0.02),
        "architecture": billed(reply(json.dumps(architecture_body())), 0.03),
    }[name]
    return handler(request)


@dataclass
class Pilot:
    client: TestClient
    session_factory: SessionFactory
    settings: Settings
    runner: PilotRunner
    executor: Executor
    venture_id: str

    def wait(self, run_id: str) -> None:
        for _ in range(40):
            if load_run(self.session_factory, uuid.UUID(run_id)).status not in (
                "queued",
                "running",
            ):
                return
            # The first claim uses the real time, so that durations stay real.
            if process_next_job(self.session_factory, self.executor, self.settings) is None:
                later = datetime.now(UTC) + timedelta(hours=1)
                process_next_job(self.session_factory, self.executor, self.settings, later)
        raise AssertionError("the run did not finish")

    def before_stage(self, kind: str) -> None:
        if kind == "staging":
            execution = self.client.get(f"/ventures/{self.venture_id}/sdlc-execution").json()
            self.runner.staging.prs = {url: ("OPEN", SHA) for url in execution["pr_urls"]}
            self.runner.active = self.runner.staging

    def run(self) -> None:
        run_pipeline(
            self.client,
            self.venture_id,
            wait=self.wait,
            approve=approve_stage,
            before_stage=self.before_stage,
        )


@pytest.fixture
def pilot(client: TestClient, session_factory: SessionFactory, database_url: SecretStr) -> Pilot:
    settings = mock_settings(database_url)
    runner = PilotRunner()
    executor = make_executor(
        settings, session_factory, httpx.MockTransport(pilot_replies), runner=runner
    )
    # The SDLC fake expects this name in its pull request URL.
    venture_id: str = create_idea(client, "Acme", "A tool for teams")["id"]
    sessions = Venture(
        client, session_factory, settings, runner.sdlc, venture_id, run_id=uuid.uuid4()
    )

    def session_reports_cost(spawn: Spawn) -> None:
        sessions.session_succeeds(spawn)
        event = json.loads(spawn.log_path.read_text().splitlines()[-1])
        write_result(spawn, **(event | {"total_cost_usd": 0.5}))

    runner.sdlc.on_spawn = session_reports_cost
    return Pilot(client, session_factory, settings, runner, executor, venture_id)


def canned() -> dict[str, Any]:
    """The GET answers of a finished venture in which everything is in order."""
    base = f"/ventures/{VENTURE_ID}"
    responses: dict[str, Any] = {
        base: {
            "id": VENTURE_ID,
            "stages": [{"kind": kind, "status": "approved"} for kind in PIPELINE],
        }
    }
    events: list[dict[str, Any]] = []

    def event(kind: str, event_type: str, actor: str, **values: Any) -> None:
        events.append(
            {
                "sequence": len(events) + 1,
                "event_type": event_type,
                "stage_kind": kind,
                "actor": actor,
                "run_id": f"{kind}-run",
                "to_status": None,
                "details": {},
            }
            | values
        )

    for minute, kind in enumerate(PIPELINE):
        stage = f"{base}/stages/{kind}"
        responses[f"{stage}/runs"] = [
            {
                "id": f"{kind}-run",
                "status": "succeeded",
                "attempt": 1,
                "cost_usd": 0.1 if kind in DOCUMENTS else None,
                "error_code": None,
                "started_at": f"2026-01-01T10:0{minute}:00Z",
                "finished_at": f"2026-01-01T10:0{minute}:30Z",
            }
        ]
        responses[f"{stage}/artifacts"] = []
        responses[f"{stage}/approvals"] = []
        event(kind, "run.queued", "api")
        event(kind, "stage.transitioned", "api", to_status="in_progress")
        if kind in DOCUMENTS:
            artifact = {"id": f"{kind}-doc", "kind": DOCUMENTS[kind], "version": 1}
            responses[f"{stage}/artifacts"] = [artifact | {"content": "{}"}]
            responses[f"{stage}/approvals"] = [
                {
                    "id": f"{kind}-approval",
                    "decision": "approved",
                    "decided_by": "Dana",
                    "artifact_id": f"{kind}-doc",
                }
            ]
            event(kind, "stage.transitioned", "system", to_status="awaiting_approval")
            event(kind, "approval.recorded", "Dana", details={"decision": "approved"})
        event(kind, "stage.transitioned", "system", to_status="approved")
    responses[f"{base}/events"] = {"items": events, "next_cursor": None}
    responses[f"{base}/sdlc-execution"] = {
        "service_repo": "acme/idea",
        "pr_urls": [PR],
        "linear_issues": {"status": "linked", "parent": "ELA-1", "tasks": {"T-01": "ELA-2"}},
    }
    responses[f"{base}/run-monitor"] = {
        "stages": [
            {"kind": kind, "latest_run": responses[f"{base}/stages/{kind}/runs"][0]}
            for kind in PIPELINE
        ],
        "sdlc": {"product_prs": [PR], "total_cost_usd": 0.5},
        "staging": {
            "phase": "live",
            "staging_url": STAGING_URL,
            "head_sha": SHA,
            "error_code": None,
            "smoke": {"status_code": 200, "checked_at": "2026-01-01T10:04:30Z"},
        },
    }
    return responses


def part(responses: dict[str, Any], suffix: str) -> Any:
    return responses[f"/ventures/{VENTURE_ID}{suffix}"]


def answer(responses: dict[str, Any], request: httpx.Request) -> httpx.Response:
    body = responses.get(request.url.path)
    return httpx.Response(404) if body is None else httpx.Response(200, json=body)


def api(responses: dict[str, Any]) -> httpx.Client:
    transport = httpx.MockTransport(lambda request: answer(responses, request))
    return httpx.Client(base_url=API, transport=transport)


def evidence_of(responses: dict[str, Any]) -> Evidence:
    with api(responses) as client:
        return collect_evidence(client, VENTURE_ID)


def statuses_of(report: Report) -> dict[str, str]:
    return {check.name: check.status for check in report.checks}


def ui_results(path: Path, status: str = "passed") -> Path:
    tests = [{"ancestorTitles": [UI_SUITE], "title": name, "status": status} for name in UI_TESTS]
    path.write_text(json.dumps({"testResults": [{"assertionResults": tests}]}))
    return path


def pull_request(**changes: Any) -> dict[str, Any]:
    body = {"state": "open", "base": {"repo": {"full_name": "acme/idea"}}, "head": {"sha": SHA}}
    return body | changes


def github_and_staging(
    pr: int | Exception | dict[str, Any], staging: int | Exception = 200
) -> httpx.MockTransport:
    def handle(request: httpx.Request) -> httpx.Response:
        found = pr if request.url.host == "api.github.com" else staging
        if isinstance(found, Exception):
            raise found
        if isinstance(found, int):
            return httpx.Response(found)
        return httpx.Response(200, json=found)

    return httpx.MockTransport(handle)


def live_report(responses: dict[str, Any], tmp_path: Path, **links: Any) -> Report:
    evidence = evidence_of(responses)
    transport = github_and_staging(**({"pr": pull_request()} | links))
    checks, urls = verify_links(evidence, transport)
    # Stands in for the Linear check, which no live run can pass yet.
    checks[-1].status = "passed"
    return build_report(
        evidence,
        "live",
        ui_results=ui_results(tmp_path / "ui.json"),
        live_checks=checks,
        verified_urls=urls,
    )


def all_passed() -> list[Step]:
    checks = [Check(name, ac, "live", "passed") for name, (_, ac) in REQUIRED_CHECKS.items()]
    return [Step("all", checks)]


def test_idea_to_staging_mock_run(pilot: Pilot, tmp_path: Path) -> None:
    pilot.run()

    base = f"/ventures/{pilot.venture_id}"
    stages = {item["kind"]: item["status"] for item in pilot.client.get(f"{base}/stages").json()}
    assert [stages[kind] for kind in PIPELINE] == ["approved"] * len(PIPELINE)
    staging = pilot.client.get(f"{base}/run-monitor").json()["staging"]
    assert (staging["phase"], staging["staging_url"]) == ("live", STAGING_URL)

    report = build_report(collect_evidence(pilot.client, pilot.venture_id), "mock")
    write_report(report, tmp_path / "report")
    written = json.loads((tmp_path / "report" / "report.json").read_text())
    assert (written["mode"], written["verdict"]) == ("mock", "not_verified")
    assert (tmp_path / "report" / "report.md").is_file()


def test_run_stage_does_not_duplicate_active_or_succeeded_run(
    pilot: Pilot,
) -> None:
    runs = f"/ventures/{pilot.venture_id}/stages/research/runs"
    active = start(pilot.client, pilot.venture_id, "research").json()

    first = run_stage(pilot.client, pilot.venture_id, "research", pilot.wait)
    again = run_stage(pilot.client, pilot.venture_id, "research", pilot.wait)

    assert (first["id"], first["status"], again["id"]) == (active["id"], "succeeded", active["id"])
    assert [run["id"] for run in pilot.client.get(runs).json()] == [active["id"]]

    # The run appears between the listing and the POST.
    listed: list[list[dict[str, Any]]] = [[]]
    posts: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            posts.append(request.url.path)
            return httpx.Response(409, json={"error": {"code": "run.already_active"}})
        if request.url.path.endswith("/runs"):
            return httpx.Response(200, json=listed.pop() if listed else [{"id": "other"}])
        return httpx.Response(200, json={"status": "pending"})

    waited: list[str] = []
    with httpx.Client(base_url=API, transport=httpx.MockTransport(handle)) as client:
        assert run_stage(client, VENTURE_ID, "research", waited.append) == {"id": "other"}
    assert (waited, len(posts)) == (["other"], 1)


def test_mock_run_fails_on_real_process_or_network_call(
    client: TestClient,
    session_factory: SessionFactory,
    database_url: SecretStr,
    tmp_path: Path,
    attempts: list[str],
) -> None:
    assert Path.cwd() == tmp_path and not Path(".env").exists()
    settings = mock_settings(database_url)
    key = settings.openrouter_api_key
    assert key is not None and key.get_secret_value() == "test-key"
    executor = make_executor(settings, session_factory)

    _, research_run = queue(client)
    process_next_job(session_factory, executor, settings)
    assert attempts == ["network call"]
    assert load_run(session_factory, research_run).status != "succeeded"

    # Otherwise its retry would be claimed before the staging run.
    with session_factory.begin() as session:
        session.get_one(Run, research_run).status = RunStatus.CANCELLED
    staging = queued(client, session_factory, settings, [STAGING_FAKE_PR])
    process_next_job(session_factory, executor, settings)

    assert attempts == ["network call", "process"]
    assert load_run(session_factory, staging.run_id).status != "succeeded"
    attempts.clear()


def test_mock_run_asserts_persisted_evidence(pilot: Pilot) -> None:
    pilot.run()

    evidence = collect_evidence(pilot.client, pilot.venture_id)

    for kind in PIPELINE:
        moves = [
            event["to_status"]
            for event in evidence.events
            if event["stage_kind"] == kind and event["event_type"] == "stage.transitioned"
        ]
        middle = ["awaiting_approval"] if kind in DOCUMENTS else []
        assert moves == ["in_progress", *middle, "approved"]
    for kind, artifact_kind in DOCUMENTS.items():
        assert [item["kind"] for item in evidence.artifacts[kind]] == [artifact_kind]
        assert [item["decided_by"] for item in evidence.approvals[kind]] == [MOCK_REVIEWER]
    assert evidence.execution is not None and evidence.monitor is not None
    assert evidence.monitor["sdlc"]["product_prs"] == evidence.execution["pr_urls"] != []
    assert evidence.execution["linear_issues"]["parent"] == "ELA-1"
    assert evidence.monitor["staging"]["smoke"]["status_code"] == 200
    unverified = {
        name
        for name, status in statuses_of(build_report(evidence, "mock")).items()
        if status != "passed"
    }
    assert unverified == {*LIVE_ONLY, "ui_routes"}


def test_collect_evidence_reads_every_event_page() -> None:
    responses = canned()
    events = part(responses, "/events")["items"]
    cursors: list[str | None] = []

    def handle(request: httpx.Request) -> httpx.Response:
        if not request.url.path.endswith("/events"):
            return answer(responses, request)
        cursor = request.url.params.get("cursor")
        cursors.append(cursor)
        start_at = int(cursor or 0)
        following = start_at + 7
        page = {
            "items": events[start_at:following],
            "next_cursor": str(following) if following < len(events) else None,
        }
        return httpx.Response(200, json=page)

    with httpx.Client(base_url=API, transport=httpx.MockTransport(handle)) as client:
        evidence = collect_evidence(client, VENTURE_ID)

    assert (evidence.events, evidence.events_complete) == (events, True)
    assert cursors == [None, "7", "14"]
    assert statuses_of(build_report(evidence, "live"))["staging_transitions"] == "passed"


def drop_artifact(responses: dict[str, Any]) -> None:
    part(responses, "/stages/prd/artifacts").clear()


def drop_transition(responses: dict[str, Any]) -> None:
    events = part(responses, "/events")["items"]
    events[:] = [
        event
        for event in events
        if not (event["stage_kind"] == "staging" and event["to_status"] == "approved")
    ]


def drop_pr_url(responses: dict[str, Any]) -> None:
    part(responses, "/run-monitor")["sdlc"]["product_prs"] = []


def drop_issue_link(responses: dict[str, Any]) -> None:
    part(responses, "/sdlc-execution")["linear_issues"] = {"status": "unavailable"}


def drop_smoke(responses: dict[str, Any]) -> None:
    part(responses, "/run-monitor")["staging"]["smoke"] = None


def fail_smoke(responses: dict[str, Any]) -> None:
    part(responses, "/run-monitor")["staging"] |= {
        "phase": "failed",
        "error_code": "staging.smoke_failed",
        "smoke": {"status_code": 500, "checked_at": "2026-01-01T10:04:30Z"},
    }


@pytest.mark.parametrize(
    ("change", "name", "status"),
    [
        (drop_artifact, "prd_artifact", "not_verified"),
        (drop_transition, "staging_transitions", "not_verified"),
        (drop_pr_url, "pr_urls", "not_verified"),
        (drop_issue_link, "linear_issues", "not_verified"),
        (drop_smoke, "smoke_test", "not_verified"),
        (fail_smoke, "smoke_test", "failed"),
    ],
)
def test_absent_or_failed_evidence_is_never_passed(
    tmp_path: Path, change: Callable[[dict[str, Any]], None], name: str, status: str
) -> None:
    assert live_report(canned(), tmp_path).verdict == "passed"
    responses = canned()
    change(responses)

    report = live_report(responses, tmp_path)

    assert statuses_of(report)[name] == status
    assert report.verdict != "passed"


def test_mock_report_records_metrics(pilot: Pilot) -> None:
    pilot.run()

    report = build_report(collect_evidence(pilot.client, pilot.venture_id), "mock")

    duration, cost = report.metrics["duration"], report.metrics["cost"]
    assert duration["total_seconds"] >= 0
    assert all(run["seconds"] >= 0 for run in duration["runs"])
    sessions = len(pilot.runner.sdlc.spawns)
    assert cost["parts_usd"] == {
        "research": 0.01,
        "prd": 0.02,
        "architecture": 0.03,
        "sdlc": 0.5 * sessions,
    }
    assert cost["total_usd"] == cost["known_subtotal_usd"] == round(0.06 + 0.5 * sessions, 6)
    manual = report.metrics["manual_interventions"]
    assert manual["count"] == 3
    assert [event["kind"] for event in manual["events"]] == ["approval"] * 3


@pytest.mark.parametrize(
    ("action", "kind"),
    [
        ("reject", "reject"),
        ("cancel", "cancel"),
        ("patch", "stage_change"),
        ("edit", "artifact_edit"),
    ],
)
def test_report_counts_manual_events(
    client: TestClient,
    session_factory: SessionFactory,
    database_url: SecretStr,
    action: str,
    kind: str,
) -> None:
    venture_id: str = create_idea(client, "Acme", "")["id"]
    stage = f"/ventures/{venture_id}/stages"

    def work(artifact: str, content: dict[str, Any]) -> None:
        process_next_job(
            session_factory,
            lambda *_: [ArtifactDraft(artifact, artifact, None, json.dumps(content))],
            mock_settings(database_url),
        )

    if action == "reject":
        start(client, venture_id, "research")
        work("market_research", {})
        response = client.post(f"{stage}/research/reject", json={"decided_by": "Dana"})
    elif action == "cancel":
        start(client, venture_id, "research")
        response = client.post(f"{stage}/research/cancel")
    elif action == "patch":
        response = client.patch(f"{stage}/research", json={"status": "in_progress"})
    else:
        force_status(session_factory, venture_id, "research", "approved")
        start(client, venture_id, "prd")
        server = {"schema_version": 1, "run_id": "r", "generated_at": "g", "model": "m"}
        work("prd", prd_body() | server | {"source": {}})
        [document] = client.get(f"{stage}/prd/artifacts").json()
        response = client.post(
            f"{stage}/prd/artifacts/{document['id']}/versions",
            json={"edited_by": "Dana", "content": prd_body(summary="Edited")},
        )
    assert response.is_success, response.text

    report = build_report(collect_evidence(client, venture_id), "mock")

    manual = report.metrics["manual_interventions"]
    assert (manual["count"], [event["kind"] for event in manual["events"]]) == (1, [kind])


def test_report_unknown_cost_or_duration_is_unavailable() -> None:
    responses = canned()
    part(responses, "/stages/prd/runs")[0]["cost_usd"] = None
    part(responses, "/stages/staging/runs")[0]["finished_at"] = None

    report = build_report(evidence_of(responses), "live")

    cost, duration = report.metrics["cost"], report.metrics["duration"]
    assert cost["parts_usd"]["prd"] == "unavailable"
    assert (cost["total_usd"], cost["known_subtotal_usd"]) == ("unavailable", 0.7)
    assert duration["total_seconds"] == "unavailable"
    assert duration["runs"][-1]["seconds"] == "unavailable"
    assert statuses_of(report)["cost_recorded"] == "not_verified"
    assert statuses_of(report)["duration_recorded"] == "not_verified"

    for kind in DOCUMENTS:
        part(responses, f"/stages/{kind}/runs")[0]["cost_usd"] = None
    part(responses, "/run-monitor")["sdlc"]["total_cost_usd"] = None
    cost = build_report(evidence_of(responses), "live").metrics["cost"]
    assert set(cost["parts_usd"].values()) == {"unavailable"}
    assert (cost["total_usd"], cost["known_subtotal_usd"]) == ("unavailable", 0)


def test_run_cost_with_one_unknown_attempt_is_not_reported_complete(
    client: TestClient, session_factory: SessionFactory, database_url: SecretStr
) -> None:
    venture_id, _ = queue(client)
    settings = mock_settings(database_url)
    run_job(session_factory, settings, completion("not json"))
    run_job(session_factory, settings, billed(completion(), 0.5))

    cost = build_report(collect_evidence(client, venture_id), "mock").metrics["cost"]

    assert cost["parts_usd"]["research"] == "unavailable"
    assert cost["known_part_subtotals_usd"]["research"] == 0.5
    assert cost["total_usd"] == "unavailable"


@pytest.mark.parametrize("status", ["failed", "not_verified"])
def test_report_verdict_passed_only_when_all_checks_passed(status: str) -> None:
    assert Report("live", all_passed()).verdict == "passed"
    steps = all_passed()
    steps[0].checks[3].status = status

    assert Report("live", steps).verdict == status


def test_report_with_missing_expected_checks_is_not_passed() -> None:
    empty = Report("live", [])
    assert empty.verdict == "not_verified"
    assert statuses_of(empty) == dict.fromkeys(REQUIRED_CHECKS, "not_verified")

    steps = all_passed()
    steps[0].checks[:] = steps[0].checks[:5]
    partial = Report("live", steps)

    assert partial.verdict == "not_verified"
    assert statuses_of(partial)["smoke_test"] == "not_verified"


def test_mock_report_marks_live_checks_not_verified(tmp_path: Path) -> None:
    report = Report("mock", all_passed())
    write_report(report, tmp_path)

    assert {check.mode for check in report.checks} == {"mock"}
    assert [statuses_of(report)[name] for name in LIVE_ONLY] == ["not_verified"] * 3
    assert report.verdict == "not_verified"
    header = (tmp_path / "report.md").read_text().split("|")[0]
    assert "Mode: mock" in header and "proves orchestration only" in header
    # Even with nothing left unverified a mock run is not passed.
    for check in report.checks:
        check.status = "passed"
    assert report.verdict == "not_verified"


def test_mock_report_never_links_fake_urls(tmp_path: Path) -> None:
    responses = canned()
    part(responses, "/stages/research/approvals")[0]["decided_by"] = (
        "`[me](https://evil.example/x) <HTTPS://evil.example/y> www.evil.example"
    )
    report = build_report(evidence_of(responses), "mock", verified_urls=frozenset({PR}))

    write_report(report, tmp_path)

    markdown = (tmp_path / "report.md").read_text()
    assert "](http" not in markdown.lower() and "<http" not in markdown.lower()
    assert "`www.evil.example` (fake, not a link)" in markdown
    for name, marked in (
        ("report.md", r"`{url}` \(fake, not a link\)"),
        ("report.json", r"{url} \(fake, not a link\)"),
    ):
        text = (tmp_path / name).read_text()
        for url in (PR, STAGING_URL):
            found = len(re.findall(marked.format(url=re.escape(url)), text))
            assert found == text.count(url) > 0


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", f"/ventures/{VENTURE_ID}/stages/prd/approve"),
        ("POST", f"/ventures/{VENTURE_ID}/stages/prd/reject"),
        ("POST", f"/ventures/{VENTURE_ID}/stages/staging/cancel"),
        ("PATCH", f"/ventures/{VENTURE_ID}/stages/prd"),
    ],
)
def test_live_client_refuses_decision_actions(method: str, path: str) -> None:
    sent: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(200)

    with LiveClient(base_url=f"{API}/api", transport=httpx.MockTransport(handle)) as client:
        with pytest.raises(RefusedAction):
            client.request(method, path, json={})
        assert sent == []
        client.post("/ventures", json={})
        client.post(f"/ventures/{VENTURE_ID}/stages/prd/runs")
        client.get(f"/ventures/{VENTURE_ID}")
    assert len(sent) == 3


def recording_transport(
    responses: dict[str, Any], sent: list[httpx.Request]
) -> httpx.MockTransport:
    def handle(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return answer(responses, request)

    return httpx.MockTransport(handle)


def test_live_script_without_live_flag_sends_nothing(tmp_path: Path) -> None:
    sent: list[httpx.Request] = []

    code = main(
        ["--api-url", API, "--report-dir", str(tmp_path / "out")],
        transport=recording_transport({}, sent),
    )

    assert (code, sent, (tmp_path / "out").exists()) == (2, [], False)


@pytest.mark.parametrize(
    ("database", "test_database"),
    [
        ("postgresql://u:p@h/agent_workspace_test", "postgresql://u:p@h/other"),
        ("postgresql://u:p@h/anything_test?sslmode=disable", "postgresql://u:p@h/other"),
        ("postgresql://u:p@h/scratch", "postgresql://u:p@h/scratch"),
    ],
)
def test_live_script_refuses_a_test_database_before_any_request(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, database: str, test_database: str
) -> None:
    monkeypatch.setenv("DATABASE_URL", database)
    monkeypatch.setenv("TEST_DATABASE_URL", test_database)
    sent: list[httpx.Request] = []

    code = main(
        ["--live", "--api-url", API, "--report-dir", str(tmp_path / "out")],
        transport=recording_transport({}, sent),
    )

    assert (code, sent) == (3, [])


@pytest.mark.parametrize(
    ("decision", "artifact_id", "stage_status", "reason"),
    [
        ("rejected", "prd-doc", "rejected", "rejected"),
        ("changes_requested", "prd-doc", "awaiting_approval", "timeout"),
        ("approved", "older-doc", "awaiting_approval", "timeout"),
    ],
)
def test_live_approval_needs_a_human_approval_of_the_current_version(
    decision: str, artifact_id: str, stage_status: str, reason: str
) -> None:
    responses = canned()
    part(responses, "/stages/prd/approvals")[0] |= {
        "decision": decision,
        "artifact_id": artifact_id,
    }
    responses[f"/ventures/{VENTURE_ID}/stages/prd"] = {"status": stage_status}

    with api(responses) as client, pytest.raises(PipelineStopped, match=reason) as stopped:
        await_approval(client, VENTURE_ID, "prd", timeout_seconds=0)

    report = build_report(evidence_of(responses), "live", stopped=stopped.value)
    assert statuses_of(report)["prd_approved"] == "failed"
    assert report.verdict == "failed"


def test_live_approval_returns_once_a_person_approved() -> None:
    responses = canned()
    approvals = part(responses, "/stages/prd/approvals")
    approval = approvals.pop()
    responses[f"/ventures/{VENTURE_ID}/stages/prd"] = {"status": "awaiting_approval"}
    slept: list[float] = []

    def approve_meanwhile(seconds: float) -> None:
        slept.append(seconds)
        approvals.append(approval)

    with api(responses) as client:
        await_approval(client, VENTURE_ID, "prd", timeout_seconds=60, sleep=approve_meanwhile)

    assert len(slept) == 1


@pytest.mark.parametrize(
    "pr",
    [
        pull_request(state="closed"),
        pull_request(base={"repo": {"full_name": "other/repo"}}),
        pull_request(head={"sha": "b" * 40}),
        404,
        httpx.ConnectError("down"),
    ],
)
def test_live_pr_check_needs_the_open_pull_request_of_the_run(
    tmp_path: Path, pr: int | Exception | dict[str, Any]
) -> None:
    report = live_report(canned(), tmp_path, pr=pr)
    write_report(report, tmp_path)

    assert statuses_of(report)["pr_exists_on_github"] == "not_verified"
    assert report.verdict == "not_verified"
    linked = f"]({PR})" in (tmp_path / "report.md").read_text()
    assert linked == isinstance(pr, dict)


@pytest.mark.parametrize("staging", [404, 302, httpx.ConnectError("down")])
def test_live_unreachable_staging_url_is_plain_text(
    tmp_path: Path, staging: int | Exception
) -> None:
    report = live_report(canned(), tmp_path, staging=staging)
    write_report(report, tmp_path)

    assert statuses_of(report)["staging_url_reachable"] == "not_verified"
    assert f"]({STAGING_URL})" not in (tmp_path / "report.md").read_text()


def test_live_links_say_exists_and_reachable_and_do_not_replace_the_smoke_result(
    tmp_path: Path,
) -> None:
    report = live_report(canned(), tmp_path)
    notes = {check.name: check.note for check in report.checks}
    assert notes["pr_exists_on_github"].startswith("exists only")
    assert notes["staging_url_reachable"].startswith("reachable only")
    write_report(report, tmp_path)
    markdown = (tmp_path / "report.md").read_text()
    assert f"[{PR}]({PR})" in markdown and f"[{STAGING_URL}]({STAGING_URL})" in markdown

    responses = canned()
    fail_smoke(responses)
    report = live_report(responses, tmp_path, staging=200)

    assert statuses_of(report)["staging_url_reachable"] == "passed"
    assert statuses_of(report)["smoke_test"] == "failed"
    assert report.verdict == "failed"


@pytest.mark.parametrize(
    ("broken", "stopped"),
    [
        ("approval_timeout", "research: no human approval before the timeout"),
        ("server_error", "the run was interrupted by HTTPStatusError"),
    ],
)
def test_live_script_writes_a_report_after_a_timeout_or_error(
    tmp_path: Path, broken: str, stopped: str
) -> None:
    responses = canned()
    responses["/ventures"] = {"id": VENTURE_ID}
    part(responses, "")["stages"][0]["status"] = "awaiting_approval"
    part(responses, "/stages/research/approvals").clear()
    responses[f"/ventures/{VENTURE_ID}/stages/research"] = {"status": "awaiting_approval"}
    if broken == "server_error":
        del responses[f"/ventures/{VENTURE_ID}/stages/research"]
    sent: list[httpx.Request] = []

    code = main(
        ["--live", "--api-url", API, "--report-dir", str(tmp_path / "out")]
        + ["--approval-timeout-minutes", "0"],
        transport=recording_transport(responses, sent),
    )

    written = json.loads((tmp_path / "out" / "report.json").read_text())
    assert (code, written["verdict"], written["failure"]) == (1, "failed", stopped)
    assert {request.method for request in sent if request.url.host == "api.test"} <= {
        "GET",
        "POST",
    }
    assert [request.url.path for request in sent if request.method == "POST"] == ["/ventures"]


@pytest.mark.parametrize(
    ("content", "status"),
    [
        (None, "not_verified"),
        ("passed", "passed"),
        ("failed", "failed"),
        ("skipped", "not_verified"),
        ("not json", "not_verified"),
    ],
)
def test_ui_check_passes_only_on_supplied_passing_results(
    tmp_path: Path, content: str | None, status: str
) -> None:
    results = None
    if content == "not json":
        results = tmp_path / "ui.json"
        results.write_text(content)
    elif content is not None:
        results = ui_results(tmp_path / "ui.json", content)

    check = ui_check(results)

    assert check.status == status
    assert "jsdom, not a real browser" in check.note
