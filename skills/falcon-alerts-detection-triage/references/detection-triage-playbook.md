# Detection Triage Playbook

## Evidence Matrix

| Question | Primary evidence | Corroboration |
|---|---|---|
| What triggered? | Alerts v2 record | scenario, tactic, technique, objective |
| What executed? | Process and parent fields | NGSIEM process sequence, application inventory |
| What changed? | File, registry, service, task, DLP, or quarantine fields | bounded endpoint telemetry |
| What communicated? | DNS/network fields | destination prevalence, Intelligence, ThreatGraph |
| Did Falcon prevent it? | disposition and response fields | quarantine metadata or follow-on absence |
| Is it already handled? | alert status/comments | searchable case metadata |
| Is it expected? | application inventory and prevalence | owner, change window, signed product |

## Approved Production Tool Set

Use only named search/get operations:

- `falcon_startup_check` in standard mode, or dynamic discovery as described in SKILL.md
- `falcon_search_detections`
- `falcon_search_hosts`, `falcon_get_host_details`
- `falcon_search_applications`
- `falcon_search_ngsiem`
- `falcon_search_cases`, `falcon_get_cases`
- `falcon_search_quarantine_files`, `falcon_get_quarantine_file_details`
- `falcon_search_indicators`, `falcon_get_indicator_details`
- `falcon_get_threatgraph_ran_on` for indicator-value pivots, followed by ThreatGraph vertex or edge reads only when IDs exist

Reject a tool that is not on this list even if its MCP annotation says read-only.

## Response Normalization

- Alerts v2 usually returns one content block containing `{results, pagination}`.
- NGSIEM, host, application, and CAO tools may emit one block per result.
- A successful zero can be `content: []` with `isError: false`.
- A structured API error can appear inside a successful MCP transport response.
- Inspect all blocks and parse each text block independently.
- Do not pass `{type, value}` to ThreatGraph vertex metadata tools. They require vertex IDs; use `falcon_get_threatgraph_ran_on` first.

For related alert sets, page by explicit offset until total is exhausted or a page is empty. Deduplicate composite IDs.

Exact alert lookup rules:

- Use `composite_id` only with the complete tenant-prefixed value returned in that field.
- Treat the shorter `id` field as a display/API entity ID, not a `composite_id` value.
- Do not trust `q` to narrow exact IDs without checking `pagination.total` and every returned ID.
- When only `id` is available, use exact AID, alert name, and a tight activity-time range, then verify `id` in the returned records.

## Time Rules

- Use alert activity `timestamp` for scope.
- Preserve `created_timestamp` and underlying event timestamps separately.
- Use UTC throughout.
- Start with a one-hour window centered on the activity.
- Expand only when a hypothesis requires it.
- Convert `process_start_time` from epoch and open a separate narrow window when a long-running process started before the alert window.

## Disposition Rules

### True Positive - Malicious

Require malicious behavior plus independent support, such as malicious Intelligence, rare execution with credential access, persistence, lateral movement, or a correlated multi-stage sequence.

### True Positive - Policy Or Control Violation

Use when the activity occurred and violates policy even if malicious intent is absent, such as classified data egress, unapproved RMM, or prohibited software.

### Benign True Positive

Use when the analytic correctly recognized behavior but the activity is authorized and expected. Preserve the evidence and owner validation.

### False Positive / Tuning Candidate

Require stable application identity and repeatable benign context. Tune narrowly by verified vendor, signature, path, hash/version, parent, and destination. Never suppress by generic process name alone.

### Inconclusive

Use when authorization, source logs, process attribution, destination ownership, or event content is missing. State the exact evidence needed to resolve it.

## Confidence Model

| Confidence | Requirement |
|---|---|
| High | Multiple independent sources support the same interpretation |
| Medium | Strong Falcon sequence but one material context item is missing |
| Low | Single analytic, incomplete process attribution, or unresolved ownership |

Assign confidence separately to activity and intent.

## Triage Report Skeleton

```markdown
# Falcon Detection Triage

## Executive Disposition
## Alert And Scope
## Evidence Timeline
## Endpoint And Application Context
## Intelligence, ThreatGraph, Case, And Quarantine Context
## Competing Explanations
## Severity, Confidence, And Disposition
## Recommended Next Actions
## Coverage Gaps
## Production Safety Record
```

The safety record must list tools used and state `Mutating actions executed: none`.
