import json
import logging
import uuid
from collections.abc import Callable
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker
from test_ventures_api import create, statuses
from test_worker import artifacts, load_run, queue
from test_workflow_api import decide, error_of, events, force_status, start

from agent_workspace_api.models import Approval, Artifact, RunStatus, StageKind, Venture
from agent_workspace_api.research import (
    Citation,
    VentureInput,
    build_report,
    make_executor,
)
from agent_workspace_api.settings import Settings
from agent_workspace_api.worker import (
    PermanentExecutorError,
    process_next_job,
    stub_executor,
)

SessionFactory = sessionmaker[Session]
Handler = Callable[[httpx.Request], httpx.Response]

KEY = "sk-test-key-marker"
SOURCE_A = "https://example.com/a"
SOURCE_B = "https://example.com/b"
NO_SOURCES = "No web sources were returned for this run."


def model_output(**changes: Any) -> dict[str, Any]:
    output: dict[str, Any] = {
        "competitors": [
            {
                "name": "Initech",
                "summary": "Sells it",
                "source_urls": [SOURCE_A],
                "uncertainty": None,
            }
        ],
        "customer_hypotheses": [
            {"statement": "Teams pay", "source_urls": [SOURCE_B], "uncertainty": "Few data"}
        ],
        "risks": [
            {"statement": "Churn", "severity": "high", "source_urls": [], "uncertainty": None}
        ],
        "recommendation": {
            "decision": "go",
            "rationale": "Demand",
            "source_urls": [SOURCE_A],
            "uncertainty": None,
        },
        "missing_data": [],
    }
    return output | changes


def completion(content: str | None = None, urls: tuple[str, ...] = (SOURCE_A, SOURCE_B)) -> Handler:
    body = {
        "choices": [
            {
                "message": {
                    "content": json.dumps(model_output()) if content is None else content,
                    "annotations": [
                        {"type": "url_citation", "url_citation": {"url": url, "title": "Page"}}
                        for url in urls
                    ],
                }
            }
        ]
    }
    return lambda request: httpx.Response(200, json=body)


def research_settings(database_url: SecretStr, **changes: Any) -> Settings:
    values: dict[str, Any] = {"openrouter_api_key": SecretStr(KEY), "worker_enabled": False}
    return Settings(database_url=database_url, **(values | changes))


@pytest.fixture
def settings(database_url: SecretStr) -> Settings:
    return research_settings(database_url)


def run_job(
    session_factory: SessionFactory, settings: Settings, handler: Handler
) -> uuid.UUID | None:
    executor = make_executor(settings, session_factory, httpx.MockTransport(handler))
    return process_next_job(session_factory, executor, settings)


def stored_report(session_factory: SessionFactory) -> dict[str, Any]:
    [artifact] = artifacts(session_factory)
    report: dict[str, Any] = json.loads(artifact.content or "")
    return report


def report_for(
    output: dict[str, Any], urls: tuple[str, ...], venture: VentureInput | None = None
) -> dict[str, Any]:
    return build_report(
        uuid.uuid4(),
        venture or VentureInput("Acme", None),
        json.dumps(output),
        [Citation(url, "Page") for url in urls],
        "model-x",
    )


def items_of(report: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        *report["competitors"],
        *report["customer_hypotheses"],
        *report["risks"],
        report["recommendation"],
    ]


def test_research_success_persists_report_and_awaits_approval(
    client: TestClient, session_factory: SessionFactory, settings: Settings
) -> None:
    venture_id, run_id = queue(client)

    assert run_job(session_factory, settings, completion()) == run_id

    run = load_run(session_factory, run_id)
    assert (run.status, run.attempt, run.error_code) == (RunStatus.SUCCEEDED, 1, None)
    assert statuses(client, venture_id)["research"] == "awaiting_approval"
    [artifact] = artifacts(session_factory)
    assert (artifact.run_id, artifact.kind) == (run_id, "market_research")
    assert artifact.title == "Market research: Acme"
    report = stored_report(session_factory)
    assert (report["schema_version"], report["run_id"]) == (1, str(run_id))
    assert (report["model"], report["input"]["name"]) == (settings.research_model, "Acme")
    assert report["competitors"][0]["name"] == "Initech"
    assert report["customer_hypotheses"][0]["statement"] == "Teams pay"
    assert report["risks"][0]["severity"] == "high"
    assert report["recommendation"]["decision"] == "go"
    assert report["sources"] == [
        {"url": SOURCE_A, "title": "Page"},
        {"url": SOURCE_B, "title": "Page"},
    ]


def test_research_request_shape(
    client: TestClient, session_factory: SessionFactory, settings: Settings
) -> None:
    create(client)
    venture_id = client.post("/ventures", json={"name": "Globex", "description": "Rockets"})
    assert start(client, venture_id.json()["id"], "research").status_code == 202
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return completion()(request)

    run_job(session_factory, settings, handler)

    [request] = seen
    assert (request.method, str(request.url)) == (
        "POST",
        "https://openrouter.ai/api/v1/chat/completions",
    )
    assert request.headers["authorization"] == f"Bearer {KEY}"
    assert request.headers["content-type"] == "application/json"
    body = json.loads(request.content)
    assert body["model"] == settings.research_model
    assert json.loads(body["messages"][1]["content"]) == {
        "name": "Globex",
        "description": "Rockets",
    }
    assert body["plugins"][0]["id"] == "web"
    assert body["plugins"][0]["engine"] == "exa"
    assert body["plugins"][0]["max_results"] == settings.research_max_search_results
    assert body["max_tokens"] == settings.research_max_output_tokens
    assert body["response_format"]["type"] == "json_schema"
    schema = body["response_format"]["json_schema"]
    assert json.dumps(schema["schema"]) in body["messages"][0]["content"]
    assert (schema["name"], schema["strict"]) == ("market_research", True)
    for part in (schema["schema"], *schema["schema"]["$defs"].values()):
        assert part["additionalProperties"] is False
        assert sorted(part["required"]) == sorted(part["properties"])


def test_research_resends_without_response_format_after_400(
    client: TestClient, session_factory: SessionFactory, settings: Settings
) -> None:
    _, run_id = queue(client)
    bodies: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(json.loads(request.content))
        if "response_format" in bodies[-1]:
            return httpx.Response(400, json={})
        return completion()(request)

    run_job(session_factory, settings, handler)

    first, second = bodies
    assert second == {key: value for key, value in first.items() if key != "response_format"}
    run = load_run(session_factory, run_id)
    assert (run.status, run.attempt, run.error_code) == (RunStatus.SUCCEEDED, 1, None)


@pytest.mark.parametrize("template", ["```json\n{}\n```", "```\n{}\n```", "\n ```JSON\n{}\n``` \n"])
def test_research_accepts_fenced_answer(template: str) -> None:
    output = model_output(missing_data=["Run ``` to see"])
    content = template.replace("{}", json.dumps(output))

    report = build_report(uuid.uuid4(), VentureInput("Acme", None), content, [], "model-x")

    assert report["missing_data"][0] == "Run ``` to see"
    assert report["competitors"][0]["name"] == "Initech"


def test_research_handles_missing_venture_description(
    client: TestClient, session_factory: SessionFactory, settings: Settings
) -> None:
    _, run_id = queue(client)
    with session_factory.begin() as session:
        session.scalars(select(Venture)).one().description = None

    run_job(session_factory, settings, completion())

    assert load_run(session_factory, run_id).status == RunStatus.SUCCEEDED
    assert stored_report(session_factory)["input"] == {"name": "Acme", "description": None}


def test_research_long_venture_name_truncates_title(
    client: TestClient, session_factory: SessionFactory, settings: Settings
) -> None:
    _, run_id = queue(client)
    with session_factory.begin() as session:
        session.scalars(select(Venture)).one().name = "n" * 200

    run_job(session_factory, settings, completion())

    assert load_run(session_factory, run_id).status == RunStatus.SUCCEEDED
    [artifact] = artifacts(session_factory)
    assert artifact.title == ("Market research: " + "n" * 200)[:200]


def test_research_caps_oversized_model_output() -> None:
    urls = tuple(f"https://example.com/{number}" for number in range(12))
    competitor: dict[str, Any] = {
        "name": "x" * 2001,
        "summary": "s",
        "source_urls": list(urls),
        "uncertainty": "u" * 2001,
    }
    output = model_output(competitors=[competitor] * 11, missing_data=["m"] * 11)

    report = report_for(output, urls)

    assert len(report["competitors"]) == 10
    first = report["competitors"][0]
    assert (len(first["name"]), len(first["uncertainty"])) == (2000, 2000)
    assert first["source_urls"] == list(urls[:10])
    assert report["missing_data"] == ["m"] * 10


def test_research_strips_nul_characters(
    client: TestClient, session_factory: SessionFactory, settings: Settings
) -> None:
    direct = report_for(
        model_output(missing_data=["a\x00b"]),
        (SOURCE_A,),
        VentureInput("Ac\x00me", "De\x00sc"),
    )
    assert direct["input"] == {"name": "Acme", "description": "Desc"}
    assert direct["missing_data"] == ["ab"]

    _, run_id = queue(client)
    competitor: dict[str, Any] = {
        "name": "In\x00itech",
        "summary": "\x00",
        "source_urls": [],
        "uncertainty": None,
    }
    content = json.dumps(model_output(competitors=[competitor]))

    run_job(session_factory, settings, completion(content, ("https://example.com/\x00a",)))

    assert load_run(session_factory, run_id).status == RunStatus.SUCCEEDED
    report = stored_report(session_factory)
    assert report["competitors"][0]["name"] == "Initech"
    assert report["sources"][0]["url"] == SOURCE_A
    assert "\\u0000" not in (artifacts(session_factory)[0].content or "")


def test_research_drops_uncited_urls_and_marks_unverified() -> None:
    invented = "https://invented.example.com"
    output = model_output(
        competitors=[
            {"name": "A", "summary": "s", "source_urls": [SOURCE_A, invented], "uncertainty": None}
        ],
        risks=[
            {"statement": "r", "severity": "low", "source_urls": [invented], "uncertainty": None}
        ],
    )

    report = report_for(output, (SOURCE_A,))

    cited, uncited = report["competitors"][0], report["risks"][0]
    assert (cited["source_urls"], cited["verified"]) == ([SOURCE_A], True)
    assert (uncited["source_urls"], uncited["verified"]) == ([], False)
    assert invented not in json.dumps(report)


def test_research_no_citations_marks_all_unverified() -> None:
    report = report_for(model_output(), ())

    assert [(item["verified"], item["source_urls"]) for item in items_of(report)] == [
        (False, [])
    ] * 4
    assert NO_SOURCES in report["missing_data"]
    assert report["sources"] == []


def test_research_rejects_non_http_citation() -> None:
    bad = (
        "javascript:alert(1)",
        "ftp://example.com/file",
        "https://example.com/" + "p" * 2000,
    )
    output = model_output(
        competitors=[{"name": "A", "summary": "s", "source_urls": list(bad), "uncertainty": None}]
    )

    report = report_for(output, (*bad, SOURCE_A))

    assert [source["url"] for source in report["sources"]] == [SOURCE_A]
    assert report["competitors"][0]["verified"] is False


def test_research_citation_matching_normalizes_and_deduplicates() -> None:
    output = model_output(
        competitors=[
            {
                "name": "A",
                "summary": "s",
                "source_urls": [f" {SOURCE_A}/ ", SOURCE_A, SOURCE_B],
                "uncertainty": None,
            }
        ]
    )

    report = report_for(output, (SOURCE_A, f"{SOURCE_A}/", SOURCE_A, f" {SOURCE_B}/ "))

    assert [source["url"] for source in report["sources"]] == [SOURCE_A, f"{SOURCE_B}/"]
    assert report["competitors"][0]["source_urls"] == [SOURCE_A, f"{SOURCE_B}/"]
    assert report["competitors"][0]["verified"] is True


def test_research_empty_sections_are_reported_as_missing() -> None:
    output = model_output(
        competitors=[], customer_hypotheses=[], risks=[], missing_data=["No pricing data"]
    )
    output["recommendation"]["uncertainty"] = "Thin evidence"

    report = report_for(output, (SOURCE_A,))

    assert report["missing_data"] == [
        "No pricing data",
        "No competitors identified.",
        "No customer hypotheses identified.",
        "No risks identified.",
    ]
    assert report["recommendation"]["uncertainty"] == "Thin evidence"


def test_research_rerun_keeps_prior_report_version(
    client: TestClient, session_factory: SessionFactory, settings: Settings
) -> None:
    venture_id, first_run = queue(client)
    run_job(session_factory, settings, completion())
    [first] = artifacts(session_factory)
    assert decide(client, venture_id, "research", "reject").status_code == 200
    second_run = uuid.UUID(start(client, venture_id, "research").json()["id"])

    run_job(session_factory, settings, completion(urls=()))

    with session_factory() as session:
        stored = {item.run_id: item.content for item in session.scalars(select(Artifact))}
    assert set(stored) == {first_run, second_run}
    assert stored[first_run] == first.content


@pytest.mark.parametrize("key", [None, "", "   "])
def test_research_without_key_fails_permanently(
    client: TestClient,
    session_factory: SessionFactory,
    database_url: SecretStr,
    key: str | None,
) -> None:
    settings = research_settings(
        database_url, openrouter_api_key=None if key is None else SecretStr(key)
    )
    venture_id, run_id = queue(client)
    called: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        called.append(request)
        return completion()(request)

    run_job(session_factory, settings, handler)

    run = load_run(session_factory, run_id)
    assert (run.status, run.attempt, run.error_code) == (
        RunStatus.FAILED,
        1,
        "research.not_configured",
    )
    assert run.error_message == "OPENROUTER_API_KEY is not set, so research cannot run."
    assert statuses(client, venture_id)["research"] == "failed"
    assert artifacts(session_factory) == []
    assert called == []


@pytest.mark.parametrize("status", [400, 401, 402, 403, 404])
def test_research_provider_401_fails_permanently(
    client: TestClient, session_factory: SessionFactory, settings: Settings, status: int
) -> None:
    venture_id, run_id = queue(client)
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(status, json={})

    run_job(session_factory, settings, handler)

    assert len(requests) == (2 if status == 400 else 1)
    run = load_run(session_factory, run_id)
    assert (run.status, run.attempt, run.error_code) == (
        RunStatus.FAILED,
        1,
        "research.provider_rejected",
    )
    assert statuses(client, venture_id)["research"] == "failed"


def timeout(request: httpx.Request) -> httpx.Response:
    raise httpx.ReadTimeout("slow", request=request)


def disconnect(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("down", request=request)


@pytest.mark.parametrize(
    "handler",
    [
        lambda request: httpx.Response(408),
        lambda request: httpx.Response(429),
        lambda request: httpx.Response(500),
        timeout,
        disconnect,
        lambda request: httpx.Response(200, json={"error": {"message": "overloaded"}}),
        lambda request: httpx.Response(200, json={"choices": []}),
        lambda request: httpx.Response(200, text="not json"),
    ],
)
def test_research_provider_500_and_timeout_are_retried(
    client: TestClient, session_factory: SessionFactory, settings: Settings, handler: Handler
) -> None:
    venture_id, run_id = queue(client)

    run_job(session_factory, settings, handler)

    run = load_run(session_factory, run_id)
    assert (run.status, run.attempt) == (RunStatus.QUEUED, 1)
    assert run.error_code == "executor.ResearchProviderError"

    for _ in range(settings.run_max_attempts - 1):
        run_job(session_factory, settings, handler)

    run = load_run(session_factory, run_id)
    assert (run.status, run.attempt) == (RunStatus.FAILED, settings.run_max_attempts)
    assert statuses(client, venture_id)["research"] == "failed"


@pytest.mark.parametrize(
    "content",
    ["not json", "{}", "", json.dumps(model_output(recommendation={"decision": "maybe"}))],
)
def test_research_invalid_model_json_is_retried(
    client: TestClient, session_factory: SessionFactory, settings: Settings, content: str
) -> None:
    _, run_id = queue(client)

    run_job(session_factory, settings, completion(content))

    run = load_run(session_factory, run_id)
    assert (run.status, run.attempt, run.error_code) == (
        RunStatus.QUEUED,
        1,
        "executor.ResearchOutputError",
    )
    assert artifacts(session_factory) == []


@pytest.mark.parametrize("status", [401, 500, 200])
def test_research_failure_does_not_leak_key_or_response_body(
    client: TestClient,
    session_factory: SessionFactory,
    settings: Settings,
    caplog: pytest.LogCaptureFixture,
    status: int,
) -> None:
    marker = "provider-body-marker"
    venture_id, run_id = queue(client)

    with caplog.at_level(logging.DEBUG):
        run_job(session_factory, settings, lambda request: httpx.Response(status, text=marker))

    run = load_run(session_factory, run_id)
    assert run.error_code is not None
    exposed = f"{caplog.text}{run.error_code}{run.error_message}{events(client, venture_id)}"
    assert marker not in exposed
    assert KEY not in exposed


def test_research_does_not_follow_redirects(
    client: TestClient, session_factory: SessionFactory, settings: Settings
) -> None:
    _, run_id = queue(client)
    hosts: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        hosts.append(request.url.host)
        return httpx.Response(307, headers={"location": "https://other.example.com/"})

    run_job(session_factory, settings, handler)

    assert hosts == ["openrouter.ai"]
    assert load_run(session_factory, run_id).error_code == "executor.ResearchProviderError"


def test_make_executor_routes_architecture_and_sdlc_stages(
    session_factory: SessionFactory, database_url: SecretStr
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("no model call expected")

    keyless = research_settings(database_url, openrouter_api_key=None)
    executor = make_executor(keyless, session_factory, httpx.MockTransport(handler))
    run_id = uuid.uuid4()

    assert executor(StageKind.STAGING, run_id) == stub_executor(StageKind.STAGING, run_id)
    with pytest.raises(PermanentExecutorError) as disabled:
        executor(StageKind.SDLC_RUN, run_id)
    assert disabled.value.code == "sdlc.disabled"
    with pytest.raises(PermanentExecutorError) as refused:
        executor(StageKind.ARCHITECTURE, run_id)
    assert refused.value.code == "architecture.not_configured"


def test_research_gate_and_error_codes_survive_shared_client_extraction(
    client: TestClient, session_factory: SessionFactory, settings: Settings
) -> None:
    venture_id, run_id = queue(client)
    run_job(session_factory, settings, lambda request: httpx.Response(401, json={}))
    assert load_run(session_factory, run_id).error_code == "research.provider_rejected"
    force_status(session_factory, venture_id, "research", "awaiting_approval")
    error_of(decide(client, venture_id, "research", "approve"), 409, "research.report_missing")

    force_status(session_factory, venture_id, "research", "failed")
    assert start(client, venture_id, "research").status_code == 202
    run_job(session_factory, settings, completion())
    assert decide(client, venture_id, "research", "approve").status_code == 200

    [artifact] = artifacts(session_factory)
    with session_factory() as session:
        assert session.scalars(select(Approval.artifact_id)).one() == artifact.id


@pytest.mark.parametrize("timeout_seconds", [100, 101])
def test_settings_rejects_research_timeout_at_or_above_lease(
    database_url: SecretStr, timeout_seconds: int
) -> None:
    with pytest.raises(ValidationError) as refused:
        Settings(
            database_url=database_url,
            openrouter_api_key=SecretStr(KEY),
            run_lease_seconds=100,
            research_timeout_seconds=timeout_seconds,
        )

    assert "research_timeout_seconds" in str(refused.value)
    assert KEY not in str(refused.value)
