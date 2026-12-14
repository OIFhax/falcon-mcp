# Mac notice and reboot mechanics

## Evidence and limits

The acknowledgement workflow uses a macOS dialog through Falcon RTR, an explicit positive response, a separate `restart -Confirm`, and verification of a new boot time and restored Falcon connectivity. Run the GUI command as the logged-in user through `launchctl asuser` and `sudo -n -u`. This procedure does not implement deferred or forced restart, locked-screen interaction, or unattended fleet rollout.

The bundled payload builder generalizes the notice to discover the console user. It is an offline generator. Its parser, shell syntax, AppleScript compilation, and argument passing can be tested without displaying a notice. Validate delivery on an authorized pilot before relying on a changed payload or user experience.

## Tool selection and CID routing

Discover current schemas instead of inventing wrappers. The full Falcon MCP provides these relevant tools:

- `falcon_startup_check`
- `falcon_get_host_details` (`ids`, not `device_ids`, in the observed version)
- `falcon_raw_hosts_get_online_state_v1` with `parameters: {"ids": [aid]}`
- `falcon_init_rtr_session`
- `falcon_execute_rtr_admin_command`
- `falcon_check_rtr_admin_command_status`
- `falcon_delete_rtr_session` and session-details tools for cleanup

Verify the required subset of `real-time-response:read`, `real-time-response:write`, and `real-time-response-admin:write`. Missing-scope errors warrant checking the specific operation and granted scopes through the API manager. `40305: Host not accessible from this CID` can indicate incorrect member-CID routing. Verify the owning CID before considering scope changes.

If exposed tools cannot select a member CID, a temporary local instance of the already installed full Falcon MCP can use the same protected configuration with these process-local settings:

```text
FALCON_MCP_CONFIG_FILE = existing full Falcon MCP credential configuration path
FALCON_MEMBER_CID = confirmed owning member CID
FALCON_MCP_MODULES = rtr
```

Discover the active plugin root, interpreter, and launcher from its installed configuration. Do not hardcode a cache version, reuse the previous host's CID, overwrite persistent settings, copy credentials into a script, or print credential contents. The API manager's API-client-only module set is not an RTR execution server.

The plugin launcher is `python -m falcon_mcp.codex_plugin` through its own virtual environment. A temporary MCP client can follow this pattern after verifying that launcher still matches the installation:

```python
import json
import os
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

def decode(result):
    if result.isError:
        raise RuntimeError("MCP call failed; inspect the non-secret error details")
    data = json.loads(next(c.text for c in result.content if c.type == "text"))
    if isinstance(data, dict) and (data.get("error") or data.get("errors")):
        raise RuntimeError("Falcon returned an error; do not continue the workflow")
    return data

async def member_startup(plugin_root, interpreter, config_file, member_cid):
    params = StdioServerParameters(
        command=str(interpreter),
        args=["-m", "falcon_mcp.codex_plugin"],
        cwd=str(plugin_root),
        env={**{k: v for k, v in os.environ.items() if k in {"PATH", "HOME", "TMPDIR", "LANG"}},
             "FALCON_MCP_CONFIG_FILE": str(config_file),
             "FALCON_MEMBER_CID": member_cid,
             "FALCON_MCP_MODULES": "rtr"},
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as client:
            await client.initialize()
            return decode(await client.call_tool("falcon_startup_check", {}))
```

Keep subsequent calls in an equivalent open client context. Session IDs and cloud request IDs live in Falcon and can be queried from a later client connection. A successful MCP transport response may still contain a Falcon error object; inspect both layers.

## Baseline and interactive user

Initialize a session using the exact AID, an informative origin, and `queue_offline: false`. Inspect the returned device ID, platform, session ID, and queuing state. Do not issue a command if the session target or tenant is uncertain.

Read the boot time with a short admin `runscript`:

````text
runscript -Raw=```/usr/sbin/sysctl -n kern.boottime``` -Timeout=30
````

The output includes `{ sec = <epoch>, usec = <fraction> }`. Preserve the epoch and capture time; compare epochs rather than localized date strings. A local sandbox may deny `sysctl`; a targeted RTR read succeeded in the tested environment. Do not use local boot time for a remote target.

Read the interactive user with `/usr/bin/stat -f '%Su' /dev/console`, then resolve their UID using `/usr/bin/id -u "$console_user"`. Reject root, loginwindow, setup accounts, and missing users. A valid console user does not prove the screen is unlocked; only the actual returned acknowledgement satisfies this workflow.

The GUI invocation is:

```sh
/bin/launchctl asuser "$console_uid" /usr/bin/sudo -n -u "$console_user" /usr/bin/osascript ...
```

Running `osascript` directly as the RTR/root or local sandbox process can fail with “No user interaction allowed.” Do not treat that as acknowledgement or fall through to reboot.

## Generate and send a notice

From the skill directory, generate JSON locally; these commands have no endpoint side effects. Alternatively, use the helper's absolute path:

```sh
python3 scripts/build_macos_notice.py
python3 scripts/build_macos_notice.py --mode reboot --timeout-seconds 180
python3 scripts/build_macos_notice.py --title 'Maintenance test' --intro 'Please confirm that you can see this message.'
```

Optional `--title` and `--intro` customize the title and introductory text while keeping the mode-specific consequence text, buttons, and response tokens fixed. The default remains a notice-only test; its fixed text says no reboot is scheduled. Real-reboot text states that selecting “Ready to reboot” permits an immediate restart, asks the user to save work, and explains that Cancel or expiry stops the reboot. Custom text is passed as safely quoted AppleScript arguments, including quotes, newlines, backticks, and dollar signs, rather than inserted into AppleScript source. Keep the introduction short enough for screenshots and consistent with the fixed consequence text. An offline check does not replace authorized on-Mac validation of the customized notice.

Read the result, take only its `rtr_command` object as the tool arguments, and add the verified `session_id`. Call `falcon_execute_rtr_admin_command`. The generated payload is inline and does not depend on a file existing on the remote Mac. A compiled script placed on the controller's `/private/tmp` is not available on another endpoint unless separately delivered and verified.

The helper defaults to a notice-only test. Real-reboot mode describes the consequence but still only displays a notice. It never executes the restart. The dialog timeout is 30–540 seconds with 30 seconds of extra RTR execution time; honor any tighter limit in the live tool. A long API wait parameter is not a substitute for the script's `-Timeout` setting.

After command submission, poll `falcon_check_rtr_admin_command_status` with the returned `cloud_request_id` and `sequence_id: 0`. Handle additional chunks if the API indicates them. Keep polls bounded by the script timeout and a reasonable transport margin.

| Result after removing line endings | Meaning |
| --- | --- |
| `NOTICE_ACKNOWLEDGED` | Notice-only test reached the user; no real reboot permission |
| `READY_TO_REBOOT` | Positive response for the real-reboot notice; check the host/authorization gate before restarting |
| `CANCELLED` | Stop this host's sequence |
| `TIMED_OUT` | Stop; silence is not consent |
| `NO_INTERACTIVE_USER` | No suitable console user; stop and report |
| Any error, stderr, extra text, or unrecognized output | Stop and inspect; never infer acknowledgement |

Record notice mode, AID, CID, session, request ID, response, and time. Do not reuse an acknowledgement for a different host or later operation. For altered notice wording or SwiftDialog, preserve the agreed meaning and validate its actual response codes and dependencies before execution.

## Restart and verify

After the required acknowledgement and current authorization, call `falcon_execute_rtr_admin_command` with:

```json
{
  "base_command": "restart",
  "command_string": "restart -Confirm",
  "persist": false
}
```

Add the verified session ID. This restarts the Mac immediately; it does not include a user prompt or countdown. The observed API accepted `restart` without `-Confirm` but command status returned `Please confirm command by adding '-Confirm'` on stderr. That was a non-execution result, despite `complete: true`. `help restart` was not available through the observed read-only API path; do not depend on that probe to establish success.

Preserve the cloud request ID. The successful test reported `Restarting <hostname>` with empty stderr. If the connection drops, check this request and the host's boot time before considering a retry. An accepted command followed by a lost connection is not evidence that another restart is needed.

Allow the endpoint to return, check fresh Falcon online state, and obtain `kern.boottime` again over RTR. Success requires a new boot epoch later than the baseline and restored connectivity. The host-details API can lag; a fresh RTR read is stronger than stale `last_seen` metadata. The user may need to log in or unlock the Mac before the administering Codex session resumes.

Close the session when finished. If init reused the workflow's original session, clean it up after verification; avoid deleting sessions unrelated to this task. Include unresolved verification honestly in the status update.
