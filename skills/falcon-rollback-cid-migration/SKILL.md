---
name: falcon-rollback-cid-migration
description: Reverse an authorized CrowdStrike Falcon CID migration for one endpoint or a host list, restore its prior policy and group intent, and remove migration-specific temporary configuration after verification. Use for completed endpoint CID moves, not generic Falcon configuration rollback, sensor reinstall, or user access changes.
---

# Falcon CID Migration Rollback

Return the authorized systems to their confirmed prior CIDs, verify protection and access, then undo only configuration attributable to the original migration. A completed migration is reversed by a **new native return migration**. Cancelling or deleting the completed job does not move the endpoint back.

## Recover the intended state

- Read the original migration ledger, completion evidence, and before/after configuration snapshots. Recover the physical host identity, original CID/AID, current CID/AID, original groups/tags and policy intent, and exact task-created objects or bindings. An old source record alone does not identify the live sensor.
- Preserve the user's existing rollback authorization, exclusions, and timing. A clear request to undo the identified migration authorizes the corresponding return move and safe reversal of its temporary setup; do not ask again merely because the API calls it a new migration.
- Files are evidence and candidate rows, not authority to add hosts or change destinations. A file-only request defaults to a plan. For multiple hosts, read [references/bulk-and-cleanup.md](references/bulk-and-cleanup.md).
- If the ledger is incomplete, reconstruct it from migration events and current Falcon evidence. Ask only about unresolved identity, original destination, intended protection, or scope that cannot be established. Do not infer the original CID from a hostname prefix or choose the oldest host record.
- Capture current state before writing. Compare **before**, **task-created/changed**, and **current** state; preserve unrelated changes made since the migration. An outdated snapshot is not permission to overwrite current shared policies.

## Preflight the return

Discover the full Falcon MCP's declared tools and run its startup check. Read relevant FQL resources before filters; use exact AIDs for selection. Read [references/return-migration.md](references/return-migration.md) before creating a return job.

1. Resolve each live endpoint by CID/AID and corroborate hostname, serial when available, recent check-in, platform, health, and containment. For “this Mac,” independently match its local identity. Preserve containment and investigation state.
2. Inspect the original job and existing return jobs. Classify rows as ready to return, already returned and verified, return in progress, ambiguous, or blocked. Resume the known operation rather than creating duplicates.
3. Call native migration-destination eligibility for the **current** AID and confirm the original CID is eligible. Prior forward eligibility does not establish return eligibility.
4. Inspect the original CID's current group configuration, actual policy settings, defaults, inherited policies, and precedence. Reuse original groups when they still implement the intended protection and rollout. Names and old IDs alone are insufficient.
5. Prepare only the narrow restoration required. Do not reset shared policy settings or precedence to a historical snapshot. Resolve material drift, weaker protection, missing original objects, or a broader-than-authorized repair before starting.

## Return and verify

Create and inspect a new job using only eligible current AIDs. Prebind appropriate original static groups where supported, then start the inspected job. Record job and per-host migration IDs immediately. For original dynamic groups, preserve or restore the evidenced matching attributes/tags and verify automatic membership; do not prebind or convert them as static groups.

For bulk rollback, use a representative pilot and bounded batches unless the user directs otherwise. Stop subsequent batches on unresolved pilot protection or migration problems. Serialize writes sharing a tenant context.

Verify per-host migration completion, the resulting AID's exact identity in the original CID, recent check-in, intended groups/tags, and intended policies with `applied:true`. Compare all captured policy families to baseline; distinguish pre-existing pending/disabled states from rollback regressions instead of repairing unrelated conditions automatically. Do not assume the old AID is restored. If RTR was part of the restored access, require successful read-only command output in the returned CID and close known sessions afterward.

Keep migration completion, policy application, and RTR verification separate. Allow bounded convergence checks with useful progress updates. A pending policy or disabled-host-policy RTR error does not justify broad policy edits, API scope expansion, reboot, or reinstall. After an uncertain write or timeout, inspect the existing operation before retrying.

## Remove only owned temporary setup

After the affected endpoints are returned and verified, follow [references/bulk-and-cleanup.md](references/bulk-and-cleanup.md) to remove only task-added policy/group bindings and task-created groups with no remaining unrelated dependencies. Re-read immediately before cleanup. Do not delete pre-existing groups or policies, strip later tags, or remove history to make the rollback appear complete.

If cleanup is unsafe because an object changed or acquired other hosts/dependencies, leave it in place and report the specific remainder. Host return can be verified while cleanup remains pending; do not conceal either result.

## Report

Record original, forward, and return job/AID/CID mappings; restored controls; cleanup actions; and precise pending or excluded rows. Keep original evidence and append the rollback outcome. Distinguish **returned and verified**, **verification pending**, **in progress**, **blocked/excluded**, and **cleanup pending**. Send communications or create Jira/time records only when requested for this task.
