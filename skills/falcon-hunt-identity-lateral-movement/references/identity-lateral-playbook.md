# Identity And Lateral Movement Playbook

## Hunt Matrix

| Hypothesis | Primary evidence | Corroboration | ATT&CK |
|---|---|---|---|
| Password spray or brute force | One source, abnormal failure volume, many identities or repeated attempts | Success after failures, identity risk, detection, new destination | T1110 |
| Valid-account abuse | Successful use from a new source, host, time, or relationship | Risk change, behavior, detection, downstream process | T1078 |
| Remote-service movement | Identity and source-to-destination authentication followed by activity on the destination | Remote service process, behavior, detection, repeated host sequence | T1021 |
| Credential reuse | Credential-access evidence followed by account use elsewhere | Same identity, close timing, new host relationship | T1550 |
| Kerberos abuse | Abnormal ticket or service-account activity from an unusual source | Identity risk, endpoint behavior, lateral sequence | T1558 |

ATT&CK mappings are analytic labels. Include only techniques supported by collected evidence.

## Tool Sequence

1. Verify server capabilities as described in SKILL.md.
2. Search `falcon_search_hunting_guides` and `falcon_search_intelligence_queries` by phrase.
3. Resolve identities with `falcon_idp_investigate_entity`.
4. Read the detection FQL resource and search detections in pages of at most 500 records.
5. Run selected CQL with `falcon_search_ngsiem`.
6. Resolve implicated systems with `falcon_search_hosts` and exact indicators with `falcon_search_indicators`.
7. Correlate detections, linked case metadata, identity context, telemetry, intelligence, and hosts into one UTC timeline.

Do not use the obsolete or undeclared `falcon_idp_search_authentication_failures` name. Check the live server for `falcon_idp_investigate_entity`. Use CAO and NGSIEM for authentication-event hunting.

Do not depend on the legacy Incidents module. Use Alerts v2, cases and NGSIEM where supported. A `404` from a stale `falcon_search_incidents` or `falcon_search_behaviors` tool is an API retirement gap, not a negative hunt result.

## Query Construction

Use phrase searches first:

```text
lateral movement
password spray
remote logon
credential access
NTLM
Kerberos
```

Retrieve the selected CAO content before running its query. Use the CQL version only. Preserve the original content ID and query, then add one verified scope filter at a time.

For endpoint process discovery, this event seed is supported:

```text
#event_simpleName=ProcessRollup2
```

Authentication event names and fields vary by enabled source and repository. Discover them from CAO content or returned tenant events rather than assuming a name. Never execute angle-bracket placeholders.

## Pagination And Time Boundaries

- Request no more than 500 hydrated detections per `falcon_search_detections` call; larger detail bodies can fail with HTTP `413` even when the query accepts a limit of 10,000.
- Read `pagination.total`, `offset`, and `limit`, then calculate the next offset. Offset-based searches may return `pagination.next: null` while more records remain.
- Deduplicate by `composite_id` across pages.
- Apply the report window to each detection's activity `timestamp`. A search bounded only by `created_timestamp` can include an older event created or ingested during the window.

## Identity Resolution

- Prefer a specific email, account name plus domain, or Falcon entity ID over broad patterns.
- Compare each identity detection's `origin_cid` with the MCP tenant/member scope.
- Require actual entity, timeline, relationship, or risk records before declaring resolution successful. Do not trust an echoed `resolved_entity_ids` list when `entity_details.entity_count` is zero.
- Treat a 200 response with no matching entity as unavailable context when Falcon detections already prove that the identity exists in another data plane.

## Network And Authentication Normalization

For an external-source hypothesis, exclude these ranges before counting public sources:

- RFC1918 private space
- `100.64.0.0/10` RFC6598 carrier-grade NAT
- loopback, link-local, multicast, and documentation ranges
- known tenant VPN, proxy, secure web gateway, load-balancer, and SNAT ranges

Resolve source ownership before interpreting breadth. One IP associated with hundreds of users and hosts usually represents shared authentication or egress infrastructure, not one attacking endpoint. Split by reported source hostname, account, method, and destination where available.

Deduplicate identical authentication records and compare failure and success counts. Near 1:1 paired failures and successes can be application or protocol telemetry. Password spray requires abnormal failure volume across identities plus source direction and ownership; one account retrying and later succeeding is not spray.

## Classification Rules

Treat the following as local or machine-account context unless contrary evidence exists:

- domain is `WORKGROUP`
- logon domain equals the hostname
- account name ends with `$`
- SID is `S-1-5-18`

Treat these as common benign explanations requiring verification:

- vulnerability scanners and identity-health collectors
- service-account retries after password rotation
- domain-controller replication and management traffic
- help-desk or endpoint-management remote administration
- jump hosts, deployment servers, and backup systems
- user travel, VPN egress changes, and approved automation
- cloud control-plane execution such as Azure VM Run Command
- shared NAT, proxy, load-balancer, and authentication-gateway addresses
- paired service-account failure/success telemetry after password rotation

Do not suppress a lead solely because one benign explanation is possible. Verify source ownership, change window, destination set, volume, and process context.

For cloud control-plane execution, capture the extension-to-shell process chain but obtain the cloud activity-log caller, script body, and approved change record before assigning malicious intent. Review existing analyst comments and automated triage as supporting context rather than ground truth.

## Confidence Rules

Use high confidence only when at least two independent sources support the same sequence. Examples:

- Identity Protection risk plus endpoint authentication and destination behavior
- abnormal authentication plus a Falcon detection and remote process execution
- credential-access behavior plus subsequent account use on another host

Use medium confidence for one strong signal with complete context but no independent corroboration. Use low confidence for weak anomalies, incomplete identity resolution, or missing destination evidence.

Two detections from the same Falcon product or analytic pipeline are not independent evidence. An empty CrowdStrike Intelligence result means no matching intelligence record was returned; it does not prove an IP is benign.

## Evidence Record

Capture one row per material observation:

| Field | Required content |
|---|---|
| UTC timestamp | Event time with timezone |
| Identity | Normalized account or entity ID |
| Source | Host, AID, IP, or unresolved value |
| Destination | Host, AID, service, or unresolved value |
| Activity | Authentication, process, behavior, detection, or relationship |
| Result | Success, failure, unknown, or not applicable |
| Falcon reference | Detection, incident, behavior, entity, guide, or query ID |
| Source tool | Exact MCP tool name |
| Assessment | Classification, severity, confidence, and rationale |

## Validation Checklist

- Normalize all times to UTC.
- Resolve duplicate display names and aliases.
- Separate failures from successes.
- Separate local accounts, machine accounts, service accounts, and human users.
- Verify source and destination direction.
- Check administrative change windows and known scanners.
- Record exact CQL and FQL used.
- Record tool errors and denied scopes.
- Do not interpret an empty IDP result as proof that no endpoint authentication occurred.
- Do not pass `fields` to `falcon_search_indicators` when the live endpoint rejects it.
- Stop retrying retired incidents or behaviors endpoints after one confirmed `404`.
