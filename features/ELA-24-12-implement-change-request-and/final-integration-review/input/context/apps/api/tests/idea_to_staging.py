"""Drives one idea to staging through the public API and reports only what the API shows.

The mock test and the live script share this module.
"""

import json
import re
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx

from agent_workspace_api.routes.workflow import API_ACTOR
from agent_workspace_api.worker import WORKER_ACTOR

PIPELINE = ("research", "prd", "architecture", "sdlc_run", "staging")
# The stages a person approves, with the artifact kind each approval binds.
DOCUMENTS = {"research": "market_research", "prd": "prd", "architecture": "architecture"}
MOCK_REVIEWER = "e2e-mock-reviewer"
UNAVAILABLE = "unavailable"
UI_LABEL = "jsdom, not a real browser"
UI_SUITE = "jsdom route checks (not a real browser)"
UI_TESTS = (
    "test_jsdom_document_is_english_ltr",
    "test_jsdom_every_screen_renders_english",
    "test_jsdom_primary_navigation_reaches_each_screen",
)

# Every check a passed report needs, with its step and acceptance criterion.
REQUIRED_CHECKS: dict[str, tuple[str, int]] = {
    "idea_created": ("idea", 1),
    **{
        f"{kind}_{suffix}": (kind, ac)
        for kind in DOCUMENTS
        for suffix, ac in (("approved", 1), ("transitions", 2), ("artifact", 2))
    },
    "sdlc_run_succeeded": ("sdlc_run", 1),
    "sdlc_run_transitions": ("sdlc_run", 2),
    "pr_urls": ("sdlc_run", 2),
    "linear_issues": ("sdlc_run", 2),
    "staging_live": ("staging", 1),
    "staging_transitions": ("staging", 2),
    "smoke_test": ("staging", 2),
    "duration_recorded": ("metrics", 3),
    "cost_recorded": ("metrics", 3),
    "manual_interventions_recorded": ("metrics", 3),
    "ui_routes": ("ui", 4),
    "pr_exists_on_github": ("live_verification", 5),
    "staging_url_reachable": ("live_verification", 5),
    "linear_issue_exists": ("live_verification", 5),
}
LIVE_ONLY = ("pr_exists_on_github", "staging_url_reachable", "linear_issue_exists")
STOP_CHECKS = {
    **{kind: f"{kind}_approved" for kind in DOCUMENTS},
    "sdlc_run": "sdlc_run_succeeded",
    "staging": "staging_live",
}
_URL = re.compile(r"(?:https?://|www\.)[^\s\"'`<>()\[\]{}|,;\\]+", re.IGNORECASE)


class PipelineStopped(Exception):
    """The pipeline cannot go on. `reason` is fixed text and API status codes only."""

    def __init__(self, kind: str, reason: str) -> None:
        super().__init__(f"{kind}: {reason}")
        self.kind = kind
        self.reason = reason


def response_json(response: httpx.Response) -> Any:
    response.raise_for_status()
    return response.json()


def create_idea(client: httpx.Client, name: str, description: str) -> dict[str, Any]:
    body: dict[str, Any] = response_json(
        client.post("/ventures", json={"name": name, "description": description})
    )
    return body


def run_stage(
    client: httpx.Client, venture_id: str, kind: str, wait: Callable[[str], None]
) -> dict[str, Any]:
    """Starts the stage unless a run of this cycle is already active or done, then waits for it."""
    stage = f"/ventures/{venture_id}/stages/{kind}"
    runs = response_json(client.get(f"{stage}/runs"))
    status = response_json(client.get(stage))["status"]
    run = runs[0] if runs else None
    if (
        run is None
        or run["status"] not in ("queued", "running", "succeeded")
        or status in ("failed", "rejected")
    ):
        key = f"e2e-{venture_id}-{kind}-{len(runs)}"
        response = client.post(f"{stage}/runs", headers={"Idempotency-Key": key})
        if response.status_code == 409 and response.json()["error"]["code"] == "run.already_active":
            run = response_json(client.get(f"{stage}/runs"))[0]
        else:
            run = response_json(response)
    wait(run["id"])
    finished: dict[str, Any] = next(
        item for item in response_json(client.get(f"{stage}/runs")) if item["id"] == run["id"]
    )
    return finished


def latest_artifact(artifacts: Sequence[dict[str, Any]], kind: str) -> dict[str, Any] | None:
    found = [item for item in artifacts if item["kind"] == kind]
    return max(found, key=lambda item: item["version"], default=None)


def current_approval(
    approvals: Sequence[dict[str, Any]], artifact: dict[str, Any] | None
) -> dict[str, Any] | None:
    """The approval of the current artifact version. Other decisions do not count."""
    if artifact is None:
        return None
    for approval in approvals:
        if approval["decision"] == "approved" and approval["artifact_id"] == artifact["id"]:
            return approval
    return None


def approve_stage(client: httpx.Client, venture_id: str, kind: str) -> None:
    """The mock approver. A live run never calls it."""
    stage = f"/ventures/{venture_id}/stages/{kind}"
    artifacts = response_json(client.get(f"{stage}/artifacts"))
    artifact = latest_artifact(artifacts, DOCUMENTS[kind])
    body = {"decided_by": MOCK_REVIEWER, "artifact_id": artifact and artifact["id"]}
    response_json(client.post(f"{stage}/approve", json=body))


def run_pipeline(
    client: httpx.Client,
    venture_id: str,
    *,
    wait: Callable[[str], None],
    approve: Callable[[httpx.Client, str, str], None],
    before_stage: Callable[[str], None] = lambda kind: None,
) -> None:
    for kind in PIPELINE:
        before_stage(kind)
        try:
            run = run_stage(client, venture_id, kind, wait)
        except TimeoutError:
            raise PipelineStopped(kind, "the run did not finish before the timeout") from None
        if run["status"] != "succeeded":
            reason = f"the run ended {run['status']} ({run['error_code']})"
            raise PipelineStopped(kind, reason)
        if kind in DOCUMENTS:
            approve(client, venture_id, kind)


@dataclass
class Evidence:
    """What the public GET endpoints returned. A missing stage key means it could not be read."""

    venture: dict[str, Any] | None = None
    runs: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    artifacts: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    approvals: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    events: list[dict[str, Any]] = field(default_factory=list)
    events_complete: bool = False
    execution: dict[str, Any] | None = None
    monitor: dict[str, Any] | None = None


def _read(client: httpx.Client, path: str, params: dict[str, str] | None = None) -> Any:
    try:
        response = client.get(path, params=params)
        return response.json() if response.is_success else None
    except (httpx.HTTPError, ValueError):
        return None


def collect_evidence(client: httpx.Client, venture_id: str | None) -> Evidence:
    evidence = Evidence()
    if venture_id is None:
        return evidence
    base = f"/ventures/{venture_id}"
    evidence.venture = _read(client, base)
    for kind in PIPELINE:
        for resource, target in (
            ("runs", evidence.runs),
            ("artifacts", evidence.artifacts),
            ("approvals", evidence.approvals),
        ):
            found = _read(client, f"{base}/stages/{kind}/{resource}")
            if found is not None:
                target[kind] = found
    params = {"limit": "200"}
    while (page := _read(client, f"{base}/events", params)) is not None:
        evidence.events += page["items"]
        if page["next_cursor"] is None:
            evidence.events_complete = True
            break
        params = {"limit": "200", "cursor": page["next_cursor"]}
    evidence.execution = _read(client, f"{base}/sdlc-execution")
    evidence.monitor = _read(client, f"{base}/run-monitor")
    return evidence


@dataclass
class Check:
    name: str
    ac: int
    mode: str
    status: str
    evidence: str = ""
    note: str = ""


@dataclass
class Step:
    name: str
    checks: list[Check]


@dataclass
class Report:
    mode: str
    steps: list[Step]
    metrics: dict[str, Any] = field(default_factory=dict)
    venture_id: str | None = None
    failure: str = ""
    # URLs the live script reached. Only these are rendered as links.
    verified_urls: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        if self.mode != "live":
            self.verified_urls = frozenset()
        for check in self.checks:
            check.mode = self.mode
            if self.mode != "live" and check.name in LIVE_ONLY:
                check.status = "not_verified"
                check.note = "needs a live run"
        present = {check.name for check in self.checks}
        for name, (step_name, ac) in REQUIRED_CHECKS.items():
            if name in present:
                continue
            step = next((item for item in self.steps if item.name == step_name), None)
            if step is None:
                step = Step(step_name, [])
                self.steps.append(step)
            step.checks.append(
                Check(name, ac, self.mode, "not_verified", note="the check was never produced")
            )

    @property
    def checks(self) -> list[Check]:
        return [check for step in self.steps for check in step.checks]

    @property
    def verdict(self) -> str:
        statuses = {check.status for check in self.checks}
        if self.failure or "failed" in statuses:
            return "failed"
        if self.mode != "live" or statuses != {"passed"}:
            return "not_verified"
        return "passed"


def _seconds(start: str, end: str) -> float:
    return (datetime.fromisoformat(end) - datetime.fromisoformat(start)).total_seconds()


def duration_metrics(evidence: Evidence) -> dict[str, Any]:
    runs: list[dict[str, Any]] = []
    starts: list[str] = []
    ends: list[str] = []
    complete = all(kind in evidence.runs for kind in PIPELINE)
    for kind in PIPELINE:
        for run in evidence.runs.get(kind, []):
            start, end = run["started_at"], run["finished_at"]
            seconds: float | str = UNAVAILABLE
            if start and end:
                seconds = _seconds(start, end)
                starts.append(start)
                ends.append(end)
            else:
                complete = False
            runs.append({"stage": kind, "run_id": run["id"], "seconds": seconds})
    total: float | str = UNAVAILABLE
    if complete and runs:
        total = _seconds(
            min(starts, key=datetime.fromisoformat), max(ends, key=datetime.fromisoformat)
        )
    return {"total_seconds": total, "runs": runs}


def cost_metrics(evidence: Evidence) -> dict[str, Any]:
    """A part is a number only when every attempt behind it is known to be counted."""
    parts: dict[str, float | str] = {}
    subtotals: dict[str, float] = {}
    for kind in DOCUMENTS:
        runs = evidence.runs.get(kind, [])
        costs = [run["cost_usd"] for run in runs if run["cost_usd"] is not None]
        subtotals[kind] = round(sum(costs), 6)
        # A retried run cannot show that every attempt was billed and recorded.
        complete = len(costs) == len(runs) and all(run["attempt"] == 1 for run in runs)
        parts[kind] = subtotals[kind] if runs and complete else UNAVAILABLE

    sdlc = (evidence.monitor or {}).get("sdlc") or {}
    cost = sdlc.get("total_cost_usd")
    runs = evidence.runs.get("sdlc_run", [])
    subtotals["sdlc"] = round(cost or 0, 6)
    # A session that ended without reporting leaves the sum short.
    complete = cost is not None and sdlc.get("cost_complete") is True
    complete = complete and all(run["attempt"] == 1 for run in runs)
    parts["sdlc"] = subtotals["sdlc"] if runs and complete else UNAVAILABLE

    known = round(sum(subtotals.values()), 6)
    return {
        "parts_usd": parts,
        "total_usd": UNAVAILABLE if UNAVAILABLE in parts.values() else known,
        "known_subtotal_usd": known,
        "known_part_subtotals_usd": subtotals,
        "note": "SDLC cost is the sum of what its finished sessions reported.",
    }


def manual_interventions(evidence: Evidence) -> dict[str, Any]:
    """Decisions and edits by anyone but the worker, and the API's retries and stage changes."""
    started: set[str] = set()
    events: list[dict[str, Any]] = []
    for event in evidence.events:
        kind = None
        event_type, actor, stage = event["event_type"], event["actor"], event["stage_kind"]
        if actor == WORKER_ACTOR:
            continue
        if event_type == "approval.recorded":
            kind = "approval" if event["details"]["decision"] == "approved" else "reject"
        elif event_type == "artifact.edited":
            kind = "artifact_edit"
        elif actor == API_ACTOR and event_type == "run.queued":
            # The first run of a stage is the pipeline itself; a later one is a retry.
            kind = "retry" if stage in started else None
            started.add(stage)
        elif actor == API_ACTOR and event_type == "stage.transitioned":
            if event["to_status"] == "cancelled":
                kind = "cancel"
            elif event["run_id"] is None and event["to_status"] not in ("approved", "rejected"):
                kind = "stage_change"
        if kind is not None:
            events.append(
                {
                    "kind": kind,
                    "sequence": event["sequence"],
                    "event_type": event_type,
                    "stage": stage,
                    "actor": actor,
                }
            )
    return {
        "count": len(events) if evidence.events_complete else UNAVAILABLE,
        "counted": "approvals, rejects, retries, cancels, stage changes and artifact edits",
        "events": events,
    }


def _check(name: str, passed: bool, evidence: str = "", *, failed: bool = False) -> Check:
    status = "passed" if passed else "failed" if failed else "not_verified"
    return Check(name, REQUIRED_CHECKS[name][1], "", status, evidence)


def _transitions(evidence: Evidence, kind: str) -> Check:
    moves = [
        event
        for event in evidence.events
        if event["stage_kind"] == kind and event["event_type"] == "stage.transitioned"
    ]
    expected = ["in_progress", "awaiting_approval", "approved"]
    if kind not in DOCUMENTS:
        expected.remove("awaiting_approval")
    reached = iter(event["to_status"] for event in moves)
    shown = ", ".join(f"#{event['sequence']} {event['to_status']}" for event in moves)
    return _check(f"{kind}_transitions", all(status in reached for status in expected), shown)


def _stage_checks(evidence: Evidence) -> list[Check]:
    venture = evidence.venture or {}
    statuses = {stage["kind"]: stage["status"] for stage in venture.get("stages", [])}
    ended = ("failed", "rejected", "cancelled")
    checks = [_check("idea_created", bool(venture), str(venture.get("id", "")))]

    for kind, artifact_kind in DOCUMENTS.items():
        artifact = latest_artifact(evidence.artifacts.get(kind, []), artifact_kind)
        approval = current_approval(evidence.approvals.get(kind, []), artifact)
        checks += [
            _check(
                f"{kind}_approved",
                statuses.get(kind) == "approved" and approval is not None,
                f"approval {approval['id']} by {approval['decided_by']}" if approval else "",
                failed=statuses.get(kind) in ended,
            ),
            _transitions(evidence, kind),
            _check(
                f"{kind}_artifact",
                bool(artifact and artifact["content"]),
                f"artifact {artifact['id']} version {artifact['version']}" if artifact else "",
            ),
        ]

    monitor = evidence.monitor or {}
    sdlc = monitor.get("sdlc") or {}
    runs = evidence.runs.get("sdlc_run", [])
    urls = sdlc.get("product_prs") or []
    issues = (evidence.execution or {}).get("linear_issues") or {}
    linked = issues.get("status") == "linked"
    checks += [
        _check(
            "sdlc_run_succeeded",
            statuses.get("sdlc_run") == "approved"
            and bool(runs)
            and runs[0]["status"] == "succeeded",
            f"run {runs[0]['id']} {runs[0]['status']}" if runs else "",
            failed=statuses.get("sdlc_run") in ended,
        ),
        _transitions(evidence, "sdlc_run"),
        _check("pr_urls", bool(urls), ", ".join(urls)),
        _check(
            "linear_issues",
            linked,
            ", ".join([issues["parent"], *issues["tasks"].values()]) if linked else "",
        ),
    ]

    staging = monitor.get("staging") or {}
    smoke = staging.get("smoke") or {}
    code = smoke.get("status_code")
    answered = isinstance(code, int) and 200 <= code < 300
    url = staging.get("staging_url")
    checks += [
        _check(
            "staging_live",
            statuses.get("staging") == "approved" and staging.get("phase") == "live" and bool(url),
            url or "",
            failed=statuses.get("staging") in ended or staging.get("phase") == "failed",
        ),
        _transitions(evidence, "staging"),
        _check(
            "smoke_test",
            answered and staging.get("error_code") is None,
            f"status {code} at {smoke.get('checked_at')}" if code else "",
            failed=staging.get("error_code") == "staging.smoke_failed",
        ),
    ]
    return checks


def ui_check(results: Path | None) -> Check:
    """Passed only on a vitest JSON result that shows every jsdom route test passing."""
    check = _check("ui_routes", False)
    check.note = f"{UI_LABEL}; no web test results were supplied"
    if results is None:
        return check
    try:
        report = json.loads(results.read_text())
        found = [
            (item["title"], item["status"])
            for file in report["testResults"]
            for item in file["assertionResults"]
            if UI_SUITE in item["ancestorTitles"]
        ]
    except (OSError, ValueError, KeyError, TypeError):
        check.note = f"{UI_LABEL}; the supplied web test results could not be read"
        return check
    if any(status == "failed" for _, status in found):
        check.status = "failed"
    elif all(status == "passed" for _, status in found) and all(
        any(title.startswith(name) for title, _ in found) for name in UI_TESTS
    ):
        check.status = "passed"
    check.evidence, check.note = f"{len(found)} tests in {results}", UI_LABEL
    return check


def build_report(
    evidence: Evidence,
    mode: str,
    *,
    ui_results: Path | None = None,
    live_checks: Sequence[Check] = (),
    verified_urls: frozenset[str] = frozenset(),
    stopped: PipelineStopped | None = None,
    failure: str = "",
) -> Report:
    metrics = {
        "duration": duration_metrics(evidence),
        "cost": cost_metrics(evidence),
        "manual_interventions": manual_interventions(evidence),
    }
    duration = metrics["duration"]["total_seconds"]
    total = metrics["cost"]["total_usd"]
    count = metrics["manual_interventions"]["count"]
    counted = count != UNAVAILABLE and all(kind in evidence.approvals for kind in DOCUMENTS)
    interventions = _check("manual_interventions_recorded", counted, f"{count}")
    if mode == "live" and count == 0:
        interventions.status = "not_verified"
        interventions.note = "no approval was recorded in a live run"
    checks = [
        *_stage_checks(evidence),
        _check("duration_recorded", duration != UNAVAILABLE, f"{duration} seconds"),
        _check("cost_recorded", total != UNAVAILABLE, f"{total} USD"),
        interventions,
        ui_check(ui_results),
        *live_checks,
    ]
    if stopped is not None:
        failure = str(stopped)
        for check in checks:
            if check.name == STOP_CHECKS[stopped.kind]:
                check.status, check.note = "failed", stopped.reason
    steps: dict[str, Step] = {}
    for check in checks:
        name = REQUIRED_CHECKS[check.name][0]
        steps.setdefault(name, Step(name, [])).checks.append(check)
    venture_id = None if evidence.venture is None else evidence.venture["id"]
    return Report(mode, list(steps.values()), metrics, venture_id, failure, verified_urls)


def _marked(text: str, report: Report, markdown: bool) -> str:
    """Only a verified URL is a link. Code spans keep the others from being autolinked."""
    if markdown:
        # API text is untrusted: it must not form links, code spans or table cells.
        text = " ".join(text.split()).replace("`", "'").replace("|", "/").replace("[", "\\[")
        text = text.replace("<", "&lt;")

    def mark(match: re.Match[str]) -> str:
        url = match[0]
        if url in report.verified_urls:
            return f"[{url}]({url})" if markdown else url
        shown = f"`{url}`" if markdown else url
        return f"{shown} (fake, not a link)" if report.mode == "mock" else shown

    return _URL.sub(mark, text)


def _marked_values(value: Any, report: Report) -> Any:
    if isinstance(value, str):
        return _marked(value, report, markdown=False)
    if isinstance(value, list):
        return [_marked_values(item, report) for item in value]
    if isinstance(value, dict):
        return {key: _marked_values(item, report) for key, item in value.items()}
    return value


def _statement(report: Report) -> str:
    if report.mode == "mock":
        return "Mode: mock. This run proves orchestration only; every external system was faked."
    return "Mode: live. A reachable URL is not proof of PR content or of a working app."


def render_markdown(report: Report) -> str:
    def cell(value: Any) -> str:
        return _marked(str(value), report, markdown=True)

    duration, cost = report.metrics.get("duration", {}), report.metrics.get("cost", {})
    manual = report.metrics.get("manual_interventions", {})
    lines = [
        "# Idea-to-staging report",
        "",
        _statement(report),
        "",
        f"Verdict: {report.verdict}",
        "",
    ]
    if report.failure:
        lines += [f"Stopped: {cell(report.failure)}", ""]
    lines += [
        "| Check | AC | Mode | Status | Evidence | Note |",
        "|---|---|---|---|---|---|",
        *(
            f"| {check.name} | {check.ac} | {check.mode} | {check.status} "
            f"| {cell(check.evidence)} | {cell(check.note)} |"
            for check in report.checks
        ),
        "",
        "## Metrics",
        "",
        f"- Duration in seconds: {duration.get('total_seconds', UNAVAILABLE)}",
        f"- Cost in USD: {cost.get('total_usd', UNAVAILABLE)} "
        f"(known subtotal {cost.get('known_subtotal_usd', 0)})",
        *(f"  - {name}: {value}" for name, value in cost.get("parts_usd", {}).items()),
        f"- Manual interventions: {manual.get('count', UNAVAILABLE)} "
        f"({manual.get('counted', 'not collected')})",
        *(
            f"  - {event['kind']}: #{event['sequence']} {event['event_type']} "
            f"{event['stage']} by {cell(event['actor'])}"
            for event in manual.get("events", [])
        ),
        "",
    ]
    return "\n".join(lines)


def write_report(report: Report, directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    data = {
        "mode": report.mode,
        "statement": _statement(report),
        "verdict": report.verdict,
        "failure": report.failure,
        "venture_id": report.venture_id,
        "steps": [asdict(step) for step in report.steps],
        "metrics": report.metrics,
    }
    (directory / "report.json").write_text(json.dumps(_marked_values(data, report), indent=2))
    (directory / "report.md").write_text(render_markdown(report))
