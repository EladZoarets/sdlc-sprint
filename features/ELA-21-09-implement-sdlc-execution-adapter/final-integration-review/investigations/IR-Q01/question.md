# Investigation IR-Q01

## Question

During /dev-sdlc:plan --auto, /dev-sdlc:run --no-merge or /dev-sdlc:review, does dev-sdlc 5.4.0 push to, or merge a pull request into, the main branch of the configured sprint repository (for example via push_plan.py or sprint_merge.py)? If it does, check_merges' sprint base_shas comparison turns every real run into sdlc.unexpected_merge, or the gh shim refuses the merge and the session fails.

## Files named

- `dev-sdlc/scripts/gitops/push_plan.py`
- `dev-sdlc/scripts/run/sprint_merge.py`
- `agent-workspace/apps/api/src/agent_workspace_api/sdlc.py`

## Symbols named

- `gh`
- `sprint_merge`
- `check_merges`
- `base_shas`

## Why the bounded bundle could not answer this

The adapter treats any move of <slug>-sprint main after provisioning as a merge (sdlc.py check_merges, test_detected_merge_fails_the_run[sprint_main]), and plan assumption A-01 records that sprint_merge.py invokes gh. The plugin source is outside the service repo and the bundle, so whether the plugin legitimately advances sprint main under --no-merge cannot be answered here.

## Named files that could not be copied into this bundle

- `dev-sdlc/scripts/gitops/push_plan.py`
- `dev-sdlc/scripts/run/sprint_merge.py`
- `agent-workspace/apps/api/src/agent_workspace_api/sdlc.py`
