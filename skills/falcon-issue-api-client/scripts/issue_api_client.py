#!/usr/bin/env python3
"""Preflight and issue one Falcon API client through the dedicated stdio MCP.

Only nonsecret summaries reach stdout. The default run is read-only.
Creation responses and one-time credentials are retained in private files.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import re
import stat
import sys
import tomllib
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

if TYPE_CHECKING:
    from mcp.types import CallToolResult

PREFIX = "falcon_api_clients_"
SCOPES = PREFIX + "get_accessible_scopes"
IDS = PREFIX + "get_all_api_client_ids_for_customer"
CLIENTS = PREFIX + "get_api_clients"
CREATE = PREFIX + "create_api_client"
UTILITY = {"falcon_list_enabled_tools", "falcon_list_enabled_modules", "falcon_check_connectivity",
           "falcon_list_modules", "falcon_startup_check", "falcon_get_tool_io_history",
           "falcon_generate_support_bundle"}


class SafeFailure(Exception):
    """Messages must contain no raw response bodies or credentials."""


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def private_dir(path: str | Path) -> Path:
    path = Path(path).absolute()
    if path.is_symlink():
        raise SafeFailure("Output directory must not be a symlink")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = path.stat()
    if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077:
        raise SafeFailure("Output directory must be owned by this user and mode 0700")
    return path


def private_write(path: Path, value: object, *, replace: bool = False) -> None:
    flags = os.O_WRONLY | os.O_CREAT | (os.O_TRUNC if replace else os.O_EXCL)
    flags |= getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        os.fchmod(handle.fileno(), 0o600)
        json.dump(value, handle, indent=2)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())


def load_request(path: str | Path) -> dict[str, Any]:
    value = json.loads(Path(path).read_text())
    required = {"cid", "cid_name", "base_url", "recipient", "name", "description", "scopes", "scope_source"}
    if not isinstance(value, dict) or set(value) != required:
        raise SafeFailure("Request must contain exactly the documented nonsecret fields")
    for key in required - {"scopes"}:
        if not isinstance(value[key], str) or not value[key].strip():
            raise SafeFailure("Request text fields must be nonempty strings")
    if not re.fullmatch(r"[0-9a-f]{32}", value["cid"]):
        raise SafeFailure("CID must be the exact 32-character lowercase Falcon CID")
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value["recipient"]):
        raise SafeFailure("Recipient must be one exact email address")
    scopes = value["scopes"]
    if not isinstance(scopes, list) or not scopes or any(not isinstance(s, str) for s in scopes):
        raise SafeFailure("Scopes must be a nonempty list of canonical scope strings")
    if len(scopes) != len(set(scopes)):
        raise SafeFailure("Duplicate scopes must be resolved in the request")
    return value


def flatten(value: object) -> list[Any]:
    if isinstance(value, list):
        return [item for part in value for item in flatten(part)]
    if isinstance(value, dict):
        if value.get("error") or value.get("errors") or value.get("status_code", 200) >= 400:
            raise SafeFailure("Falcon returned an API error; inspect nonsecret diagnostics before retrying")
        for key in ("body", "resources", "results"):
            if key in value:
                return flatten(value[key])
    return [value]


def decode(result: CallToolResult) -> list[Any]:
    if result.isError:
        raise SafeFailure("MCP rejected the operation; no automatic retry was made")
    values: list[Any] = []
    for item in result.content:
        if item.type == "text":
            try:
                value = json.loads(item.text)
            except json.JSONDecodeError:
                value = item.text
            values.extend(flatten(value))
    return values


async def call(session: ClientSession, name: str, args: dict[str, Any]) -> list[Any]:
    return decode(await session.call_tool(name, args))


@asynccontextmanager
async def connect(
    config: str | Path, server: str, cid: str
) -> AsyncIterator[tuple[ClientSession, dict[str, Any]]]:
    settings = tomllib.loads(Path(config).expanduser().read_text())["mcp_servers"][server]
    if "url" in settings or not settings.get("enabled", True):
        raise SafeFailure("Helper requires an enabled stdio API manager entry")
    command, args = settings["command"], settings.get("args", [])
    cwd = settings.get("cwd")
    # Equivalent entrypoint in its installed environment; avoids uv cache writes.
    if Path(command).name == "uv" and "--project" in args and args[-3:] == ["python", "-m", "falcon_mcp.codex_plugin"]:
        project = Path(args[args.index("--project") + 1])
        executable = project / ".venv/bin/python"
        if executable.is_file():
            command, args, cwd = str(executable), ["-m", "falcon_mcp.codex_plugin"], str(project)
    env = {k: v for k, v in os.environ.items() if not k.startswith("FALCON_")}
    env.update(settings.get("env", {}))
    env.update(FALCON_MEMBER_CID=cid, FALCON_MCP_DEBUG="false", FALCON_MCP_RETRY_ATTEMPTS="0")
    params = StdioServerParameters(command=command, args=args, cwd=cwd, env=env)
    with open(os.devnull, "w") as quiet:
        async with stdio_client(params, errlog=quiet) as streams:
            async with ClientSession(*streams) as session:
                await session.initialize()
                names = {tool.name for tool in (await session.list_tools()).tools}
                if not {"falcon_startup_check", SCOPES, IDS, CLIENTS, CREATE} <= names:
                    raise SafeFailure("Required declared API management tools are unavailable")
                if any(n not in UTILITY and not n.startswith((PREFIX, "falcon_access_scopes_")) for n in names):
                    raise SafeFailure("Selected MCP exposes unrelated operational tools")
                startup = await call(session, "falcon_startup_check", {})
                if len(startup) != 1 or not isinstance(startup[0], dict):
                    raise SafeFailure("Unexpected startup response")
                info = startup[0]
                if not info.get("connected") or set(info.get("enabled_modules", [])) != {"apiclients", "accessscopes"}:
                    raise SafeFailure("API manager must be connected with only apiclients and accessscopes")
                yield session, info


async def preflight(
    session: ClientSession, request: dict[str, Any], startup: dict[str, Any]
) -> dict[str, Any]:
    if startup.get("base_url", "").rstrip("/") != request["base_url"].rstrip("/"):
        raise SafeFailure("API manager cloud does not match the verified request")
    scopes = await call(session, SCOPES, {})
    if not scopes or any(not isinstance(s, dict) or "id" not in s for s in scopes):
        raise SafeFailure("Unexpected accessible-scope response")
    available = {s["id"]: s for s in scopes}
    unavailable = sorted(set(request["scopes"]) - set(available))
    if unavailable:
        raise SafeFailure("Unavailable requested scopes: " + ", ".join(unavailable))
    ids: list[str] = []
    for offset in range(0, 10000, 100):
        page = await call(session, IDS, {"parameters": {"limit": 100, "offset": offset}})
        if any(not isinstance(i, str) or not re.fullmatch(r"[0-9a-f]{32}", i) for i in page):
            raise SafeFailure("Unexpected client-ID response")
        if set(page) & set(ids):
            raise SafeFailure("Client pagination repeated IDs")
        ids.extend(page)
        if len(page) < 100:
            break
    else:
        raise SafeFailure("Client listing exceeded the helper's pagination bound")
    records: list[dict[str, Any]] = []
    for start in range(0, len(ids), 100):
        records.extend(await call(session, CLIENTS, {"parameters": {"ids": ids[start:start + 100]}}))
    if not records:
        raise SafeFailure("Empty inventory cannot confirm the target CID. Verify routing separately.")
    if len(records) != len(ids) or any(not isinstance(r, dict) or r.get("cid") != request["cid"] for r in records):
        raise SafeFailure("Client readback did not prove the requested CID or complete inventory")
    if any(r.get("name", "").casefold() == request["name"].casefold() for r in records):
        raise SafeFailure("A client with this name already exists; reconcile without resetting or deleting")
    return {"ready": True, "checked_at": now(), "request": request,
            "existing_client_count": len(records),
            "scope_labels": [{k: available[s].get(k) for k in ("id", "group", "action")} for s in request["scopes"]]}


async def verify_existing(
    session: ClientSession, request: dict[str, Any], client_id: str
) -> None:
    """Allow a short visibility delay using GETs only; never retry creation."""
    for attempt in range(3):
        try:
            records = await call(session, CLIENTS, {"parameters": {"ids": [client_id]}})
            if len(records) == 1 and isinstance(records[0], dict):
                actual = records[0]
                if all([
                    actual.get("id") == client_id, actual.get("cid") == request["cid"],
                    actual.get("name") == request["name"], actual.get("active") is True,
                    set(actual.get("scopes", [])) == set(request["scopes"]),
                ]):
                    return
        except SafeFailure:
            pass
        if attempt < 2:
            await asyncio.sleep(attempt + 1)
    raise SafeFailure("Post-create CID/name/active/scope verification failed; do not deliver or recreate")


def record_receipt(
    request: dict[str, Any], directory: Path, client_id: str
) -> dict[str, Any]:
    receipt = {"status": "created_and_verified", "verified_at": now(), "client_id": client_id,
               "cid": request["cid"], "name": request["name"], "scopes": request["scopes"],
               "recipient": request["recipient"], "delivery": "pending",
               "credential_file": str(directory / "credentials.private.json")}
    private_write(directory / "receipt.json", receipt, replace=True)
    return receipt


async def issue(
    session: ClientSession, request: dict[str, Any], directory: Path
) -> dict[str, Any]:
    # O_EXCL makes reruns refuse even if the first POST had an uncertain outcome.
    private_write(directory / "create-attempt.json", {"started_at": now(), "cid": request["cid"], "name": request["name"]})
    response = await session.call_tool(CREATE, {"body": {k: request[k] for k in ("name", "description", "scopes")}})
    private_write(directory / "creation-response.private.json", response.model_dump(mode="json"))
    entries = decode(response)
    candidates = [r for r in entries if isinstance(r, dict) and (r.get("id") or r.get("client_id"))]
    if len(candidates) != 1:
        raise SafeFailure("Creation response is ambiguous; preserve private files and reconcile read-only")
    created = candidates[0]
    client_id = created.get("id") or created.get("client_id")
    secret = created.get("secret") or created.get("client_secret")
    if not isinstance(client_id, str) or not re.fullmatch(r"[0-9a-f]{32}", client_id):
        raise SafeFailure("Creation returned an unexpected client identifier")
    if not isinstance(secret, str) or len(secret) < 16 or re.search(r"redact|mask|\*{4}", secret, re.I):
        raise SafeFailure("One-time secret unavailable; preserve private response and do not reset automatically")
    private_write(directory / "credentials.private.json", {
        "client_id": client_id, "client_secret": secret, "cid": request["cid"],
        "cid_name": request["cid_name"], "base_url": request["base_url"],
        "recipient": request["recipient"], "name": request["name"],
        "description": request["description"], "scopes": request["scopes"]})
    await verify_existing(session, request, client_id)
    return record_receipt(request, directory, client_id)


async def run(args: argparse.Namespace) -> dict[str, Any]:
    request = load_request(args.request)
    directory = private_dir(args.output_dir)
    fingerprint = hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()
    if args.apply or args.reconcile:
        if args.apply and not args.delivery_ready:
            raise SafeFailure("Verify Outlook Do Not Forward and the authorized recipient before apply")
        if args.apply and (directory / "create-attempt.json").exists():
            raise SafeFailure("A creation attempt is recorded; reconcile read-only before any new write")
        previous = json.loads((directory / "plan.json").read_text())
        if not previous.get("ready") or previous.get("request_sha256") != fingerprint:
            raise SafeFailure("Run and inspect a dry run for this exact request first")
    async with connect(args.config, args.server, request["cid"]) as (session, startup):
        if args.reconcile:
            if not (directory / "create-attempt.json").exists():
                raise SafeFailure("No prior creation attempt exists to reconcile")
            credential = json.loads((directory / "credentials.private.json").read_text())
            if any(credential.get(k) != request[k] for k in ("cid", "name", "recipient", "scopes", "base_url")):
                raise SafeFailure("Private credential metadata does not match this request")
            if startup.get("base_url", "").rstrip("/") != request["base_url"].rstrip("/"):
                raise SafeFailure("API manager cloud does not match the verified request")
            await verify_existing(session, request, credential["client_id"])
            return record_receipt(request, directory, credential["client_id"])
        plan = await preflight(session, request, startup)
        plan["request_sha256"] = fingerprint
        if not args.apply:
            private_write(directory / "plan.json", plan, replace=True)
            return {"status": "dry_run_ready", **plan}
        return await issue(session, request, directory)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--config", default=str(Path(os.getenv("CODEX_HOME", str(Path.home() / ".codex"))) / "config.toml"))
    parser.add_argument("--server", default="Falcon_API_Manager")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true")
    mode.add_argument("--reconcile", action="store_true", help="Verify a previously captured client using GETs only")
    parser.add_argument("--delivery-ready", action="store_true")
    args = parser.parse_args()
    try:
        result = asyncio.run(asyncio.wait_for(run(args), timeout=120))
        print(json.dumps(result, indent=2))
    except SafeFailure as exc:
        print(json.dumps({"status": "stopped", "reason": str(exc)}))
        return 1
    except BaseException as exc:
        # Raw exception text/tracebacks could contain a one-time credential.
        pending, reasons = [exc], []
        while pending:
            error = pending.pop()
            if isinstance(error, SafeFailure):
                reasons.append(str(error))
            pending.extend(getattr(error, "exceptions", []))
        print(json.dumps({"status": "stopped", "error_type": type(exc).__name__,
                          "reason": "; ".join(reasons) or "No write retry was made. Preserve private files and reconcile the operation."}))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
