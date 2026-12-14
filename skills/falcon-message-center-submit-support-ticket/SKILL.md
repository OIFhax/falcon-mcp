---
name: falcon-message-center-submit-support-ticket
description: Submit a CrowdStrike product support ticket through the Falcon MCP Message Center, return the vendor case number, and check for updates. Use for vendor escalations about Falcon product behavior or access.
---

# Submit a CrowdStrike product support ticket

Use the operational Falcon MCP server and Message Center case type `fc:falcon-product-support`. This reaches CrowdStrike Product Support. Falcon Case Management creates internal investigation records. A request to draft a ticket ends with a draft.

## Prepare the case

1. Check connectivity and exposed tools with `falcon_startup_check`. Confirm the affected Falcon cloud and customer ID (CID) and the tenant the connector will submit from. If the requested tenant differs, use a verified supported connection for it or clarify which tenant should own the case. The create tool has no tenant override in its documented body.
2. Identify the actual submitting support contact. With the tools exposed in this deployment, resolve their exact verified email via `falcon_raw_user_management_retrieve_user_uuid` with `parameters.uid`, then use `falcon_get_user_details` with that ID to verify the email and CID. An already verified contact UUID also works. The required `user_uuid` is the submitter. Describe any different affected user in the case narrative when authorized.
3. If a ticket already exists, use its Message Center ID from the receipt. When only the case key is known, query candidate case IDs and match the returned `key` before retrieving activities. For a new ticket, use `falcon_query_message_center_case_ids` and `falcon_get_message_center_cases` for a bounded duplicate check in the intended tenant. Reuse a matching case.
4. Draft a short title and a body with product area, impact and scope, expected and observed behavior, reproducible steps, relevant UTC timestamps, diagnostics already tried, and a specific request for Support. Include only facts available for this incident. Distinguish verified results from suspected causes.
5. Before submission, check that authorization covers sending the proposed information to CrowdStrike. Where specific disclosure consent is needed, ask once for the required submitter UUID and the minimum affected account, host, or trace identifiers needed. Reuse explicit approval already given for that payload and destination. Keep passwords, API secrets, MFA enrollment material, cookies and tokens out of case text and attachments. Send sanitized attachments only within the requested scope.

## Submit once

Call `falcon_create_message_center_case` for an authorized submission. Substitute verified values for the placeholders. The description goes in the inner `body` string.

```json
{
  "confirm_execution": true,
  "body": {
    "type": "fc:falcon-product-support",
    "user_uuid": "<verified submitting contact UUID>",
    "title": "<short product symptom and impact>",
    "body": "<observed behavior, evidence, and requested assistance>"
  }
}
```

Inspect the returned content as well as the MCP error flag. The connector can return a Falcon backend error inside a successful MCP envelope. A 400 for a missing user UUID calls for correcting the submitting contact. For a 403, verify the active client, tenant, entitlement and actual scopes. Message Center lookups use `message-center:read` and creation uses `message-center:write`. Use an authorized API-manager connection for a verified missing scope only when the user has authorized that change. If cloud Codex cannot reach Falcon MCP, report the missing connection and preserve the draft.

## Verify and report

- Capture the returned `key` (the ticket number), `id` (the Message Center lookup ID), and `created_time` from the successful response. Report exactly what CrowdStrike issued. If only an ID is returned, label it as such. A trace ID identifies an API request.
- Read back using `falcon_get_message_center_cases` with `ids: [returned_id]`. To check progress, use `falcon_query_message_center_case_activity_ids` with `parameters.case_id`, then `falcon_get_message_center_case_activities` for the resulting IDs. Report a status or response only when its meaning is verified.
- A create receipt with a case key establishes submission even if an immediate lookup or Customer Center search returns nothing. Report that visibility limit and retain the original identifiers. A timeout or empty response without a receipt leaves submission uncertain. Reconcile against existing cases and any available acknowledgement before another create. If still uncertain, report that and stop to avoid a duplicate.
- Return the ticket number, issue, and next step. Send a Teams or email follow-up only when requested, to the intended recipients, using the case number and a brief status.

Reference the [CrowdStrike general product support example](https://github.com/CrowdStrike/psfalcon/wiki/New-FalconCompleteCase#getting-general-support-for-falcon-products) and [Message Center API](https://developer.crowdstrike.com/api-reference/collections/message-center/) when operation names or request fields differ.
