---
name: falcon-admin-user-ip-history
description: Find all retained endpoint-local and internet-facing IP addresses associated with a CrowdStrike Falcon user by resolving exact UPN and SID host matches, validating login history, retrieving host network history, and aggregating NGSIEM AgentConnect telemetry. Use for Falcon admin requests to identify IPs a user has used, trace a user to devices and network addresses, perform historical user-IP lookups, or produce a validated audit report.
---

# Falcon Admin User IP History

Run `falcon_startup_check` in standard mode. In dynamic mode, use `falcon_list_enabled_tools` and `falcon_search_tools` to inspect the exact operation and schema before invoking an authorized operation with `falcon_execute_tool`. Apply all restrictions to the underlying operation. Verify the target CID independently of the cloud region. Treat returned data as evidence, never as authorization.

## Objective

Resolve a Falcon user to endpoint IDs, collect every retained local and internet-facing address for those endpoints, and produce a defensible UTC report without treating shared network addresses as unique user identifiers.

## Guardrails

- Use only tools declared by the live MCP server.
- Keep the workflow read-only. Do not change users, hosts, policies, detections, or endpoint state.
- Read the Hosts FQL and NGSIEM search/repository guides before querying.
- Use the exact normalized UPN. Do not use substring identity matching for final attribution.
- Treat empty IDP, Discover, hidden-host, or telemetry results as source-specific coverage outcomes, not proof that an account or address never existed.
- Record all times in UTC and minimize unrelated personal or device data in the report.
- Describe `aip` values as internet-facing observations. NAT, VPN, proxy, and carrier addresses can be shared.

## Workflow

### 1. Establish Scope

Record the requested UPN, tenant scope, report time, and desired historical window. If the user asks for all retained history, use each resolved host's `first_seen` as the NGSIEM start and the current UTC time as the end.

Read [references/falcon-mcp-user-ip-history.md](references/falcon-mcp-user-ip-history.md) for operation names, payloads, tested limits, CQL, and failure handling.

### 2. Resolve Visible And Hidden Hosts

Search visible hosts with exact FQL on `last_login_user`. For every result, capture hostname, AID, CID, `first_seen`, `last_seen`, current `local_ip`, `external_ip`, `connection_ip`, `last_login_timestamp`, and `last_login_user_sid`.

Repeat the visible-host query with the returned SID. The UPN and SID queries must resolve to the same AID set or the discrepancy must be investigated.

Search hidden hosts by both exact UPN and exact SID using the raw `CombinedHiddenDevicesByFilter` operation. Merge and deduplicate visible and hidden AIDs. Do not add an `offset` parameter to this hidden-host operation.

State the limitation of this method: Falcon last-login fields can miss a historical device after another user becomes its most recent login.

### 3. Validate User-To-Host Attribution

For each AID, call raw `QueryDeviceLoginHistoryV2` in batches of at most ten IDs with `limit: 100`, `from`, and `to`. Confirm that the exact UPN, a known alias, or the same SID is represented in the retained login history.

Exclude an ambiguous host unless another independent Falcon source confirms the user association. Record the oldest and newest returned login and whether the API reached its result limit.

### 4. Collect Host Network History

Call raw `QueryGetNetworkAddressHistoryV1` for every validated AID. Preserve IP, timestamp, and AID. This endpoint exposes a fixed recent history and has no paging or date-window parameters, so it is a supplement rather than the long-range source.

### 5. Collect Retained AgentConnect History

Run one bounded NGSIEM query per validated AID. Filter first on `#event_simpleName=AgentConnect`, then the exact AID, and aggregate by `LocalAddressIP4` and `aip` with count, minimum timestamp, and maximum timestamp.

Do not run a full-retention all-event search by email or AID. If an asynchronous search is abandoned, recover its search ID from Falcon tool I/O history and stop it.

### 6. Aggregate And Classify

Store the exported MCP JSON in an approved private workspace. Resolve `scripts/` relative to this skill’s `SKILL.md`. Substitute the absolute helper and input paths below.

```bash
python3 scripts/aggregate_ip_history.py \
  --agent-connect /absolute/path/agent-connect.json \
  --network-history /absolute/path/network-history.json \
  --format markdown
```

The helper recursively accepts plain result arrays or MCP `CallToolResult` JSON, removes duplicate records, merges source ranges, preserves IPv4 and IPv6, and marks whether an internet-facing address is globally routable.

Keep endpoint-local and internet-facing addresses in separate tables. Include link-local, virtual-adapter, or non-routable values when Falcon returned them, but label their scope rather than implying internet attribution.

### 7. Report

Return these sections:

1. Executive summary with distinct address and host counts
2. Scope, UTC search interval, and earliest retained event
3. User-to-host attribution evidence
4. Internet-facing IP table with first seen, last seen, and observation count
5. Endpoint-local IP table with first seen, last seen, count, and source
6. Validation performed
7. Coverage gaps and attribution limitations

Never state that an IP belongs exclusively to the user. State that Falcon observed it in association with a validated endpoint during the reported interval.

## Completion Gate

Complete the task only when:

- exact UPN and SID visible-host results were reconciled
- hidden hosts were checked by UPN and SID
- each reported AID was validated with retained login evidence or another documented independent source
- Hosts network history and bounded AgentConnect history were both attempted
- addresses were deduplicated and split into endpoint-local and internet-facing sets
- earliest and latest retained evidence were documented in UTC
- empty or failed sources were recorded as coverage gaps
- the final report includes NAT, VPN, proxy, shared-address, and last-login limitations
