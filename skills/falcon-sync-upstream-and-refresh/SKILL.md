---
name: falcon-sync-upstream-and-refresh
description: Manually synchronize the authorized Falcon MCP fork with CrowdStrike upstream, preserve fork and production-only modules, validate the merge, push only to the verified fork, rebuild the local Docker image, safely replace the running MCP container, and validate live MCP connectivity. Use for requested Falcon MCP upstream refreshes, fork synchronization, or local production Docker upgrades. Never schedule or automate this workflow.
---

# Falcon Upstream Refresh

This is a maintainer workflow. It requires Git access to the approved fork, uv, and Docker only for a requested container refresh. Run only the phases authorized by the operator. A repository sync does not authorize a deployment. For stdio plugin installations, skip container-specific steps and follow the plugin update instructions. Never create cron, launchd, CI, Codex automation, or another unattended schedule.

## Guardrails

- Never modify a dirty working tree. Create an isolated worktree from the fetched `origin/main`.
- Treat `origin` as the designated fork and `upstream` as CrowdStrike. Verify fetch and push URLs, repository visibility and default branches before changing anything. Substitute the correct verified remote names and branch names throughout. Redact credentials in any URLs.
- Never push to `upstream`, never force-push, and never rewrite published history.
- Preserve every module currently enabled by `FALCON_MCP_MODULES`. Do not silently remove an unavailable module to make a new container start.
- When asked to enable everything except API management, construct an explicit registry allowlist excluding `apiintegrations`, `apiclients`, `accessscopes`, `rawapiclients`, and `rawaccessscopes` if present; do not rely on a denylist unsupported by the server.
- Never print Falcon credentials, API keys, container environment values, or generated env-file contents.
- Keep the old image and stopped container as rollback artifacts until the replacement is validated.
- Stop if an unexpected change appears in either the source workspace or isolated worktree.

## 1. Inventory

1. Inspect `git status`, current refs, and all remote fetch/push URLs.
2. Fetch `origin/main` and `upstream/main` without changing the source workspace.
3. Record the merge base, ahead/behind counts, upstream release version, and overlapping files.
4. Inspect the running Falcon MCP container without exposing environment values:
   - container name, image ID, status, port bindings, command, restart policy, labels, and mounts
   - names of environment variables
   - exact enabled-module names from `FALCON_MCP_MODULES`, held only in memory or a mode-`600` temporary file
5. Record the current image under a rollback tag.

## 2. Merge In Isolation

1. Create a temporary worktree and a `codex/` branch at the fetched `origin/main`.
2. Merge `upstream/main` with `--no-ff` and a repository-compliant commit message.
3. Resolve conflicts semantically. Preserve fork-only functionality while incorporating upstream public APIs, response contracts, resources, annotations, and tests.
4. Audit beyond conflict markers:
   - compare registered tool and resource names with both parents
   - detect `self.method` registrations whose methods are absent
   - check API-scope mappings for every operation
   - check generated FalconPy coverage after dependency updates
   - preserve any module required by the live production allowlist, including features committed on another authorized fork branch
5. Regenerate the lockfile when dependencies changed. Do not hand-edit generated lockfiles.

## 3. Validate The Repository

Run all applicable checks before staging:

```bash
uv sync --extra dev
.venv/bin/ruff check falcon_mcp tests
.venv/bin/python -m compileall -q falcon_mcp
.venv/bin/pytest -q
git diff --check
```

Also run focused upstream functional tests for conflicted modules when the fork retained broader registration counts. Do not weaken production code merely to satisfy stale exact-count tests; update assertions when the expanded surface is intentional.

Stage only after no unmerged paths or conflict markers remain. Commit without amending existing commits.

## 4. Push Only The Fork

1. Fetch `origin/main` again immediately before pushing.
2. Require `origin/main` to be an ancestor of the validated commit. Merge a concurrent update and retest if it is not.
3. Use an explicit destination on the approved fork. Follow branch protections and use a review branch and pull request where required. Push directly to main only when authorized.
4. Verify the exact published ref with `git ls-remote`. Distinguish a review branch from a merged release.
5. Confirm the upstream remote ref remains unchanged. Never issue `git push upstream`.

## 5. Build Before Downtime

1. Build the image from the exact clean, validated commit and tag both the version and local production alias.
2. Verify the image CLI version.
3. Import the module registry inside the image and compare it with every currently enabled production module.
4. If any enabled module is missing, do not restart. Locate its approved implementation. Resolve any new scope with the maintainer before merging, testing, republishing and rebuilding.
5. For an all-tools-except-API-management request, generate the allowlist from the new image registry and verify the expected count before restart.

## 6. Replace With Rollback

1. Write only existing `FALCON_*` values to a mode-`600` temporary env file. Remove it with `unlink` on exit.
2. Build first, then stop the old container for the shortest possible downtime.
3. Rename the stopped old container to a versioned rollback name instead of deleting it.
4. Start the new container with the same name, port binding, command, restart policy, mounts, and environment.
5. If startup exits or the configured module allowlist is rejected, rename the failed container, restore the prior container name, and start the rollback immediately.

## 7. Validate Live MCP

Use the MCP Streamable HTTP client against the configured endpoint and `x-api-key` header when enabled. Verify:

- MCP initialization returns the expected server name and new version
- `falcon_check_connectivity` returns `connected=true`
- `falcon_startup_check` contains the preserved enabled modules
- `tools/list` succeeds and returns the expected tool count
- fork-critical and newly added upstream tools required by enabled modules are present
- excluded API-management modules are absent and no tool starts with `falcon_api_clients_`, `falcon_access_scopes_`, `falcon_raw_api_clients_`, `falcon_raw_access_scopes_`, `falcon_execute_api_integration_`, or `falcon_search_api_integration_`
- the container remains running with zero unexpected restarts

Installed modules that are absent from the production allowlist need not be enabled automatically. Report them as installed but disabled.

## 8. Report

For the requested phases, report the upstream and final fork commits, destination remote, test totals, image ID and version, container endpoint, connectivity, enabled-module count, declared-tool count, rollback artifact names, and any installed-but-disabled modules. State explicitly that no schedule or automation was created.
