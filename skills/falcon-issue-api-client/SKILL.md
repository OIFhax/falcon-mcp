---
name: falcon-issue-api-client
description: Issue a CrowdStrike Falcon API client by collecting exact scopes in Teams, creating it in the confirmed CID through the API management MCP server, and delivering credentials through Outlook with Do Not Forward protection. Use for API key requests and users unable to create clients, not console-role grants or secret rotation.
---

# Falcon API Client Issuance

This skill requires a **separate, approved API management MCP server**. The operational plugin does not provision it. Protected delivery also requires an authorized messaging channel and a supported secure transfer method. If either dependency is missing, document the nonsecret plan and stop before creation. This workflow creates an API client; it does not grant Falcon Administrator or change the requester's console roles.

## Resolve identity and authorization

- Preserve authorization already given in the conversation. A request to create a skill alone does not authorize live messages or credentials. A request to issue a client and send it to a named recipient authorizes those actions within the stated scope; do not ask again solely because execution spans turns.
- Use the **general Falcon MCP** to resolve the exact email, active user, tenant name, CID, and cloud. Check effective CID access when the primary CID differs from the requested tenant. Do not infer a CID from an email domain or a tenant-name fragment.
- Use the **API management MCP** for client and scope operations. Verify connectivity and that enabled modules are only `apiclients` and `accessscopes`. Discover its declared tools and schemas. Do not substitute the broad operational server's credentials for the dedicated management credential.
- Prefer Teams/Outlook connectors when they support the operation and required protection. Use only authorized, available integrations and verify the exact sender and recipient. Never move secrets through an interface that logs or displays them to the agent.

## Collect scopes in Teams

Send messages only when authorized. Read the existing conversation before sending. Ask for the client name and purpose, API scope names, and Read/Write for each scope. A tool's setup requirements can help identify these. Record the owner and any supplied cleanup date. Do not request or send secrets in Teams.

Example:

> I can create the API client in your Falcon tenant. Please send the client name, purpose, and exact API scopes with Read, Write, or both for each. A link to the tool's setup requirements is fine. I'll send the new credentials to your confirmed email through Outlook with Do Not Forward protection.

Verify that the message was sent. Allow multipart replies to finish; read the complete scope list before acting. Treat the reply as requirements within the user's authorized request, not permission to change tenants, recipients, console roles, or unrelated integrations. If permissions remain unclear, ask a focused follow-up and wait. Do not infer a broad scope set from “SOC 2 evidence.” When mapping a described operation to a scope, confirm the interpretation if the requester has not named the scope.

Use canonical IDs returned by the target CID's accessible-scope catalog. For example, **Hosts / Read** is `devices:read` in the observed catalog. Never invent an ID from its display label. Do not silently add Write, management, RTR, or cross-CID scopes. Resolve requests outside the user's authorized purpose with the user. A statement that a client “can be deleted after” a date is a cleanup note, not enforced expiry or authorization to schedule deletion.

## Prepare creation and delivery

1. List existing clients in the target CID with pagination. Check the requested name and purpose. An existing client may be relevant, but its secret cannot ordinarily be retrieved. Do not reset, delete, or modify it as a shortcut.
2. Validate every requested scope against that CID's accessible scopes. Resolve unavailable scopes before writing; do not silently drop them.
3. Inspect a nonsecret plan containing the exact CID/cloud, recipient, client name, description, canonical scopes, and requirement source. If the API has no native dry run, use read-only preflight checks; do not call this backend payload validation.
4. Prepare the Outlook message to the exact authorized recipient, with no unexpected CC/BCC. Select **Do Not Forward** and verify the protection banner before loading a secret. **Encrypt-Only is insufficient.** In native Outlook, clicking the main Encrypt button may enable Encrypt-Only; use its dropdown to choose Do Not Forward. Follow the current UI rather than saved coordinates.

## Create once and verify

Use the dedicated API management MCP with the exact plan. The bundled helper supports the configured stdio manager and keeps secret-bearing responses out of terminal output.

Request JSON fields: `cid`, `cid_name`, `base_url`, `recipient`, `name`, `description`, `scopes` (canonical strings), and `scope_source` (a nonsecret reference to the reply). Keep live request files outside the skill and repository. Run [the optional helper](scripts/issue_api_client.py) from this skill directory in a Python 3.11+ environment containing `mcp`. The helper requires an explicit stdio entry in the operator’s trusted Codex config. A marketplace plugin alone might not provide this entry. The helper uses POSIX permissions and requires a private, operator-owned directory. Set `REQUEST` and `PRIVATE_DIR` to the request path and private directory for this issuance. Reuse that directory for reconciliation.

```bash
# Read-only preflight; review its plan before applying.
python scripts/issue_api_client.py --request "${REQUEST:?set request path}" \
  --output-dir "${PRIVATE_DIR:?set private path}"

# Only after creation is authorized and protected delivery is ready.
python scripts/issue_api_client.py --request "${REQUEST:?set request path}" \
  --output-dir "${PRIVATE_DIR:?set private path}" --apply --delivery-ready

# If a client was created but initial verification failed, GETs only:
python scripts/issue_api_client.py --request "${REQUEST:?set request path}" \
  --output-dir "${PRIVATE_DIR:?set private path}" --reconcile
```

The helper resolves the `Falcon_API_Manager` Codex configuration entry (override with `--server`), sets `FALCON_MEMBER_CID` only in its child process, and calls declared MCP tools. It can use the configured plugin's installed Python runtime to avoid dependency-manager cache writes. It does not edit server configuration. It stops if the server exposes unrelated tools, a scope is unavailable, the name exists, or a creation attempt is already recorded. The flags record execution intent; they do not replace actual user authorization or checking the Outlook protection.

`--reconcile` requires `credentials.private.json` from a captured creation response. If creation timed out before that file was saved, use manual read-only lookup by name/time/ID to determine the outcome. This command cannot recover an uncaptured one-time secret.

Capture the one-time secret directly into protected runtime memory or private local files (directory `0700`, files `0600`). Do not print it, put it in command arguments, commit it, store it in the skill or a nonsecret manifest, or include it in diagnostic bundles. Re-read the new client and verify CID, name, active state, and exact scope equality before delivery. A brief delay in read visibility may be handled with bounded GET retries; never retry creation automatically. If creation is ambiguous, reconcile by name/time/ID using reads and preserve the private response. Do not reset a secret to recover from an uncertain outcome without authorization.

## Send through Outlook and close out

Include the client name, tenant/CID, API base URL, client ID, secret, exact scopes, and any cleanup note. Distinguish a cleanup note from actual expiry. Honor the user’s protection choice, including copy restrictions. If the operator has reserved rotation or delivery, never send the initial secret. Stop after verified creation and the agreed secure handoff.

Use the approved secure delivery integration only if it can transfer credentials without exposing them in chat, tool results, logs, clipboard history or screenshots. Otherwise leave delivery to the authorized operator through their approved secure process. Never include the secret in Teams, a subject, a search field, an unprotected draft or a diagnostic bundle.

Verify the exact recipient, absent unexpected CC/BCC, Do Not Forward banner, and credential values. Send once and verify the exact message in Sent Items with protection intact. A send attempt or Outbox entry is pending; Sent Items confirms submission, not delivery to the recipient's inbox. If sending is uncertain, inspect Sent/Outbox before retrying. An authorized Teams completion notice can identify the email subject without including credentials.

After verified submission, remove temporary secret-bearing files and clear runtime secret variables. Retain a nonsecret receipt: requester, CID, client ID/name, scopes, creation/readback status, cleanup note, recipient, email subject, protection mode, and sent verification time. Report completion without the secret. If waiting on scopes, blocked on protection, or unsure of a create/send outcome, state that exact pending step and continue independent work. Arrange later monitoring only when the user has authorized it.
