"""Build a self-contained local Codex marketplace without copying user data."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

# Keep this list explicit. A checkout may also contain an operator's private files.
# Each entry requires SKILL.md and agents/openai.yaml plus the named companion files.
SKILL_EXTRAS: dict[str, tuple[str, ...]] = {
    "danger-falcon-api-client-sync": (),
    "falcon-admin-user-ip-history": (
        "references/falcon-mcp-user-ip-history.md",
        "scripts/aggregate_ip_history.py",
    ),
    "falcon-alerts-detection-triage": ("references/detection-triage-playbook.md",),
    "falcon-compliance-hitrust-evidence-collection": (
        "references/evidence-source-patterns.md",
        "scripts/validate_evidence_set.py",
    ),
    "falcon-compliance-soc2-malware-evidence-collection": (
        "references/soc2-malware-evidence-map.md",
        "scripts/validate_soc2_malware_evidence.py",
    ),
    "falcon-endpoint-troubleshooting": ("references/windows-rtr-collection.md",),
    "falcon-hunt-c2-exfiltration": ("references/c2-exfiltration-playbook.md",),
    "falcon-hunt-execution-persistence": ("references/execution-persistence-playbook.md",),
    "falcon-hunt-identity-lateral-movement": ("references/identity-lateral-playbook.md",),
    "falcon-investigate-incident-scope-timeline": (
        "references/incident-scope-timeline-playbook.md",
    ),
    "falcon-investigate-weak-password-posture": ("references/idp-graphql.md",),
    "falcon-issue-api-client": ("scripts/issue_api_client.py",),
    "falcon-message-center-submit-support-ticket": (),
    "falcon-migrate-hosts": (
        "assets/migration-list-template.csv",
        "references/batch-input.md",
        "references/migration-api.md",
        "scripts/normalize_migration_list.py",
    ),
    "falcon-mirror-user-access": ("scripts/mirror_falcon_user_access.py",),
    "falcon-response-containment-recovery-plan": ("references/containment-recovery-playbook.md",),
    "falcon-rollback-cid-migration": (
        "references/bulk-and-cleanup.md",
        "references/return-migration.md",
    ),
    "falcon-rtr-mac-reboot": ("references/rtr-macos.md", "scripts/build_macos_notice.py"),
    "falcon-sync-upstream-and-refresh": (),
    "falcon-troubleshoot-login-mfa": (),
}
SKILL_FILES = tuple(
    f"skills/{name}/{relative}"
    for name, extras in SKILL_EXTRAS.items()
    for relative in ("SKILL.md", "agents/openai.yaml", *extras)
)
REQUIRED_FILES = (
    ".codex-plugin/plugin.json",
    ".mcp.json",
    "pyproject.toml",
    "uv.lock",
    "README.md",
    "LICENSE",
    "AGENTS.md",
    "docs/deployment/codex-plugin.md",
    "docs/deployment/codex-skills.md",
    *SKILL_FILES,
)
EXCLUDED_DIRECTORIES = frozenset({"__pycache__", "evidence", "reports", "venv"})


def _runtime_files(repo_root: Path) -> list[Path]:
    """Select reviewed skill files, metadata and server source."""
    files = [repo_root / name for name in REQUIRED_FILES]
    package = repo_root / "falcon_mcp"
    if not (package / "__init__.py").is_file():
        raise ValueError("The source repository is missing the falcon_mcp package.")
    for source in sorted(package.rglob("*.py")):
        relative = source.relative_to(package)
        if any(part.startswith(".") or part in EXCLUDED_DIRECTORIES for part in relative.parts):
            continue
        files.append(source)
    for source in files:
        if (
            not source.is_file()
            or source.resolve() != source
            or not source.is_relative_to(repo_root)
        ):
            raise ValueError(
                f"Required bundle source must be a regular file inside the repository: "
                f"{source.relative_to(repo_root)}"
            )
    return files


def build_bundle(output: Path, repo_root: Path | None = None) -> Path:
    """Create a new local marketplace directory; never replace an existing path."""
    source_root = (repo_root or Path(__file__).resolve().parents[1]).resolve()
    files = _runtime_files(source_root)
    output = output.absolute()
    # exist_ok=False protects all existing files, directories, and symlink paths.
    output.mkdir(parents=True, exist_ok=False)
    plugin_root = output / "plugins" / "falcon-mcp"
    for source in files:
        destination = plugin_root / source.relative_to(source_root)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(source, destination)

    marketplace = {
        "name": "falcon-mcp",
        "interface": {"displayName": "Falcon MCP"},
        "plugins": [
            {
                "name": "falcon-mcp",
                "source": {"source": "local", "path": "./plugins/falcon-mcp"},
                "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
                "category": "Security",
            }
        ],
    }
    marketplace_file = output / ".agents" / "plugins" / "marketplace.json"
    marketplace_file.parent.mkdir(parents=True)
    marketplace_file.write_text(json.dumps(marketplace, indent=2) + "\n", encoding="utf-8")
    return output


def main() -> None:
    """Build a marketplace suitable for `codex plugin marketplace add PATH`."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="new bundle directory to create")
    args = parser.parse_args()
    try:
        output = build_bundle(args.output)
    except FileExistsError:
        parser.exit(
            1, "Output already exists. Choose a new directory; existing files were preserved.\n"
        )
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Could not build the Falcon MCP plugin bundle: {exc}\n")
    print(f"Built local Falcon MCP marketplace: {output}")
    print(f'Add it with: codex plugin marketplace add "{output}"')


if __name__ == "__main__":
    main()
