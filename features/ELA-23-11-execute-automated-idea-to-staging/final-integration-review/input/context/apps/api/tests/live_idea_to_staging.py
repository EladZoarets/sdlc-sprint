"""Opt-in live run of one idea against a running API. pytest never collects this file.

    cd apps/api && uv run python tests/live_idea_to_staging.py --live --api-url http://127.0.0.1:3001

It spends model money, creates GitHub repositories and Linear issues and builds generated code.
It only reads and starts runs: a person makes every decision in the web UI. For the UI check,
pass the file of `vitest run --reporter=json --outputFile=<file>` as --ui-results.
"""

import argparse
import os
import re
import sys
import time
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
from conftest import DatabaseUnderTest
from idea_to_staging import (
    DOCUMENTS,
    REQUIRED_CHECKS,
    Check,
    Evidence,
    PipelineStopped,
    build_report,
    collect_evidence,
    create_idea,
    current_approval,
    latest_artifact,
    response_json,
    run_pipeline,
    write_report,
)
from sqlalchemy import make_url

from agent_workspace_api.settings import Settings

POLL_SECONDS = 5.0
# Above the longest SDLC session the API allows by default.
RUN_TIMEOUT_SECONDS = 5 * 3600
_STARTS = re.compile(r"/ventures(/[^/]+/stages/[a-z_]+/runs)?$")
_PR_URL = re.compile(r"https://github\.com/([\w.-]+/[\w.-]+)/pull/(\d+)")


class RefusedAction(Exception):
    """The live run does not send this request."""


class LiveClient(httpx.Client):
    """Reads, creates the idea and starts runs. Decisions and stage changes are never sent."""

    def send(self, request: httpx.Request, *args: Any, **kwargs: Any) -> httpx.Response:
        path = request.url.path
        if request.method != "GET" and not (request.method == "POST" and _STARTS.search(path)):
            raise RefusedAction(f"{request.method} {path} is not sent by a live run")
        return super().send(request, *args, **kwargs)


def refused_database() -> str | None:
    """Why the configured database must not receive a live run."""
    try:
        url = Settings().database_url.get_secret_value()
        test_url = DatabaseUnderTest().test_database_url.get_secret_value()
        name = make_url(url).database or ""
    except Exception as error:
        # Only the type: the message could hold the database password.
        return f"the database settings could not be read ({type(error).__name__})"
    if url == test_url or name.endswith("_test"):
        return "DATABASE_URL names a test database"
    return None


def await_approval(
    client: httpx.Client,
    venture_id: str,
    kind: str,
    *,
    timeout_seconds: float,
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    """Waits until a person approved the current version. Only reads."""
    stage = f"/ventures/{venture_id}/stages/{kind}"
    deadline = time.monotonic() + timeout_seconds
    while True:
        artifacts = response_json(client.get(f"{stage}/artifacts"))
        approvals = response_json(client.get(f"{stage}/approvals"))
        if current_approval(approvals, latest_artifact(artifacts, DOCUMENTS[kind])):
            return
        if response_json(client.get(stage))["status"] in ("rejected", "cancelled"):
            raise PipelineStopped(kind, "the stage was rejected or cancelled")
        if time.monotonic() >= deadline:
            raise PipelineStopped(kind, "no human approval before the timeout")
        sleep(POLL_SECONDS)


def wait_for_run(
    client: httpx.Client,
    venture_id: str,
    run_id: str,
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    deadline = time.monotonic() + RUN_TIMEOUT_SECONDS
    while True:
        monitor = response_json(client.get(f"/ventures/{venture_id}/run-monitor"))
        runs = [stage["latest_run"] for stage in monitor["stages"] if stage["latest_run"]]
        if any(run["id"] == run_id and run["status"] not in ("queued", "running") for run in runs):
            return
        if time.monotonic() >= deadline:
            raise TimeoutError
        sleep(POLL_SECONDS)


def _pull_request(client: httpx.Client, url: str) -> dict[str, Any] | None:
    """What GitHub says about the PR, or None when it could not be confirmed to exist."""
    match = _PR_URL.fullmatch(url)
    if match is None:
        return None
    token = os.environ.get("GITHUB_TOKEN")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        response = client.get(
            f"https://api.github.com/repos/{match[1]}/pulls/{match[2]}", headers=headers
        )
        body = response.json() if response.status_code == 200 else None
    except (httpx.HTTPError, ValueError):
        return None
    return body if isinstance(body, dict) else None


def _is_run_pull_request(body: dict[str, Any], repo: str | None, head_sha: str | None) -> bool:
    try:
        found = (body["state"], body["base"]["repo"]["full_name"], body["head"]["sha"])
    except (KeyError, TypeError):
        return False
    return found == ("open", repo, head_sha)


def _reachable(url: str, transport: httpx.BaseTransport | None) -> bool:
    try:
        # Only the status is read: the body comes from generated code.
        with (
            httpx.Client(transport=transport, timeout=10, trust_env=False) as client,
            client.stream("GET", url) as response,
        ):
            return response.is_success
    except (httpx.HTTPError, httpx.InvalidURL):
        return False


def _live_check(name: str, passed: bool, evidence: str, note: str) -> Check:
    status = "passed" if passed else "not_verified"
    return Check(name, REQUIRED_CHECKS[name][1], "live", status, evidence, note)


def verify_links(
    evidence: Evidence, transport: httpx.BaseTransport | None = None
) -> tuple[list[Check], frozenset[str]]:
    """The live-only checks, and the URLs that answered."""
    monitor = evidence.monitor or {}
    urls: list[str] = (monitor.get("sdlc") or {}).get("product_prs") or []
    staging = monitor.get("staging") or {}
    repo = (evidence.execution or {}).get("service_repo")

    with httpx.Client(transport=transport, timeout=10) as client:
        found = {url: _pull_request(client, url) for url in urls}
    reached = {url for url, body in found.items() if body is not None}
    matching = bool(urls) and all(
        body is not None and _is_run_pull_request(body, repo, staging.get("head_sha"))
        for body in found.values()
    )
    if matching:
        pr_note = "exists only; the content of the pull request is not verified"
    elif urls and len(reached) == len(urls):
        pr_note = "exists, but is closed, of another repository or not at the deployed head"
    else:
        pr_note = "GitHub did not confirm that the pull request exists"

    url = staging.get("staging_url")
    answered = bool(url) and _reachable(str(url), transport)
    if answered:
        reached.add(str(url))
    checks = [
        _live_check("pr_exists_on_github", matching, ", ".join(urls), pr_note),
        _live_check(
            "staging_url_reachable",
            answered,
            url or "",
            "reachable only; not proof of a working app"
            if answered
            else "the URL did not answer with a 2xx",
        ),
        _live_check(
            "linear_issue_exists", False, "", "not checked: this script has no Linear client"
        ),
    ]
    return checks, frozenset(reached)


def _arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run one idea to staging against a running API.")
    parser.add_argument("--live", action="store_true", help="confirm the real side effects")
    parser.add_argument("--api-url", required=True)
    parser.add_argument("--web-url", default="http://localhost:5173")
    parser.add_argument("--idea-name", default="Idea to staging pilot")
    parser.add_argument("--idea-description", default="A shared checklist web app for small teams.")
    parser.add_argument("--report-dir", type=Path)
    parser.add_argument("--approval-timeout-minutes", type=float, default=60)
    parser.add_argument("--ui-results", type=Path)
    return parser.parse_args(argv)


def main(
    argv: Sequence[str] | None = None,
    *,
    transport: httpx.BaseTransport | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> int:
    args = _arguments(argv)
    if not args.live:
        print("Refusing to run without --live.", file=sys.stderr)
        return 2
    if reason := refused_database():
        print(f"Refusing to run: {reason}.", file=sys.stderr)
        return 3
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    directory = args.report_dir or Path.home() / ".agent-workspace" / "e2e-reports" / timestamp

    venture_id: str | None = None
    stopped: PipelineStopped | None = None
    failure = ""
    with LiveClient(
        base_url=args.api_url, transport=transport, timeout=30, trust_env=False
    ) as client:

        def approve(_: httpx.Client, venture: str, kind: str) -> None:
            link = f"{args.web_url.rstrip('/')}/ventures/{venture}"
            print(f"Waiting for your decision on the {kind} stage: {link}", flush=True)
            timeout = args.approval_timeout_minutes * 60
            await_approval(client, venture, kind, timeout_seconds=timeout, sleep=sleep)

        try:
            venture_id = create_idea(client, args.idea_name, args.idea_description)["id"]
            run_pipeline(
                client,
                venture_id,
                wait=lambda run_id: wait_for_run(client, str(venture_id), run_id, sleep),
                approve=approve,
            )
        except PipelineStopped as error:
            stopped = error
        except (Exception, KeyboardInterrupt) as error:
            failure = f"the run was interrupted by {type(error).__name__}"
        evidence = collect_evidence(client, venture_id)

    live_checks, verified_urls = verify_links(evidence, transport)
    report = build_report(
        evidence,
        "live",
        ui_results=args.ui_results,
        live_checks=live_checks,
        verified_urls=verified_urls,
        stopped=stopped,
        failure=failure,
    )
    write_report(report, directory)
    print(f"Verdict: {report.verdict}. Report: {directory / 'report.md'}")
    return 0 if report.verdict == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
