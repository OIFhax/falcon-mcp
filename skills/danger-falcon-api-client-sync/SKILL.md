---
name: danger-falcon-api-client-sync
description: Compare and replicate approved Falcon API client permissions across exact home and child CIDs with a dedicated API management MCP server. Use for dry runs, filtered scope updates and verification of existing clients.
---

# Falcon API client scope synchronization

Use this skill for existing API clients. Start with a read-only comparison. Installing this skill grants no access and creates no API manager.

## Verify the two connections

- Use the operational Falcon MCP server to verify the cloud, tenant names, customer IDs (CIDs), and parent or child relationships. Resolve ambiguity before selecting any clients.
- Use a separate, approved Falcon API management MCP server for all API client and access scope work. It requires its own management credential. Check `falcon_startup_check` on that connection. Require connectivity, modules limited to `apiclients` and `accessscopes`, and declared tools limited to those modules and core utilities. If these checks fail, stop and report the configuration gap.
- Use the minimum management permissions needed. Verify `api-client-mgmt:read` for comparison and `api-client-mgmt:write` for an approved update in the applicable tenant. Never grant the manager additional permissions, expose raw OAuth tools or switch to a broader credential as a shortcut.
- Keep credentials in the approved protected configuration outside the repository. Never print environment values, client secrets, raw management responses or diagnostic bundles. Store any target identifiers or before/after records in a private location.
- For member CIDs, verify the manager supports the declared routing argument or use an isolated, approved manager instance scoped to the member. Confirm the tenant in returned client records. Never change the shared tenant setting during a run.

## Read the exact source and targets

Inspect the live schemas for the manager's declared tools. The following names correspond to the generated FalconPy operations in compatible API managers. If a tool differs or is absent, inspect the actual capabilities and stop if there is no supported equivalent.

| Operation | Tool |
| --- | --- |
| List client IDs, paginating through all pages | `falcon_api_clients_get_all_api_client_ids_for_customer` |
| Read client details using the selected IDs | `falcon_api_clients_get_api_clients` |
| Obtain scopes assignable in the current CID | `falcon_api_clients_get_accessible_scopes` |
| Resolve catalog names and scope details if needed | `falcon_access_scopes_query_access_scopes_external`, `falcon_access_scopes_list_access_scopes_external` |
| Update a single existing, verified client | `falcon_api_clients_update_api_client` |

1. Obtain the authorized source CID and client ID or resolve a unique exact name in that CID. Verify the account's owner, purpose, state and actual canonical scope set.
2. Resolve the approved CID list using the operational connection. For each target CID, use the manager to paginate IDs and retrieve details in bounded batches. Name fragments can help locate candidates. They cannot select a write target.
3. Match the exact intended client ID, name, owner and CID. Exclude the source. Mark duplicate, missing, inactive, ambiguous or out-of-scope clients as blocked. Never create a client to fill a gap.
4. Read each target's current scopes and the assignable scope catalog in that target CID. Preserve a private before-state for comparison. Do not infer OAuth scopes from a human user's role names.

## Compare before writing

Build a read-only plan even if the manager has no native dry run. For each target, calculate the following sets.

- Unavailable scopes are source scopes absent from the target's assignable catalog.
- For an exact copy, block any target with unavailable scopes. For an explicitly authorized filtered copy, propose only the intersection of source and assignable scopes.
- Additions are proposed scopes absent from the current set. Removals are current scopes absent from the proposed set. For an addition-only request preserve current grants. If the intended grant set cannot be assigned, stop for that target.
- Record unchanged clients separately. Flag new write permissions, privileged capabilities, permission removals and excluded tenants for review. An exact replacement can remove unrelated grants and interrupt integrations.

Report processed CIDs, matched targets, additions and removals, omitted scopes, no matches, exclusions and errors. Resolve any expansion, reduction or change from an exact to a filtered copy with the authorized operator. An uploaded list, a matching name or a request for a comparison alone never authorizes writes.

## Apply and verify

1. Apply only the operator-authorized plan. Re-read the exact source, target and availability immediately before each change. Stop on drift. Serialize any writes sharing a tenant context.
2. Use the declared update operation for one client, passing its ID through the documented `ids` parameter and the reviewed scopes in the supported request body. Preserve other client settings. Set `confirm_execution=true` only if exposed by the live schema and authorized. Do not rotate secrets, reset credentials, create or delete clients.
3. Inspect the MCP status, nested Falcon errors and per-client results. Re-read each changed client and compare the CID, identity, active state and canonical scope set with the plan. A submitted update alone does not prove success.
4. For a 403, check the manager credential, member routing and target scope catalog. Never retry with broader permissions. After a timeout, conflicting result or rate limit, reconcile by reading current state before resuming. Preserve failed and uncertain rows without replaying successful updates.
5. Report dry run or apply, counts by outcome, omitted scopes, readback results and exact unresolved actions. Keep the report free of secrets. If a rollback is requested, compare the current state with the saved baseline and restore only the approved changes after verifying no intervening drift.
