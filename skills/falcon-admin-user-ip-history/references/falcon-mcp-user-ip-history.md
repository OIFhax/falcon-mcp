# Falcon MCP User IP History Reference

## Tool Sequence

1. Verify server capabilities as described in SKILL.md.
2. Read `falcon://hosts/search/fql-guide`
3. Read `falcon://ngsiem/search-guide`
4. Read `falcon://ngsiem/repository-guide`
5. `falcon_search_hosts` by exact UPN, then exact SID
6. Raw `CombinedHiddenDevicesByFilter` by exact UPN, then exact SID
7. Raw `QueryDeviceLoginHistoryV2`
8. Raw `QueryGetNetworkAddressHistoryV1`
9. `falcon_search_ngsiem` with bounded AgentConnect CQL

Raw MCP tool names can include generated hash suffixes. Select them by FalconPy operation name from the live declared-tool descriptions instead of hardcoding a complete wrapper name.

## Host FQL

The following properties worked against the Hosts API even when an MCP FQL guide did not list them:

```text
last_login_user:'user@example.com'
last_login_user_sid:'S-1-12-1-...'
```

Use `limit: 5000`, `offset: 0`, and `sort: last_login_timestamp.desc` with `falcon_search_hosts`. Require exact UPN equality in returned host details.

For raw `CombinedHiddenDevicesByFilter`, place the FQL in `parameters.filter`, use `limit: 5000`, and omit `offset`. A numeric `offset: 0` was rejected as `invalid offset supplied` by the tested endpoint.

## Login History

Use raw FalconPy operation `QueryDeviceLoginHistoryV2`:

```json
{
  "body": {"ids": ["AID"]},
  "parameters": {
    "limit": 100,
    "from": "HOST_FIRST_SEEN_UTC",
    "to": "REPORT_TIME_UTC"
  }
}
```

The operation accepts at most ten AIDs per request and a maximum limit of 100. The returned history can be shorter than the requested window because of retention.

## Network Address History

Use raw FalconPy operation `QueryGetNetworkAddressHistoryV1`:

```json
{"body": {"ids": ["AID"]}}
```

The tested operation has no paging, limit, `from`, or `to` parameters. Treat its result as a recent endpoint snapshot and use NGSIEM for longer history.

## AgentConnect CQL

Use repository `search-all`, start at the host's earliest `first_seen`, and end at report generation:

```text
#event_simpleName=AgentConnect
| aid="AID"
| groupBy([LocalAddressIP4, aip], function=[count(as=event_count), min(field=@timestamp, as=first_seen), max(field=@timestamp, as=last_seen)], limit=500)
```

Run one AID per query. This preserves endpoint attribution and avoids an expensive all-event search. `LocalAddressIP4` is sensor-local; `aip` is the internet-facing address Falcon observed for the connection.

If more than 500 local/public pairs are possible, split the time range into bounded intervals, aggregate each interval, and merge with the bundled helper.

## Optional Identity Context

Identity Protection can provide supporting context, but it is not required for host-IP history. Its investigation `limit` is at most 200. An empty exact-email result is an IDP coverage gap when Hosts or Host Timeline independently confirms the user.

## Failure Handling

- A bare quoted email is not valid CQL for this MCP server. Submit an explicit complete CQL query.
- Never retry an unbounded full-retention query. Add `#event_simpleName=AgentConnect` and exact AID before expanding the time range.
- Use `falcon_get_tool_io_history` to recover the search ID of a stalled NGSIEM job.
- Call `falcon_stop_ngsiem_search` for abandoned jobs and confirm the stop.
- Separate a zero-result query from a missing tool, denied scope, timeout, or malformed filter in the final report.

## Attribution Language

Use: "Falcon observed this address on an endpoint whose retained login evidence matched the user."

Do not use: "This address belongs to the user."

Public egress can be shared through NAT, VPN, proxies, and mobile carriers. RFC1918, loopback, link-local, RFC6598, and virtual-adapter values are not public internet identifiers.
