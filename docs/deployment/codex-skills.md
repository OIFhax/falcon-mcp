# Falcon MCP skills for Codex

[Install the plugin](codex-plugin.md) once to load the server and these 20 skills together.
In a new local chat, select the Falcon MCP skill from the skills picker or describe the task by
name. If Codex shows a plugin prefix, choose the name offered by the picker. The links below open
the instructions for each workflow.

## Try these first

### Check skill discovery

> Use `$falcon-mcp:falcon-alerts-detection-triage`. Explain which identifiers and permissions you would need to
> investigate one alert. Make no tool calls or changes.

### Check the connection

> Run the Falcon startup check and summarize the region, connection status and available modules.
> Do not display credentials, tool history or incident data.

### Plan an investigation

> Use the incident timeline skill to plan a read-only investigation for one approved tenant.
> Ask me for the tenant and time window if missing. Do not contain hosts or send messages.

## Investigations and response

| Skill | Use it to |
| --- | --- |
| [`falcon-alerts-detection-triage`](../../skills/falcon-alerts-detection-triage/SKILL.md) | Prioritize alerts, check detection context and record gaps. |
| [`falcon-hunt-execution-persistence`](../../skills/falcon-hunt-execution-persistence/SKILL.md) | Investigate unusual execution, startup and persistence activity. |
| [`falcon-hunt-identity-lateral-movement`](../../skills/falcon-hunt-identity-lateral-movement/SKILL.md) | Correlate sign-ins, privileged activity and movement between hosts. |
| [`falcon-hunt-c2-exfiltration`](../../skills/falcon-hunt-c2-exfiltration/SKILL.md) | Investigate suspicious connections and potential data transfers. |
| [`falcon-investigate-incident-scope-timeline`](../../skills/falcon-investigate-incident-scope-timeline/SKILL.md) | Build a timeline, identify affected assets and separate confirmed events from leads. |
| [`falcon-investigate-weak-password-posture`](../../skills/falcon-investigate-weak-password-posture/SKILL.md) | Assess identity risk without collecting password values. |
| [`falcon-response-containment-recovery-plan`](../../skills/falcon-response-containment-recovery-plan/SKILL.md) | Plan containment, recovery, validation and rollback for affected assets. |
| [`falcon-admin-user-ip-history`](../../skills/falcon-admin-user-ip-history/SKILL.md) | Correlate a user's activity with hosts and observed IP addresses. |

## Endpoints and tenants

| Skill | Use it to |
| --- | --- |
| [`falcon-endpoint-troubleshooting`](../../skills/falcon-endpoint-troubleshooting/SKILL.md) | Investigate host state, sensor health, policy problems and RTR readiness. |
| [`falcon-rtr-mac-reboot`](../../skills/falcon-rtr-mac-reboot/SKILL.md) | Plan a macOS notice or an approved reboot and verify the outcome. |
| [`falcon-migrate-hosts`](../../skills/falcon-migrate-hosts/SKILL.md) | Validate a single host or a batch list and plan a move between CIDs. |
| [`falcon-rollback-cid-migration`](../../skills/falcon-rollback-cid-migration/SKILL.md) | Verify original settings and reverse an authorized host migration. |

## Accounts, support and maintenance

| Skill | Use it to |
| --- | --- |
| [`falcon-mirror-user-access`](../../skills/falcon-mirror-user-access/SKILL.md) | Compare users, groups, roles and effective CID access before a grant. |
| [`falcon-troubleshoot-login-mfa`](../../skills/falcon-troubleshoot-login-mfa/SKILL.md) | Diagnose login and MFA enrollment issues, including missing home-CID roles. |
| [`falcon-message-center-submit-support-ticket`](../../skills/falcon-message-center-submit-support-ticket/SKILL.md) | Prepare and track a support case. Verify the case number after approved submission. |
| [`falcon-issue-api-client`](../../skills/falcon-issue-api-client/SKILL.md) | Plan scoped API access, perform approved issuance and verify protected handoff. |
| [`danger-falcon-api-client-sync`](../../skills/danger-falcon-api-client-sync/SKILL.md) | Compare existing API clients across CIDs and reconcile approved scope changes. |
| [`falcon-sync-upstream-and-refresh`](../../skills/falcon-sync-upstream-and-refresh/SKILL.md) | Maintain an authorized fork and, when requested, refresh an existing Docker deployment. |

## Compliance evidence

| Skill | Use it to |
| --- | --- |
| [`falcon-compliance-hitrust-evidence-collection`](../../skills/falcon-compliance-hitrust-evidence-collection/SKILL.md) | Collect and validate evidence for a defined HITRUST request. |
| [`falcon-compliance-soc2-malware-evidence-collection`](../../skills/falcon-compliance-soc2-malware-evidence-collection/SKILL.md) | Validate SOC 2 malware evidence against inventory and policy requirements. |

## What the operator supplies

- An approved Falcon client, API region and target CID.
  [Request a Falcon API key](codex-plugin.md#request-a-falcon-api-key) from your Falcon API administrator.
  Start with read scopes. A listed
  tool can still require an additional permission, module or product license. Scope and tenant
  access must be verified separately for each operation.
- Real Time Response (RTR) needs the appropriate Falcon permissions, a reachable host and a
  response policy that allows the requested action. A notice test, reboot and containment each
  have different effects. Follow the operator's authorization for each action.
- API client issuance and synchronization require a separately approved API management MCP
  connection. The plugin ships the workflow instructions. It does not install that connection,
  issue credentials or grant the operator any role. The optional issuance helper expects a
  supported POSIX environment and a dedicated stdio manager entry in Codex configuration.
- Messaging, protected credential delivery, evidence repositories and ticketing outside Falcon
  require the relevant approved integrations. Stop at a draft if the integration or authorization
  is missing. Use the Message Center workflow only with a supported Falcon support entitlement.
- The access comparison helper uses a separate streamable HTTP endpoint. With this plugin's
  default local stdio connection, use the skill's direct MCP steps instead. Docker maintenance
  applies only to a separately managed Docker deployment.

## Using the supporting files

Open the selected skill's directory to find its playbooks, scripts and templates.
For a migration, make a private copy of the [blank input template](../../skills/falcon-migrate-hosts/assets/migration-list-template.csv).
Keep filled lists, evidence and review notes outside the checkout and the plugin cache.
For example, inspect the input validator without contacting Falcon by running the following
command from the repository root.

```bash
uv run --locked --no-dev --no-env-file python skills/falcon-migrate-hosts/scripts/normalize_migration_list.py --help
```

Inspect the plan and live tool schema before an approved change. Record the result and verify
the final state. A timeout leaves the outcome unknown until a read confirms it.
