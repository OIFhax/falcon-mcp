# Incident Scope And Timeline Playbook

## Pivot Tiers

| Tier | Pivot | Purpose | Stop condition |
|---|---|---|---|
| 0 | Exact alert, event, AID, or indicator | Establish the trusted seed | Seed cannot be resolved |
| 1 | Process lineage, user, adjacent events on same AID | Reconstruct local sequence | Attribute is missing or ambiguous |
| 2 | Exact hash, domain, IP, or destination prevalence | Find additional entities | Common infrastructure dominates |
| 3 | Related alert, case, Intelligence, or ThreatGraph entity | Corroborate and expand | Relationship is inferred only |

Do not jump directly from a common domain, port, process name, or NAT address to affected-host scope.

## Approved Production Tool Set

- `falcon_startup_check` in standard mode, or dynamic discovery as described in SKILL.md
- `falcon_search_detections`
- `falcon_search_hosts`, `falcon_get_host_details`
- `falcon_search_applications`
- `falcon_search_ngsiem`
- `falcon_search_cases`, `falcon_get_cases`
- `falcon_search_indicators`, `falcon_get_indicator_details`
- `falcon_get_threatgraph_ran_on` for indicator-value pivots, followed by ThreatGraph vertex or edge reads only when IDs exist

Reject all other tools during production validation.

## Stable Join Keys

| Entity | Preferred join |
|---|---|
| Endpoint | AID |
| Alert | Composite ID |
| Process | AID plus process ID plus time |
| File | SHA-256 plus AID and path context |
| User | Normalized identity plus host and time |
| Network | Canonical destination plus process and AID |
| DLP | Egress event/session ID plus AID and time |
| Case | Opaque case ID or exact reference ID |

Hostname, process name, port, and username alone are weak joins.

## Data Protection Scope Rules

- Nested destination fields may not be available in Alerts v2 FQL. Do not replace an unsupported exact filter with free-text `q`.
- Use a fixed product/time filter, page through `pagination.total` with explicit offsets, deduplicate by composite ID, then perform exact normalized destination matching client-side.
- Record the requested window, page count, reported total, retrieved count, unique count, and destination-match count.
- Query an exact AID and process ID in a bounded lookback when a browser or other context process started before the egress window.
- Matching file size and type across destinations is corroborating linkage, not proof of identical content. Mark it inferred unless a stable file or event ID proves identity.
- Report confirmed transfer scope separately from malware-compromise scope. A policy violation is not proof of endpoint compromise.
- Redact filenames, personal external accounts, raw URLs, and URL query strings; retain type, size, destination class, and event IDs when needed.

## Timeline Event Classes

Order observed events using these classes:

1. Initial access or source event
2. Process start and lineage
3. Discovery, credential access, or privilege activity
4. File creation, archive, encryption, or staging
5. Persistence or service/task change
6. DNS and network communication
7. Data egress
8. Falcon prevention or quarantine
9. Alert activity and creation
10. Case or responder action metadata

Preserve event, alert activity, and record creation timestamps separately.

## Deduplication

- Deduplicate Alerts v2 by composite ID.
- Deduplicate endpoint events by event ID when present.
- If no event ID exists, use AID, event type, process ID, target, and timestamp.
- Do not count automated-lead context as independent evidence when it restates an EPP alert.
- Keep DLP anomaly volumes separate from rule-based file volumes.
- Label 500-row NGSIEM results as capped unless aggregation proves completeness.

## Scope Confidence

### Confirmed Affected

Require an exact malicious artifact, direct harmful behavior, or a Falcon alert with corroborating endpoint evidence.

For a data-loss investigation, use `Confirmed involved in transfer` for an endpoint or user with direct DLP and endpoint telemetry. Do not translate that label to `Compromised` without independent compromise evidence.

### Likely Affected

Require two strong joins, such as exact rare hash plus related process behavior, or same user/destination plus matching archive and egress sequence.

### Observed But Not Affected

Use for shared destination, approved application, common updater, scanner, proxy, CDN, or unrelated alert context.

### Unresolved

Use when a strong pivot exists but source logs, byte counts, process attribution, or ownership are missing.

## Blast-Radius Table

| Entity | Stable ID | First seen | Last seen | Strong joins | Classification | Confidence |
|---|---|---|---|---|---|---|

Report confirmed, likely, observed, excluded, and unresolved entities in separate counts.

## Report Skeleton

```markdown
# Falcon Incident Scope And Timeline

## Executive Scope Verdict
## Seed, Window, And Data Coverage
## Minimum Confirmed Scope
## Possible And Excluded Scope
## UTC Evidence Timeline
## Entity And Pivot Matrix
## Enrichment And Case Context
## Hypotheses And Verdicts
## Recommended Next Actions
## Coverage Gaps And Production Safety Record
```
