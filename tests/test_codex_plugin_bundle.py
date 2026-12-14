"""Local marketplace bundles include runtime source and exclude operator data."""

import json
import re
from pathlib import Path

import pytest

from scripts.build_codex_plugin import REQUIRED_FILES, SKILL_EXTRAS, SKILL_FILES, build_bundle


@pytest.fixture
def source_repo(tmp_path):
    root = tmp_path / "source"
    for relative in REQUIRED_FILES:
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("runtime metadata\n")
    (root / ".codex-plugin/plugin.json").write_text(
        json.dumps({"name": "falcon-mcp", "mcpServers": "./.mcp.json"})
    )
    (root / ".mcp.json").write_text(
        json.dumps({"mcpServers": {"falcon": {"cwd": ".", "command": "uv"}}})
    )
    for relative in (
        "falcon_mcp/__init__.py",
        "falcon_mcp/codex_plugin.py",
        "falcon_mcp/modules/__init__.py",
        "falcon_mcp/modules/hosts.py",
    ):
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# runtime source\n")
    return root


def test_bundle_resolves_to_a_self_contained_local_plugin(source_repo, tmp_path):
    output = tmp_path / "bundle with spaces"
    assert build_bundle(output, source_repo) == output
    marketplace = json.loads((output / ".agents/plugins/marketplace.json").read_text())
    source = marketplace["plugins"][0]["source"]
    assert source == {"source": "local", "path": "./plugins/falcon-mcp"}
    plugin_root = output / source["path"]
    manifest = json.loads((plugin_root / ".codex-plugin/plugin.json").read_text())
    assert (plugin_root / manifest["mcpServers"]).is_file()
    for relative in (
        *REQUIRED_FILES,
        "falcon_mcp/codex_plugin.py",
        "falcon_mcp/modules/hosts.py",
    ):
        assert (plugin_root / relative).read_bytes() == (source_repo / relative).read_bytes()


def test_bundle_does_not_copy_local_secrets_environments_or_evidence(source_repo, tmp_path):
    excluded = (
        ".env",
        ".env.production",
        ".git/config",
        ".venv/lib/local.py",
        "evidence/private.json",
        "reports/private.json",
        "codex.json",
        "skills/unreviewed/SKILL.md",
        "skills/falcon-migrate-hosts/assets/completed-list.csv",
        "skills/falcon-migrate-hosts/scripts/local.py",
        "skills/falcon-issue-api-client/credentials.private.json",
        "skills/falcon-migrate-hosts/references/notes.md",
        "skills/falcon-mirror-user-access/agents/settings.yaml",
        "falcon_mcp/.env",
        "falcon_mcp/credentials.json",
        "falcon_mcp/__pycache__/codex_plugin.pyc",
        "falcon_mcp/.venv/private.py",
        "falcon_mcp/.git/private.py",
    )
    for relative in excluded:
        path = source_repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("operator-secret-sentinel")
    output = build_bundle(tmp_path / "bundle", source_repo)
    for path in output.rglob("*"):
        if path.is_file():
            assert "operator-secret-sentinel" not in path.read_text()
    for relative in excluded:
        assert not (output / "plugins/falcon-mcp" / relative).exists()


def test_existing_output_is_preserved(source_repo, tmp_path):
    output = tmp_path / "already-exists"
    output.mkdir()
    sentinel = output / "user-file.txt"
    sentinel.write_text("keep me")
    with pytest.raises(FileExistsError):
        build_bundle(output, source_repo)
    assert sentinel.read_text() == "keep me"
    assert list(output.iterdir()) == [sentinel]


def test_missing_runtime_file_fails_before_creating_output(source_repo, tmp_path):
    (source_repo / "uv.lock").unlink()
    output = tmp_path / "incomplete-bundle"
    with pytest.raises(ValueError, match="regular file"):
        build_bundle(output, source_repo)
    assert not output.exists()


def test_symlink_cannot_import_external_content(source_repo, tmp_path):
    private = tmp_path / "private.py"
    private.write_text("operator-secret-sentinel")
    (source_repo / "falcon_mcp/external.py").symlink_to(private)
    output = tmp_path / "unsafe-bundle"
    with pytest.raises(ValueError, match="regular file"):
        build_bundle(output, source_repo)
    assert not output.exists()


def test_actual_bundle_includes_the_reviewed_skill_catalog(tmp_path):
    root = Path(__file__).resolve().parents[1]
    bundle = build_bundle(tmp_path / "marketplace")
    plugin = bundle / "plugins/falcon-mcp"
    manifest = json.loads((plugin / ".codex-plugin/plugin.json").read_text(encoding="utf-8"))
    catalog = (plugin / "docs/deployment/codex-skills.md").read_text(encoding="utf-8")
    assert manifest["name"] == "falcon-mcp"
    assert (plugin / manifest["mcpServers"]).is_file()
    assert manifest["skills"].rstrip("/") == "./skills"
    assert (plugin / "AGENTS.md").is_file()
    expected = set(SKILL_EXTRAS)
    assert {path.parent.name for path in (root / "skills").glob("*/SKILL.md")} == expected
    assert set(re.findall(r"\.\./\.\./skills/([a-z0-9-]+)/SKILL.md", catalog)) == expected
    assert {p.name for p in (plugin / manifest["skills"]).iterdir()} == expected
    for relative in SKILL_FILES:
        assert (plugin / relative).read_bytes() == (root / relative).read_bytes()
    for name in expected:
        skill = plugin / manifest["skills"] / name
        contents = (skill / "SKILL.md").read_text(encoding="utf-8")
        interface = (skill / "agents/openai.yaml").read_text(encoding="utf-8")
        assert f"$falcon-mcp:{name}" in interface
        header = contents.split("---", 2)
        assert len(header) == 3 and not header[0].strip()
        assert f"name: {name}" in header[1].splitlines()
        assert re.search(r"^description: .+", header[1], re.MULTILINE)
        for link in re.findall(r"\]\(((?:references|scripts|assets)/[^)#]+)", contents):
            assert (skill / link).is_file(), (name, link)


def test_missing_skill_companion_fails_before_writing_bundle(source_repo, tmp_path):
    (source_repo / "skills/falcon-rtr-mac-reboot/scripts/build_macos_notice.py").unlink()
    output = tmp_path / "missing-helper"
    with pytest.raises(ValueError, match="build_macos_notice"):
        build_bundle(output, source_repo)
    assert not output.exists()


def test_skill_link_cannot_substitute_another_file_in_the_checkout(source_repo, tmp_path):
    link = source_repo / "skills/falcon-migrate-hosts/assets/migration-list-template.csv"
    link.unlink()
    private = source_repo / "private.csv"
    private.write_text("operator-secret-sentinel")
    link.symlink_to(private)
    output = tmp_path / "linked-asset"
    with pytest.raises(ValueError, match="regular file"):
        build_bundle(output, source_repo)
    assert not output.exists()
