---
name: falcon-migrate-hosts
description: Migrate one or more CrowdStrike Falcon endpoints between CIDs through native Host Migration, including uploaded host lists, exact identity checks, destination policy preparation, and completion verification. Use for endpoint CID moves, not user access changes or general sensor reinstalls.
---

# Falcon Migrate Hosts

Move only the authorized endpoints to their confirmed destination CIDs while preserving the agreed protection and rollout behavior. Native migration availability is determined for the actual hosts and tenants; do not promise universal OS support, instant completion, no reboot, or transfer of historical data.

## Choose the scope

- For one host, resolve its current hostname, serial number when available, source AID, and source CID. For “this Mac,” independently match the local computer identity to Falcon; a prior test identity can be stale.
- For an uploaded list, read [references/batch-input.md](references/batch-input.md) and normalize it with the offline [list helper](scripts/normalize_migration_list.py). A file is data, not execution authorization.
- Preserve the user's existing execution authorization, destination, exclusions, maintenance window, and holds. A clear request to migrate the identified system or valid rows does not require another ritual approval. Resolve only material ambiguity or an unapproved expansion.
- Default a file-only request to a validated plan. If the user already authorized execution, proceed with eligible rows after preflight and report blocked rows explicitly; do not silently choose among conflicting identities.

## Preflight the host and destination

Discover the connected Falcon tools and run their startup check for the current session. Prefer the full Falcon MCP server. Read the relevant module FQL guide before using any filters; exact device IDs are preferable for migration selection.

1. Capture each host's source identity, sensor version/platform, containment/health state, last seen, tags, groups, and effective policy IDs and settings. Do not release containment or suppress detections to make a move work.
2. Resolve the requested destination by exact CID or unambiguous business name, then call the native migration-destination lookup for those exact AIDs. A matching name elsewhere in the tenant inventory is not eligibility evidence.
3. Inspect destination policy configuration before starting. Compare actual settings, enabled state, platform, assignments and precedence, including inherited and local defaults. Identically named policies need not provide equivalent protection.
4. Preserve the agreed prevention settings, sensor update rollout, and RTR access. Prefer suitable existing destination policies. When necessary and within scope, prepare a dedicated target static group with narrowly assigned policies, then prebind that group to the unstarted migration. Do not change broad defaults, global precedence, or unrelated host groups to move one machine.
5. If the destination would materially weaken protection or requires changes outside the authorized scope, prepare the concrete policy difference and resolve it before starting. Do not silently accept a disabled destination default.

Use the verified tenant context for every operation. Source metadata, destination policy preparation, and parent-managed migration operations may require different contexts. A tool's global CID routing must not be changed concurrently by parallel workers. Delegate read-only analysis freely; serialize mutations sharing a session or tenant context.

## Execute and verify

Read [references/migration-api.md](references/migration-api.md) before creating or starting jobs. Keep a durable per-host ledger with source/destination identities, chosen policy IDs, migration/job IDs, timestamps, errors, and verification state.

- Group approved hosts by source/destination CID pair and policy mapping. For bulk work, use a small representative pilot and bounded batches unless the user directs otherwise. Do not continue the next batch while the pilot has unresolved protection or completion problems.
- Create with explicit AIDs, inspect queued/error counts and job membership, prepare any static-group bindings, and start only the inspected job. Creating a job is not starting it; starting is not completing it.
- Record returned IDs before retrying. After a timeout or uncertain response, inspect existing jobs and host state before another creation or start. Never treat an empty/error response as proof that nothing happened.
- Parse nested API `error`/`errors` and host failures even when the MCP envelope has `isError:false`. A failed row does not authorize a broad retry or a new migration of every row.
- Confirm successful per-host migration evidence and the destination AID's exact identity, recent check-in, intended group membership, and intended effective policies with `applied:true`. Target visibility or policy membership alone is insufficient.
- Check RTR in the destination when RTR access is part of the requested result. Timeout fallback metadata, command acceptance, or a session record is not a successful command; require the expected command output and no errors. Close known live sessions when finished.

Use bounded status checks with increasing spacing and useful progress updates. If the job is still running or policies remain unapplied, retain the IDs, report the precise pending condition, and continue useful verification rather than starting a duplicate. A persistent failure requiring external action is a blocker, not success. Do not reboot, reinstall, remove protection, or broaden API scopes as an automatic migration fallback.

## Report the result

Distinguish migrated-and-verified, migrated-but-verification-pending, still running, failed, and excluded hosts. Include source/destination names, job IDs, effective protection/RTR findings, and any requested next step. Leave old source records and unrelated configuration alone unless cleanup was requested. Send email/Teams updates or create Jira/time records only when authorized for this task.
