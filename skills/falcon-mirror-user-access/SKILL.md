---
name: falcon-mirror-user-access
description: Mirror a CrowdStrike Falcon human user's roles, Flight Control user-group membership, effective CID access, and effective CID-role access to one or more target users. Use for requests to create Falcon users like another user, clone or copy Falcon access, reproduce roles across child CIDs, or validate that users match a reference account through a Falcon MCP server.
---

# Falcon Mirror User Access

Mirror effective access safely through the Falcon MCP User Management and MSSP (Flight Control) tools. Use the installed stdio tools directly in Codex. The bundled helper is optional and requires a separately configured, trusted streamable HTTP endpoint.

## Preconditions

- Require an explicit user request before creating accounts or changing access.
- Use a Falcon MCP instance with User Management and MSSP modules enabled.
- Require the API client scopes needed for user reads/writes and Flight Control membership reads/writes.
- Never place Falcon credentials, tokens, passwords, CIDs, role IDs, or user UUIDs in this skill.

## Workflow

1. Run `falcon_startup_check`, verify the intended tenant, read the user and MSSP safety guides, and inspect the declared tool schemas. Resolve exact users with `falcon_search_users` and `falcon_get_user_details`. Read the user FQL guide before filtering. For the HTTP helper, specify the approved URL explicitly. Never assume a local port points to the correct server.
2. Prepare a dry run using the following checks.
   - Resolve the source by exact email.
   - Read the source's primary CID, direct role grants across all CIDs, Flight Control user groups via `falcon_query_mssp_user_group_members`, and paginated effective grants.
   - Resolve every target by exact email and avoid duplicate creation.
   - Validate missing-user payloads with `falcon_create_user` and `validate_only=true`.
   - Report missing and extra direct assignments, groups, CIDs, and effective CID-role pairs.
3. Inspect the plan. Stop on source ambiguity, malformed target specifications, API errors, or extra effective target access that the user did not authorize removing.
4. Apply only the changes authorized by the user. For stdio, use `falcon_create_user`, `falcon_add_mssp_user_group_members` and `falcon_grant_user_roles` as needed. For the optional helper, use `--apply`. Follow these constraints.
   - Create only missing accounts under the source primary CID.
   - Add only missing source user-group memberships.
   - Grant only missing source direct roles, grouped by CID.
   - Never revoke extra roles or remove extra groups.
5. Validate after apply. Require each target to be present and active, with no missing source group, direct-role, CID, or effective CID-role access.

## Optional HTTP helper

Use only with an independently verified, approved HTTP MCP deployment. The plugin runs on stdio and needs no HTTP server for direct tool use. The helper cannot supply custom authentication headers. If the deployment requires these, use the configured Codex tools. Keep authentication enabled.

Run in a Python 3.11+ environment with the `mcp` package. Use the absolute path to [the helper](scripts/mirror_falcon_user_access.py). Set the variables below to the verified endpoint URL without credentials, exact reference email, and target in `FIRST|LAST|EMAIL` format. Repeat `--target` for additional people.

```sh
python "$SKILL_DIR/scripts/mirror_falcon_user_access.py" \
  --endpoint "${FALCON_MCP_URL:?set approved endpoint}" \
  --source "${REFERENCE_EMAIL:?set reference}" \
  --target "${TARGET_USER:?set target}"
```

Review the dry run before any authorized apply. Keep the account data in a protected workspace. Run the same command with `--apply` only if the plan matches the request. If grants or memberships exceed the helper's limits, inspect all pages using the declared tools.

## Safety Rules

- Read `falcon://user-management/safety-guide` and `falcon://mssp/safety-guide` before writes when using tools manually.
- Set `confirm_execution=true` only for the exact planned writes.
- Treat effective access as `(cid, role_id)`. Grant-path differences can be redundant without changing permissions.
- Report extra effective access separately from redundant direct or inherited grant paths.
- Do not revoke extra access automatically. Require a separate explicit request, rediscover current state, and validate the exact revocation set first.
- Paginate `falcon_get_user_role_grants` with `limit=500` and increasing offsets. Never compare only the first page.
- Preserve existing active users. Do not recreate, disable, reset, or delete them.

## Result Standard

Report:

- Which accounts were created versus already present.
- Which group memberships and direct-role grants were added.
- Account status for every target.
- Whether direct source assignments are present.
- Whether effective CID and CID-role sets match the source.
- Any extra effective access or redundant assignment paths left unchanged.

Do not claim success from submitted writes alone. Claim completion only after read-back validation.
