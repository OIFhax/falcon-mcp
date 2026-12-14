# Containment And Recovery Playbook

## Approved Production Tool Set

Use only named read operations:

- `falcon_startup_check` in standard mode, or dynamic discovery as described in SKILL.md
- `falcon_search_detections`
- `falcon_search_hosts`, `falcon_get_host_details`
- `falcon_search_applications`
- `falcon_search_ngsiem`
- `falcon_search_cases`, `falcon_get_cases`
- quarantine search/details/aggregate operations
- prevention, response, sensor-update, and device-control policy search/details operations
- Data Protection policy search/details operations
- `falcon_search_zta_combined_assessments`, `falcon_get_zta_assessment_details`
- Intelligence reads and `falcon_get_threatgraph_ran_on` for indicator-value pivots; use ThreatGraph vertex/edge reads only after IDs exist

Reject any tool outside the allowlist even when its annotation says read-only.

## Containment Decision Matrix

| Condition | Recommendation | Evidence threshold |
|---|---|---|
| Active malware, destructive behavior, or lateral movement | Immediate containment | Direct activity plus affected AID |
| Confirmed credential theft or privileged compromise | Identity and endpoint containment | Validated identity plus endpoint/session evidence |
| Ongoing sensitive-data transfer | Channel and endpoint containment | Event-level egress or DLP plus ownership failure |
| High-confidence threat on critical system | Conditional containment | Incident commander approval and dependency plan |
| Historical prevented alert with no follow-on | Enhanced monitoring | Prevention confirmed and clean bounded follow-up |
| Stable approved application false positive | No containment | Owner validation plus application and prevalence evidence |
| Incomplete evidence | No destructive action yet | Collect missing evidence first |

Critical severity is not an independent containment criterion. For DLP, distinguish a completed historical transfer from active egress and prefer an identity, application, or data-channel control over endpoint isolation when it contains the same risk with less impact.

## Read-Only Interpretation Rules

- Treat host `device_policies` applied IDs as the primary evidence of effective assignment, then retrieve exact policy details.
- Policy-member searches require a policy ID in practice and can omit inherited or implicit assignments. List policies only to discover IDs; never infer effective membership from policy inventory alone.
- Treat a missing or null network-containment field as `not reported`, not `uncontained`.
- Treat `response_action: not_covered` as the historical policy result for that event, not proof that egress is still active.
- Treat Zero Trust findings as posture context, not corroborating incident activity, and disclose result caps.
- Use `falcon_get_threatgraph_ran_on` for `{type, value}` pivots. Vertex metadata tools require vertex IDs.

## Action Record

| Field | Required value |
|---|---|
| Action | Plain-language action |
| Target | Exact AID, identity, hash, domain, or policy object |
| State | Recommended, approved, or executed |
| Owner | Team or named role |
| Approver | Incident commander, system owner, IAM, Legal, or change authority |
| Prerequisites | Evidence and dependency checks |
| Expected effect | Risk reduction |
| Business impact | Service or user impact |
| Rollback | Exact reversal criteria and owner |
| Validation | Observable success condition |
| Evidence retained | Alert, event, file/hash, logs, or case reference |

Production validation must leave every action in `recommended` state.

## Staged Response

### Evidence Preservation

- Preserve alert IDs, event IDs, UTC timeline, AIDs, hashes, and policy state.
- Record current sensor, network, containment, and quarantine state.
- Identify volatile evidence that would be lost after reboot, isolation, or process termination.
- Obtain approval before any acquisition that initializes RTR or retrieves content.

### Containment

- Choose endpoint, identity, network, application, or data-channel containment based on the active threat.
- Scope to exact entities.
- Record dependency and business-impact checks.
- Prepare rollback before execution.

### Eradication

- Remove malicious persistence and artifacts.
- Patch exploited vulnerabilities.
- Remove unauthorized software.
- Rotate exposed credentials and tokens.
- Apply approved indicators or exclusions only after validation.

### Recovery

- Confirm healthy sensor and policy state.
- Validate application and business service function.
- Restore access in stages.
- Monitor exact indicators and behaviors for a defined window.
- Close only after owner and incident commander approval.

## Future Controlled-System Validation Backlog

Mark every item `UNTESTED - CONTROLLED SYSTEM REQUIRED`:

1. Contain and lift containment on a disposable endpoint.
2. Initialize RTR and validate read-only command restrictions.
3. Collect a benign test file and verify chain of custody.
4. Terminate a benign test process and confirm telemetry.
5. Delete a benign test artifact and validate rollback limitations.
6. Quarantine, release, and delete a benign test record.
7. Update and restore a test alert's status, comment, assignment, and tags.
8. Create a test case and attach benign alert/event evidence.
9. Create, enforce, and remove a benign test IOC.
10. Change and restore a lab policy, exclusion, and precedence.

## Recovery Exit Criteria

- No active malicious process, persistence, or communication.
- Credentials and tokens exposed by the incident are rotated.
- Relevant vulnerabilities or unauthorized software are remediated.
- Sensor is healthy and recently seen.
- Expected policies are applied.
- Business owner validates service function.
- Monitoring window completes without recurrence.
- Rollback artifacts and evidence remain available.

## Safety Ledger Skeleton

```markdown
## Production Safety Ledger

| Category | Recommended | Approved | Executed |
|---|---|---|---|
| Host containment | ... | No | None |
| RTR | ... | No | None |
| Process/file action | ... | No | None |
| Alert/case update | ... | No | None |
| IOC/policy change | ... | No | None |
```
