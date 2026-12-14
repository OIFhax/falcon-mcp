# Return migration mechanics

Use live declared schemas. These names describe the Falcon MCP tools available during skill creation; do not invent aliases or pass unsupported tenant-routing arguments.

## Job state and identity

Preserve the original job as audit evidence. Native `cancel_migration` applies only after start and before completion, and is not documented to reverse hosts already moved. `delete_migration` applies only before start. Neither is rollback for a completed move.

A mixed or interrupted original job requires per-host status, not a job-level guess. Reconcile current endpoints and already-started return jobs before selecting rows. A current host already in the original CID still needs identity, completion, and policy verification; it does not need another move.

## Exact-host return sequence

1. `falcon_get_migration_destinations(device_ids=[current_aid])`: confirm the original CID is offered for the actual host.
2. `falcon_create_migration(target_cid=original_cid, name=unique_rollback_name, device_ids=[current_aid])`: save the returned job ID and queued/error counts. Creating does not start a job.
3. `falcon_search_host_migrations(migration_id=return_job_id)`: verify every row's current source CID/AID and intended return CID. Record `host_migration_id` and reject unexpected members or failures.
4. If an original static group must be prebound, use `falcon_perform_host_migration_action` before start:

```json
{
  "migration_id": "<return job ID>",
  "action_name": "add_host_groups",
  "ids": ["<host migration entity ID>"],
  "action_parameters": [{"name": "host_group", "value": "<original CID static group ID>"}]
}
```

`ids` contains host-migration entity IDs, not endpoint AIDs. `host_group` is singular. Verify the assigned groups/event before start. Do not prebind stale, missing, or dynamic groups as valid static targets. For a dynamic rule such as tag + platform + device type, verify the original matching attributes and tag, then confirm automatic membership after return.

5. `falcon_perform_migration_action(action_name="start_migration", ids=[return_job_id])`: start only the inspected job; only one job can be started per request. Persist the response before polling.
6. Poll per-host details and the return job. Require successful per-host completion and corroborate `target_device_id` in the original CID. Keep errors, status details, events, and trace IDs. Do not treat HTTP success, target visibility, or command acceptance alone as completion.

The host can appear in the destination before the migration reaches completed status. Group visibility, policy assignment, and policy acknowledgement can converge separately. Do not create a second migration or toggle policies to accelerate them.

## Tenant routing

Use explicit `member_cid` only on tools whose schema supports it. An unknown argument can be silently ignored. Where a policy tool lacks routing, use an isolated instance of the installed Falcon MCP with the existing protected configuration and the intended `FALCON_MEMBER_CID`; do not edit the shared server's tenant setting or expose credentials.

Global policies can keep their parent CID and ID while exposing child-specific group bindings. Verify those bindings in the child context. Separate current/source, return/original, and parent-managed migration contexts. Never let concurrent workers mutate one shared routing setting.

## Restore and verify protection

Compare original intent with current return-CID settings, enabled state, platform, precedence, and assignments. Prefer valid original bindings rather than editing policies. If an original group has changed since the forward migration, do not overwrite its current definition. Material drift or missing controls requires a concrete decision or narrowly authorized repair.

Verify the intended effective policy IDs and application, recent check-in, and sensor health. A policy-members listing proves assignment, not application. Compare other captured policy families to baseline too. A policy already pending before the forward task is a pre-existing condition, not automatically a new rollback failure; preserve that distinction while verifying the controls the rollback is meant to restore. Do not silently promise identical enforcement for policy families never captured.

Preserve later unrelated tags. Restore missing original task-relevant tags only after checking whether native migration carries them automatically. For dynamic group membership, check the actual rule and attributes before adding tags.

For RTR, use the returned CID and new AID. Require expected read-only output and no command errors; session metadata, timeout fallback, or `complete:true` with a failed command is insufficient. An explicit “response policy disables RTR” backend error is not evidence of missing API scopes. Inspect known session IDs after uncertain initiation and close them when done.

Set an operational observation window appropriate to current evidence; no timing guarantee is encoded here. If policies remain pending, retain the exact state and investigate before further batches. Do not silently reboot, reinstall, unprotect the sensor, or move it to another CID as a fallback.

## Reference sources

- [CrowdStrike Host Migration API](https://developer.crowdstrike.com/api-reference/collections/host-migration/)
- [Official SDK migration action semantics](https://github.com/crowdstrike/gofalcon/blob/v0.23.0/falcon/client/host_migration/host_migration_client.go)
- [Official static-group parameter construction](https://github.com/CrowdStrike/psfalcon/blob/master/public/host-migration.ps1)

Recheck current tool/API behavior when it differs; these references do not guarantee tenant or platform eligibility.
