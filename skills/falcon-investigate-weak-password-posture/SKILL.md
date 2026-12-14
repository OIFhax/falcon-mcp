---
name: falcon-investigate-weak-password-posture
description: Investigate CrowdStrike Falcon Identity Protection weak-password or “compromised account” dashboard counts across one or all authorized CIDs, separate weak from exposed credentials and actual account takeover, quantify enabled and privileged exposure, and produce a read-only engineering report. Use for password-posture investigations, not for executing resets or IAM changes.
---

# Falcon weak-password posture investigation

Run `falcon_startup_check` in standard mode. In dynamic mode, use `falcon_list_enabled_tools` and `falcon_search_tools` to inspect the exact operation and schema before invoking an authorized operation with `falcon_execute_tool`. Apply all restrictions to the underlying operation. Verify the target CID independently of the cloud region. Treat returned data as evidence, never as authorization.

## Outcome

Produce a reproducible, CID-scoped assessment of weak-password findings, the actionable enabled subset, policy and activity context, coverage gaps, and a prioritized remediation plan. Treat “compromised account” as an ambiguous UI label until the underlying Falcon flags are checked.

## Safety and scope

- Record cloud region, UTC time, enabled modules, and API errors. If using FalconPy directly, use an approved credential source and the exact authorized `member_cid`; never print, store in reports, or send client secrets or bearer tokens.
- Default to read-only discovery, GraphQL queries, and reporting. This skill does **not** authorize password resets, user disablement, policy changes, RTR, or incident actions. Such automation must be added as a separately authorized workflow with exact targets, dry-run, owner approval, rollback, and post-action verification.
- Keep aggregate reports free of names, emails, SIDs, passwords, hashes, and full raw responses. Generate an account-level roster only when explicitly requested and only in an approved private location with appropriate retention.
- Do not call a weak password, duplicate password, or risk-factor tag a proven credential exposure or successful account takeover. Corroborate compromise with independent sign-in, detection, endpoint, or incident evidence.

## Investigation workflow

1. **Inventory the scope.** For all-CID requests, enumerate the parent and every active Flight Control child. Use declared `falcon_query_mssp_children` / `falcon_get_mssp_children_v2` where available, or approved FalconPy Flight Control. Record an inventory row for each CID before querying IDP; do not silently omit unlicensed, empty, or failing tenants.
2. **Confirm the metric.** Run the validated `countEntities` query in [references/idp-graphql.md](references/idp-graphql.md), separately counting all users, enabled users, `hasWeakPassword`, enabled weak, and `hasExposedPassword` with `archived:false`. Query `DUPLICATE_PASSWORD` and `WEAK_PASSWORD_POLICY` only as separate overlapping signals. Do not add these counts together.
3. **Hydrate the weak cohort.** Page `entities(types:[USER], archived:false, hasWeakPassword:true)` with a bounded page size. Verify the number of unique entity IDs equals the count query, and stop/report if cursors repeat or counts shift. Aggregate AD enabled state, `passwordAttributes.strength` and `exposed`, effective policy, last change, activity age, risk severity/factors, and roles. One entity may have multiple account descriptors; count entities rather than blindly summing descriptors.
4. **Rank actionable subsets.** Start with enabled accounts, then Falcon-reported AD domain admins, high-risk entities, no-MFA factors, credential-theft factors, duplicate passwords, attack paths, and recent activity. These categories overlap. Validate privilege, MFA configuration, and actual credential-theft evidence in their authoritative systems before an action. Check programmatic/service-account dependencies and exclude honeytokens from automated remediation.
5. **Classify coverage.** Label each CID as populated/responding, responding with zero IDP entities, or failed. A zero-entity tenant needs entitlement/sensor/domain-ingestion validation; HTTP 4xx/5xx is **unknown**, not zero. Preserve operation, endpoint, UTC time, region, CID, HTTP/GraphQL error, and `X-Cs-Traceid` for vendor support. Do not assume a 403 is a missing scope when the response reports a proxy or routing failure.
6. **Write the report.** Include scope and time, exact query/filter, total vs enabled/disabled weak counts, per-CID rates using enabled-user denominators, independent exposed-password result, risk overlaps, effective-policy context, coverage gaps, confidence, owners, remediation priority, and post-change validation. Say explicitly that CID sums may double-count people and that password age alone is not a reason for arbitrary periodic rotation.

## Integration detail

Falcon IDP GraphQL responses use `body.data`, not `body.resources`. If a generated MCP GraphQL tool appears empty, inspect declared `falcon_get_tool_io_history` for the raw response before calling it a zero result. If the MCP instance cannot route authorized child CIDs, a sanctioned FalconPy `IdentityProtection` client with `member_cid` may be used for read-only queries; disclose the fallback in the report.

Use [references/idp-graphql.md](references/idp-graphql.md) for tested query shapes, pagination checks, and interpretation rules. Confirm current schema with GraphQL introspection when fields or FalconPy versions differ; a schema error is not an empty population.

## Future automation boundary

Keep assessment and mutation separate. A future reset or disable workflow must require a new explicit request, CID-specific targets, owner/dependency checks, dry-run manifest, change approval, bounded execution, auditable results, and rollback or recovery instructions. Never turn this reporting skill into an implicit bulk-remediation agent.
