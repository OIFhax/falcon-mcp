# Native migration API details

Use the actual declared tool schema; names below describe the full Falcon MCP implementation verified during skill creation. Read the server's migration FQL resources before constructing filters. Do not invent generic wrappers or interpret HTTP success without examining returned resources.

## Exact-host sequence

1. `falcon_get_migration_destinations(device_ids=[source_aid])` returns eligible destination CIDs/names. Use the confirmed CID, not just a similar label. `device_ids` and `filter` are alternatives; omit the filter for explicit hosts.
2. `falcon_create_migration(target_cid=target_cid, name=unique_name, device_ids=[source_aid])` creates a job. The implementation does not call start. Record `migration_id`, `hosts_queued`, and `hosts_errored`; verify their values against the planned population.
3. `falcon_search_host_migrations(migration_id=job_id)` retrieves job host details. Before start, confirm exactly the intended source AIDs/CIDs and target CID, and inspect failures. Preserve the returned `host_migration_id` for each row.
4. If target static-group binding is needed, call `falcon_perform_host_migration_action` with:

```json
{
  "migration_id": "<job ID>",
  "action_name": "add_host_groups",
  "ids": ["<host_migration_id>"],
  "action_parameters": [
    {"name": "host_group", "value": "<destination static group ID>"}
  ]
}
```

Here `ids` are host-migration entity IDs, not source device AIDs. `host_group` is singular. Omit `filter` and full `body` overrides. Verify the group in host details and, where present, its `assigned_static_host_groups` event. Group bindings can be changed only before start.

5. `falcon_perform_migration_action(action_name="start_migration", ids=[job_id])` starts one inspected job. Only one job can be started per request. Record the response and start time before polling.
6. Poll per-host details and job details using returned IDs. The `events` entries distinguish `added` (created), `queued` (started), and `completed` (success). Inspect failure/cancellation status and details separately instead of treating every terminal response as success.

## Child-CID routing and policy preparation

Inspect the live tool schema before passing `member_cid`; some host-group tools expose it while policy tools may not. An unrecognized argument can be ignored without a routing error. For a tool that lacks tenant routing, use an isolated instance of the existing installed Falcon MCP with `FALCON_MEMBER_CID` set to the intended child CID and its existing protected configuration. Discover the installed runtime/configuration, use its MCP client and declared tools, and never print credentials, edit shared tenant settings, or create a second set of credentials just to route a call.

Shared policies can retain their parent CID and global policy ID while exposing different group assignments in each child context. Verify child-local group bindings; the policy's `cid` alone does not establish which child assignment was read or changed. Group assignment actions on the three core policy modules use `confirm_execution:true`, `action_name:"add-host-group"`, `ids:[policy_id]`, and `group_id:target_group_id`. This adds a binding, not a change to policy settings. Verify settings and existing bindings remain unchanged.

Migration group bindings and endpoint group/policy readback may converge at different times. If a destination record appears before migration completion, corroborate its exact serial/hostname/CID and keep tracking the job. Do not assume an empty early group list is a failed migration, or reapply broad settings to accelerate it. If a narrowly scoped repair is necessary, use the actual declared scoped host-group tool and the exact new AID.

## Completion and policy convergence

Per-host details expose `source_device_id`, `source_cid`, `target_device_id`, `target_cid`, `hostname`, `status`, `status_details`, `events`, and update time. Resolve the destination record using `target_device_id`, then corroborate serial/hostname and CID. Do not assume the AID is preserved.

Job completion and endpoint convergence are separate observations. Require the desired policy IDs in the destination host's effective `device_policies` with `applied:true`, alongside a recent check-in. A policy's members endpoint can include hosts while embedded host state still shows old/default policies; membership is not proof of application. The old source record may remain visible.

If intended groups, policy assignments, and precedence are correct but host policy state lags, investigate convergence first. Do not change global precedence or defaults merely to make status update faster. Keep migration, connectivity, protection, and RTR results separate in the ledger.

For a read-only RTR verification, use the destination CID and AID. Require successful command output, not `complete:true` with stderr, an HTTP 500, or fallback session metadata. After uncertain session initiation, inspect known session IDs before opening another. Close successfully identified sessions when no longer needed.

Read the backend error text before interpreting a generic permission/scope hint. A response explicitly saying the host's response policy disables RTR is a policy/application issue, not evidence that the API key needs more scopes. A timeout or 500 before migration/policy convergence does not justify repeating endpoint commands. Retry after a meaningful state change or a demonstrated transport correction; preserve trace IDs and request/session IDs.

## Retry, cancellation, and rollback limits

- `start_migration` works only before start; an already-in-progress failure calls for inspecting that existing job.
- `cancel_migration` applies after start but before completion. Cancellation is not documented as reversing hosts already migrated.
- `delete_migration` applies only before start. It is not rollback or cleanup for a completed endpoint move.
- `remove_hosts`, `add_host_groups`, and `remove_host_groups` apply only before start.
- Preserve unsupported-version/platform, missing-host, expiry, and internal-error details with the row. Resolve the actual cause instead of assuming a scope or routing fault.
- A return migration is a new operation with fresh destination eligibility and policy checks. Do not promise automatic rollback or silently reinstall/reboot to recover.

## Sources

- [CrowdStrike Host Migration API](https://developer.crowdstrike.com/api-reference/collections/host-migration/)
- [Official SDK action and event semantics](https://github.com/crowdstrike/gofalcon/blob/v0.23.0/falcon/client/host_migration/host_migration_client.go)
- [Official static-group parameter construction](https://github.com/CrowdStrike/psfalcon/blob/master/public/host-migration.ps1)

These sources establish the workflow, not a permanent sensor-version or tenant-eligibility guarantee. Check current endpoint state and API responses for the actual migration.
