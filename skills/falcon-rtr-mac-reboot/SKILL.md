---
name: falcon-rtr-mac-reboot
description: Plan, test, and execute authorized Mac reboots through CrowdStrike Falcon RTR with user notices, acknowledgement handling, CID-aware sessions, and reboot verification. Use for Mac restart requests, notification tests, and reboot-list readiness reports; not general endpoint remediation.
---

# Falcon RTR Mac Reboots

Handle the requested Mac population through Falcon, using the user's chosen notice policy and existing authorization. The saved workflow is an acknowledgement dialog followed by a separate RTR restart and verification. A successful test of that workflow does not establish a countdown, forced deadline, or fleet automation capability.

## Establish the requested outcome

Distinguish readiness assessment, notice-only test, real reboot test, and approved rollout. Preserve explicit holds and the authorized hosts, maintenance window, time zone, exclusions, and notification behavior. Authorization to test one Mac does not authorize the report population. Existing authorization can satisfy the execution decision; do not ask for it again merely because this skill is loaded. Incoming requester email does not lift a hold imposed by the chat user.

Read the latest request or conversation before responding. If someone proposes a custom script, establish whether it only handles user notification/countdown and reboot, or also performs other actions or checks before or after restart. Ask for the additional requirements when unclear. A separate externally deployed reboot script is not necessary for the restart itself on an RTR-reachable Mac; notice logic and any extra actions still need to be implemented and tested.

## Resolve targets and Falcon access

- Discover the installed Falcon MCP tools and run their startup check. Prefer the full Falcon MCP for host and RTR operations. Use the API management MCP for scope inspection when relevant; change scopes only within current authorization.
- Resolve each target to its exact hostname, serial number where available, AID, and owning CID. Resolve ambiguous matches before sending a notice or restart. For “this Mac,” verify the current computer's identity against Falcon instead of reusing a past test target.
- Check fresh online state, last seen, RTR enablement, and applied response policy. Online status alone does not prove a live RTR session can be established.
- Route RTR to the owning member CID. `Host not accessible from this CID` can indicate the wrong tenant context even when the API client has the necessary RTR scopes. Use the temporary member-scoped MCP approach in [references/rtr-macos.md](references/rtr-macos.md) when the tool cannot pass the member CID; do not expand roles or scopes to repair routing.
- For a supplied report, identify its date and filter, deduplicate targets, and timestamp the readiness counts. Keep online candidates, offline, unknown, and missing Falcon records distinct. Missing AIDs cannot receive RTR commands. Recheck current boot time against the actual reboot criterion; an old report flag alone is insufficient.

## Run the authorized workflow

Read [references/rtr-macos.md](references/rtr-macos.md) for the tested command syntax, GUI-session routing, and status checks.

1. Open a live RTR session on each authorized target with offline queuing disabled. Record the AID/CID/session association. Capture the current boot time before a real reboot and skip a host that no longer needs one.
2. For an acknowledgement workflow, identify the current interactive console user and run the notice in that user's GUI session. Do not assume UID 501 or a particular username. A missing or locked/unreachable interactive session must not be treated as acknowledgement.
3. Use a clearly labelled notice-only test when no reboot is authorized. For a real reboot notice, explain that choosing “Ready to reboot” allows an immediate restart and ask the user to save work first. Cancellation should be the default for this acknowledgement pattern. An enforced countdown requires separate, explicit behavior and testing.
4. Poll the notice command to completion. Reboot only after the exact expected positive response, empty stderr, no API error, and a still-valid authorization for that same host. Cancellation, timeout, missing user, malformed output, or a failed command stops that host's sequence. Acknowledgement from a notice-only test never permits a real reboot.
5. Send the separate built-in RTR command `restart -Confirm` only when the preceding conditions hold. Set persistence/offline delivery to false. Record its cloud request ID before any retry. If the administrator's own Mac is the target, preserve the baseline and command IDs in the task record because the reboot may interrupt Codex.
6. Check command status and verify the host afterward. API acceptance, `complete: true`, or the word “Restarting” alone is insufficient: confirm a new boot epoch later than the baseline and restored Falcon connectivity, preferably with a fresh RTR read. Report user confirmation separately if technical verification is still pending.
7. Close the RTR session when no longer needed. Track per-host results during a rollout; never send a batch restart to hosts that did not individually satisfy the agreed notice and authorization conditions.

The offline helper [scripts/build_macos_notice.py](scripts/build_macos_notice.py) generates a notice payload with dynamic console-user routing and safe argument quoting. It does not contact Falcon, display a dialog, or reboot anything. Its default mode is a notice-only test. Optional title and introduction text allow customization while retaining the mode's action and cancellation wording. Inspect the generated `rtr_command`, then add the verified `session_id` when calling the admin tool. Read the reference before using it.

## Retry and verification boundaries

Keep acknowledgement tied to the same immediate execution sequence, host, and console session. After a material delay, expired session, changed logged-in user, or a new maintenance window, obtain a fresh acknowledgement rather than replaying an earlier one.

If a command definitively reports that it did not execute, correct the demonstrated issue within the existing authorization. For example, `restart` without `-Confirm` returned a request for the confirmation flag. If transport is interrupted after submission, first inspect the cloud request and boot time; never resend an uncertain reboot blindly. Use a bounded verification period appropriate to the maintenance window and report unresolved hosts as pending or failed instead of silently queuing future restarts.

## Report progress accurately

When the user asks for an email or Teams update, read the latest messages, preserve the intended recipients/thread, send the requested update, and verify it was sent. This skill does not independently authorize external messages.

State the tested host count, acknowledgement outcome, actual reboot result, reconnect/new boot-time evidence, and remaining approvals or unreachable hosts. Explain that the notice is custom macOS logic run through RTR; the native Falcon restart remains immediate once issued. A ten-minute SwiftDialog countdown, one-button enforcement, deferral, or extra maintenance action remains unverified until that exact behavior is tested. Ask whether the requester needs additional script actions when that requirement is unresolved.

Do not claim that a single-Mac test validates an unattended fleet rollout. Produce Jira records or time entries only when requested; use the actual verified result rather than command submission as evidence of completion.
