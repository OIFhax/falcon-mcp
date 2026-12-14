<!-- meta:title Codex Plugin -->
<!-- meta:description Install Falcon MCP as a local Codex plugin with required Falcon API credentials and no Docker dependency. -->
<!-- meta:section deployment -->
<!-- meta:link-base /falcon-mcp/ -->

# Install Falcon MCP and its 20 Codex skills

The plugin runs the Python server locally over stdio. Codex starts and stops it using uv and the
locked dependencies in this repository. One plugin install includes the [20 operator skills](codex-skills.md),
their reference guides, scripts and template. You can use it without Docker.

## Request a Falcon API key

**Request a Falcon API key from your Falcon API administrator.** If you already have an approved
client for this use, continue with setup.

You can adapt this request for your administrator.

> Please issue a Falcon API client for [name and work email] to use Falcon MCP for
> [business purpose]. The target is [Falcon tenant or CID and region, if known]. I need
> [modules or tasks] with [read access and any necessary write access, with a reason for each].
> Please confirm the API region and provide the client ID and secret through a secure channel.

If you are unsure which [API scopes](../../README.md#required-api-scopes-by-module) to request,
describe the tasks so your administrator can identify the minimum access. Leave secrets out of the
request and out of Codex chat. Once you receive the credentials, enter them in the
[interactive setup helper](#configure-your-falcon-connection).

## Ask Codex to set it up

Open a trusted clone of the chosen fork in local Codex and paste this request.

> Follow AGENTS.md to install Falcon MCP and all bundled skills from this fork. Check for an
> existing install first. Keep my other plugins and skills intact. Give me the terminal command
> for private credential entry if needed. Verify discovery and connectivity with read-only checks
> and report what remains unverified. Do not make Falcon changes.

For manual setup, follow the steps below. Each operator needs their own approved credentials.
Never paste credentials in a chat or an installation command. The [agent instructions](../../AGENTS.md)
also describe the verification steps.

## Prerequisites

- Git and a Codex CLI with plugin support (`codex plugin --help`).
- [uv](https://docs.astral.sh/uv/getting-started/installation/) available on the PATH used by Codex.
- Python 3.11 or higher. uv can download a compatible Python runtime when one is unavailable locally.
- An approved Falcon API **client ID and client secret** with the
  [scopes needed by your modules](../../README.md#required-api-scopes-by-module).
  Use the [API key request template](#request-a-falcon-api-key).
- Network access to download Python dependencies on first launch and to reach your Falcon API region.

Falcon uses the client ID and secret together to obtain its API access token. Both are required.
The existing `FALCON_MCP_API_KEY` setting protects an MCP HTTP endpoint; it is not a Falcon API
credential and is not used by this stdio plugin.

## Configure your Falcon connection

Choose one fork as your installation source. Both publish the plugin on `main`. Use the HTS fork
for an HTS-managed installation and authenticate Git with your organization's approved account.
If you already have a trusted checkout of the intended version, use that directory.

For OIFhax, clone the public repository.

```bash
git clone --branch main https://github.com/OIFhax/falcon-mcp.git
cd falcon-mcp
```

For HTS-CyberSecurity, clone the internal repository.

```bash
git clone --branch main https://github.com/hts-cybersecurity/falcon-mcp.git
cd falcon-mcp
```

For a new connection, run the setup helper in your own terminal from the cloned repository.
If you already have a working connection, skip to `--check-config`. Running `--configure` replaces
the saved credentials. Confirm the API URL against your approved Falcon region before saving.

```bash
uv run --locked --no-dev --no-env-file python -m falcon_mcp.codex_plugin --configure
```

Enter your client ID, client secret, and Falcon API base URL at the prompts. Credential input is
hidden. The helper saves the connection in `~/.config/falcon-mcp/codex.json`, outside the repository
and plugin cache, with owner-only file permissions (`0600` on POSIX systems). This lets Codex launched
from the desktop use the saved connection without inheriting your terminal's environment. Keep this
file private; it contains your Falcon API credentials.

Check the saved configuration without making a Falcon API request:

```bash
uv run --locked --no-dev --no-env-file python -m falcon_mcp.codex_plugin --check-config
```

This checks local configuration only. Complete the connectivity check below after installation to
verify the credentials with Falcon. The plugin reports a setup error and does not start if the
required credentials are absent.

## Install in Codex

Check for an existing marketplace first with `codex plugin marketplace list`.
If `falcon-mcp` is already registered, check its source and follow [the update steps](#update-or-remove).
For a fresh installation, add the same fork you cloned.

For OIFhax, run the following command.

```bash
codex plugin marketplace add OIFhax/falcon-mcp --ref main
```

For HTS-CyberSecurity, run the following command.

```bash
codex plugin marketplace add hts-cybersecurity/falcon-mcp --ref main
```

Then install the plugin and check the listing.

```bash
codex plugin add falcon-mcp@falcon-mcp
codex plugin list --marketplace falcon-mcp
```

If an older CLI rejects a reasoning setting written by the desktop app, such as
`unknown variant ultra`, update the CLI or use a per-command override. For example:

```bash
codex -c 'model_reasoning_effort="high"' plugin add falcon-mcp@falcon-mcp
```

Use the same override for the marketplace and list commands if needed. This does not change your
saved model settings.

Choose only one fork source: both use the marketplace name `falcon-mcp` and plugin name `falcon-mcp`.
Restart the Codex desktop app, then open a new local chat. You can also find the plugin under the
Falcon MCP marketplace in the plugin browser and install it there after adding the marketplace.
This plugin runs on your computer and requires a local chat with access to uv and the credential file.

## Verify connectivity

First, look for Falcon MCP in the new chat's skills picker. Select the plugin's
`falcon-mcp:falcon-alerts-detection-triage` entry and ask it to outline a triage plan without calling any
tools. See the [catalog](codex-skills.md) for the full list. Use the picker to distinguish
a personal copy if the same name appears twice.

Now check the server connection.

> Use the Falcon MCP plugin to run `falcon_startup_check`. Report whether Falcon is connected, which
> API region is active, and which modules are enabled.

`falcon_startup_check` is a read-only check. Confirm `connected` is `true` and that the region and
enabled modules match your intended connection. This check verifies authentication. Use a scoped
read of a known, approved record to confirm the target tenant and permission for your task.
In dynamic mode, use `falcon_list_enabled_tools` to check inventory and `falcon_search_tools` to find
the appropriate read. Inventory alone does not verify API access.

For read-only work, use an API client with only the required read scopes.
See [optional settings](#optional-settings) for the server's additional read-only filter.
API management, messaging and some helpers have [separate requirements](codex-skills.md#what-the-operator-supplies).

If authentication fails, check the API region and credentials, then run `--configure` again. A
permission error from a particular tool may require updating that API client's scopes. The
[credentials guide](../getting-started/credentials.md) explains Falcon API client setup.

## Update or remove

For a Git-backed install, check that the existing marketplace points to the intended owner
and refresh it. Install the refreshed plugin, restart Codex and repeat both verification checks.

```bash
codex plugin marketplace list
codex plugin marketplace upgrade falcon-mcp
codex plugin add falcon-mcp@falcon-mcp
codex plugin list --marketplace falcon-mcp
```

If the CLI reports the old plugin is already installed, remove just that plugin and repeat
`codex plugin add falcon-mcp@falcon-mcp`. If you see missing skills, confirm the enabled plugin
version is 0.2.0 or later, restart Codex and start a fresh local chat. Check your workspace's
plugin policy and that the desktop app can find uv. Preserve personal skill copies and other MCP
entries until you have verified the new install.

To uninstall, run `codex plugin remove falcon-mcp@falcon-mcp`. To switch sources or retire this
marketplace, remove the plugin first and then run `codex plugin marketplace remove falcon-mcp`.
Keep the external credentials private. Removing a plugin does not revoke a Falcon API client.
For a local bundle, build a new directory and register that bundle instead of upgrading a Git source.

## Configuration sources

The plugin reads its explicit configuration file and supported environment variables. It does not
automatically load `.env` files from the repository, plugin cache, or current project.

- The default configuration file is `~/.config/falcon-mcp/codex.json`.
- Set `FALCON_MCP_CONFIG_FILE` to an **absolute path** to use another configuration file. Set it for
  both the setup command and the Codex process that launches the plugin.
- A complete `FALCON_CLIENT_ID` and `FALCON_CLIENT_SECRET` environment pair overrides the saved
  credentials. A partial pair is an error, so credentials from different sources cannot be mixed.
- Supported non-credential environment options override their saved values individually.

Environment variables must be present in the Codex process environment. For a desktop app launched
from the dock or application menu, the default saved configuration is usually the simplest setup.
After changing credentials or options, start a new chat so the server reloads them. Run `--configure`
to replace stored credentials when rotating your Falcon API secret.

### Optional settings

The configuration file uses the same `FALCON_*` names as environment variables, and every value must
be a JSON string. To select a child CID, limit modules, or enable read-only tools, add the relevant
fields to your existing saved JSON object. For example, these optional fields can be merged into it:

```json
{
  "FALCON_MEMBER_CID": "your-child-cid",
  "FALCON_MCP_MODULES": "detections,hosts,intel",
  "FALCON_MCP_READ_ONLY": "true"
}
```

Preserve the existing `FALCON_CLIENT_ID`, `FALCON_CLIENT_SECRET`, and `FALCON_BASE_URL` fields when
editing optional settings. Omit `FALCON_MEMBER_CID` when connecting to the API client's home CID.
Boolean options use strings such as `"true"`; module and tool lists use comma-separated strings.
The plugin also accepts `FALCON_PROXY_URL`, `FALCON_MCP_DYNAMIC`, `FALCON_MCP_TOOLS`,
`FALCON_MCP_EXCLUDE_TOOLS`, `FALCON_MCP_DEBUG`, `FALCON_MCP_USER_AGENT_COMMENT`, and the server's
HTTP timeout and retry options. See the [configuration guide](../getting-started/configuration.md)
for their behavior. Run `--check-config` after editing; rerunning `--configure` preserves optional
settings while replacing the prompted credentials and API URL.

## Move from Docker

1. Configure and install the plugin, then verify `falcon_startup_check` from the plugin server.
2. Disable the old Docker-backed Falcon MCP entry in your Codex MCP settings. If you manage it in
   `~/.codex/config.toml`, set `enabled = false` in that existing server's `[mcp_servers.<name>]` table.
3. Restart Codex and open a new chat. Verify that Falcon tools come from the installed plugin.
4. Stop the old Falcon MCP container when no other client uses it.

Docker's `--env-file` configuration is not copied automatically. Enter the same intended Falcon API
client and region through `--configure`, and preserve any module or tool restrictions you need.

## Local development

From a checkout of `main`, configure credentials with the setup helper, then build a local
marketplace in a fresh output directory outside the checkout:

```bash
python3 scripts/build_codex_plugin.py --output /absolute/path/to/falcon-plugin-marketplace
codex plugin marketplace add /absolute/path/to/falcon-plugin-marketplace
codex plugin add falcon-mcp@falcon-mcp
```

The builder creates a self-contained `plugins/falcon-mcp` bundle and a local marketplace catalog
that points to it. Use this generated marketplace to test checkout changes. The repository's own
marketplace catalog installs `main` from its respective fork.

The plugin's `.codex-plugin/plugin.json` declares `.mcp.json`, which launches the local Python server
through uv. Codex installs a copy in its plugin cache, so editing the checkout does not directly edit
the running plugin. Rebuild into a fresh output directory and refresh or reinstall the local plugin
after changes, restart Codex, and test in a new chat.

See OpenAI's [CLI reference](https://developers.openai.com/codex/cli/reference/) and
[plugin packaging guide](https://developers.openai.com/plugins/build/plugins) for
marketplace behavior and [local MCP server documentation](https://developers.openai.com/plugins/deploy/desktop-only)
for stdio plugin execution.
