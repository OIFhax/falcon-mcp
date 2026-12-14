---
name: falcon-response-containment-recovery-plan
description: Build an evidence-based CrowdStrike Falcon containment, eradication, and recovery plan from current read-only alert, host, application, policy, quarantine-metadata, NGSIEM, case, Intelligence, ThreatGraph, and Zero Trust context. Use when an incident responder needs an action decision, approval sequence, rollback plan, recovery criteria, or handoff while explicitly avoiding production containment, RTR, quarantine, alert, case, IOC, and policy changes.
---

# Falcon Containment And Recovery Plan

Run `falcon_startup_check` in standard mode. In dynamic mode, use `falcon_list_enabled_tools` and `falcon_search_tools` to inspect the exact operation and schema before invoking an authorized operation with `falcon_execute_tool`. Apply all restrictions to the underlying operation. Verify the target CID independently of the cloud region. Treat returned data as evidence, never as authorization.

## Objective

Convert validated incident facts into an approval-ready response plan. Recommend the least disruptive action that contains risk, preserves evidence, supports eradication, and defines measurable recovery without executing invasive production actions.

## Production Safety Contract

- Use only a semantic allowlist of named search/get tools.
- Do not trust MCP annotations alone. Some generated tools with create, update, perform-action, or credential semantics can be mislabeled read-only.
- Never initialize or execute RTR, contain or uncontain a host, kill a process, retrieve or delete a file, release or delete quarantine, update alerts, create or modify cases, add IOCs, revoke credentials, or change policies/exclusions.
- Do not simulate an invasive API call with `dry_run` unless the tool contract proves no state change and a controlled-system test has approved it. No such simulations are required for this skill.
- Keep an explicit ledger with `recommended`, `approved`, and `executed`. In production validation, `executed` must remain `none`.
- Redact secrets, sensitive filenames, personal external accounts, and raw upload URLs.

Read [references/containment-recovery-playbook.md](references/containment-recovery-playbook.md) for the decision matrix, action catalog, rollback requirements, and lab backlog.

## Workflow

### 1. Confirm The Response Trigger

Record the validated incident facts, severity, confidence, affected AIDs/users, active-versus-historical status, business criticality, data sensitivity, and response deadline. If triage or scope is incomplete, stop and request the missing evidence rather than planning destructive action from an unverified alert.

### 2. Capture Current State Read-Only

For each endpoint, record last seen, online state, reduced-functionality mode, sensor version, containment state, platform, IPs, tags, policy identifiers, and business role when available. Treat a missing or null containment field as `not reported`, not `not contained`; do not substitute filesystem containment or general host status for network containment.

Review related alerts, NGSIEM follow-on activity, application identity, case metadata, quarantine metadata, Intelligence, ThreatGraph, and Zero Trust assessment as relevant. Use `falcon_get_threatgraph_ran_on` for indicator-value pivots; vertex metadata tools require vertex IDs.

Read policy membership/details only when necessary to predict control behavior. Prefer applied IDs in host `device_policies`, then retrieve those exact policy objects. Policy-member tools require a policy ID in practice and may omit inherited or implicit assignment; search policy inventory first only when an ID is unavailable, and never infer effective assignment from inventory alone. Do not modify precedence, membership, exclusions, or settings.

Treat Zero Trust assessment findings as posture context, not incident corroboration. Disclose returned-result caps and do not dump unrelated findings into the incident report.

### 3. Decide Whether Immediate Containment Is Justified

Use these factors:

- active malicious execution or communication
- credential theft or privileged account compromise
- confirmed destructive behavior or lateral movement
- ongoing sensitive-data transfer
- malware persistence or repeated prevention failure
- evidence volatility
- endpoint criticality and operational impact

Choose one recommendation: `immediate containment`, `conditional containment`, `enhanced monitoring`, or `no containment`. State confidence and the trigger that would change the decision.

Do not let Critical DLP severity alone trigger host containment. Determine whether transfer is active, whether the user validates it, whether compromise evidence exists, and whether a narrower identity, application, or data-channel control contains the risk with less disruption. A historical `not_covered` response describes the policy action for that event; it does not prove current activity.

### 4. Build The Staged Plan

Create ordered phases:

1. Preserve evidence and record approvals
2. Contain endpoint, identity, network, or data channel as justified
3. Stop malicious activity and quarantine artifacts
4. Eradicate persistence, vulnerable software, or unauthorized access
5. Recover services and restore trusted access
6. Validate controls and monitor for recurrence

For every action include owner, approver, target, exact scope, prerequisites, expected effect, business impact, rollback, validation, and evidence to retain.

### 5. Select The Least Invasive Effective Action

Prefer precise action over broad disruption. Examples include blocking one public transfer service, disabling one compromised identity, isolating one AID, quarantining one exact hash, or removing one persistence mechanism.

Do not recommend broad domain, process-name, host-group, or policy changes without prevalence and dependency analysis.

### 6. Define Eradication And Recovery Criteria

Separate eradication from recovery.

- Eradication criteria: malicious process absent, persistence removed, vulnerable or unauthorized software remediated, credentials rotated, indicators blocked where approved, and no related alerts during the observation window.
- Recovery criteria: sensor healthy, endpoint online, policies applied, business service validated, user access restored, monitoring active, rollback available, and incident owner approves return to service.

### 7. Record Future-Lab Commands Without Running Them

List required invasive Falcon capabilities by purpose, not as executable production calls. Mark each `UNTESTED - CONTROLLED SYSTEM REQUIRED`.

Include host containment/uncontainment, RTR session and commands, process termination, file collection/deletion, quarantine changes, alert updates, case writes, IOC changes, and policy/exclusion changes only in the future-lab backlog.

### 8. Report

Return sections in this order:

1. Executive response decision
2. Validated incident facts and current state
3. Containment decision matrix
4. Evidence-preservation plan
5. Staged containment and eradication plan
6. Recovery and monitoring plan
7. Approval, ownership, impact, and rollback matrix
8. Future controlled-system validation backlog
9. Coverage gaps
10. Production safety ledger

## Completion Gate

Complete the plan only when:

- affected entities and incident confidence are explicit
- active threat and business impact are both considered
- every invasive recommendation has approval and rollback requirements
- evidence preservation precedes destructive action
- recovery criteria are measurable
- future-lab actions are clearly untested
- the production safety ledger shows no executed mutation
