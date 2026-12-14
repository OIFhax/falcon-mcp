---
name: falcon-troubleshoot-login-mfa
description: Diagnose human CrowdStrike Falcon console sign-in and MFA enrollment failures, especially a blank QR code and missing manual key after a reset. Use Falcon MCP to check home-CID access and verify an authorized recovery.
---

# Troubleshoot Falcon console login and MFA

## Identify the failing step

Record the sign-in route and cloud, the last successful step, the exact error, the time and time zone of the attempt, and any prior tests or resets. Distinguish the organization's identity provider (IdP) sign-in or challenge from Falcon's own “Set up Falcon MFA” page. For an IdP-side error, follow the organization's IdP recovery process. If Falcon displays both setup instructions and a blank area for the QR code and manual key, investigate enrollment. If the user already reproduced the issue in a private window, move on to the account checks. Keep passwords, QR images, setup keys, session tokens and one-time codes out of chat, diagnostics and support tickets.

## Check the account and home tenant

1. Run `falcon_startup_check`. Read `falcon://user-management/users/fql-guide`, search the exact sign-in email with `falcon_search_users`, then read its UUID with `falcon_get_user_details`. Verify the exact account, active status, home customer ID (CID) and cloud. Reconcile ambiguous or conflicting results before changing the account. Treat an omitted factors or last-login field as unknown.
2. Compare the user's **effective roles in their home CID** with the approved role baseline or an authorized reference user's intended home-CID roles. Use `falcon_get_user_role_grants` and paginate to completion. Include inherited grants in the effective view and inspect direct grants separately when tracing a difference. A user can share a Flight Control group and have matching access to child CIDs while still missing roles in the home tenant. If a group is expected to supply the role, check its actual CID/role assignment.
3. For a confirmed gap, identify the specific missing entitlements and the account and CID where they belong. With authorization, restore just the intended access and read back effective `(cid, role_id)` pairs in scope. A login complaint by itself does not authorize copying another user's permissions, widening a shared group's grants or adding an administrator role. Use the existing `falcon-mirror-user-access` skill when the user specifically requests access mirroring.

## Verify recovery

- If Falcon MFA enrollment still needs a fresh start and a reset is authorized, apply it once to the exact account after verifying any role repair. Read `falcon://user-management/safety-guide` for the write. Call `falcon_perform_user_action` with `action_name="reset_2fa"`, `user_uuids=[verified_uuid]`, and `confirm_execution=true`.
- If the wrapper returns `submitted`, inspect only the authorized, redacted records for this operation in `falcon_get_tool_io_history` for `falcon_perform_user_action`. Match the reset action, its single UUID and the UTC attempt time in the same history entry. HTTP success, an error-free Falcon response body and one resource affected verify the write. Record the UTC time and trace ID when available. If a receipt is missing or ambiguous, report the reset as unverified and reconcile the original write before retrying.
- Have the user start a fresh sign-in through the usual route and confirm whether they could complete enrollment and reach Falcon. The user can report the outcome without sharing the QR code or manual key. On a remaining failure, obtain the attempt time, time zone, failing step and error. Use the existing technical support case when available and keep repeated resets from obscuring the evidence.
- If both a home-CID role correction and a fresh MFA reset preceded a successful login, report the sequence and the user’s outcome. The sequence alone does not establish which change restored enrollment. When asked to close a case, record the verified steps and outcome on the actual vendor Technical Support case, then verify its status. A Falcon Complete referral may have a different number.
