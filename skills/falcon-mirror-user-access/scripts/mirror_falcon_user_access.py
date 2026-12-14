#!/usr/bin/env python3
"""Mirror Falcon user access through a streamable HTTP MCP endpoint."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from collections import defaultdict
from typing import Any

try:
    from mcp import ClientSession
    from mcp.client.streamable_http import streamablehttp_client
except ImportError as exc:  # pragma: no cover - depends on caller environment
    raise SystemExit(
        "The 'mcp' package is required. Run this script with 'uv run' from the "
        "FalconMCP repository or install mcp>=1.12.1,<2."
    ) from exc


PAGE_SIZE = 500


class MirrorError(RuntimeError):
    """Raised when safe mirroring cannot continue."""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Dry-run or apply Falcon role and CID access mirroring."
    )
    parser.add_argument("--source", required=True, help="Source user's exact email/login.")
    parser.add_argument(
        "--target",
        action="append",
        required=True,
        metavar="FIRST|LAST|EMAIL",
        help="Target specification; repeat for multiple users.",
    )
    parser.add_argument("--endpoint", help="Falcon MCP streamable HTTP endpoint.")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Create missing users and add missing access. Default is dry-run.",
    )
    return parser.parse_args()


def parse_targets(values: list[str]) -> list[dict[str, str]]:
    targets: list[dict[str, str]] = []
    seen: set[str] = set()
    for value in values:
        parts = [part.strip() for part in value.split("|")]
        if len(parts) != 3 or not all(parts):
            raise MirrorError(
                f"Invalid target {value!r}; expected FIRST|LAST|EMAIL with non-empty fields."
            )
        first_name, last_name, email = parts
        normalized = email.lower()
        if normalized in seen:
            raise MirrorError(f"Duplicate target email: {email}")
        seen.add(normalized)
        targets.append({"first_name": first_name, "last_name": last_name, "email": email})
    return targets


def discover_endpoint(explicit: str | None) -> str:
    if explicit:
        return explicit
    if os.environ.get("FALCON_MCP_URL"):
        return os.environ["FALCON_MCP_URL"]

    raise MirrorError("Select the approved MCP endpoint via --endpoint or FALCON_MCP_URL")


def parse_result(result: Any) -> list[Any]:
    rows: list[Any] = []
    if getattr(result, "isError", False):
        raise MirrorError("MCP tool returned isError=true")
    for item in result.content:
        if getattr(item, "type", None) != "text":
            continue
        try:
            rows.append(json.loads(item.text))
        except json.JSONDecodeError:
            rows.append(item.text)
    for row in rows:
        if not isinstance(row, dict):
            continue
        if row.get("error_type") == "empty_result":
            continue
        if row.get("error") or row.get("errors"):
            raise MirrorError("Falcon API error. Check sanitized diagnostics.")
    return rows


async def call(session: ClientSession, name: str, arguments: dict[str, Any]) -> list[Any]:
    return parse_result(await session.call_tool(name, arguments))


async def search_user(session: ClientSession, email: str) -> dict[str, Any] | None:
    rows = await call(
        session,
        "falcon_search_users",
        {"filter": f"uid:'{email}'", "limit": 20, "offset": 0},
    )
    matches = [
        row
        for row in rows
        if isinstance(row, dict)
        and row.get("uuid")
        and str(row.get("uid", "")).lower() == email.lower()
    ]
    if len(matches) > 1:
        raise MirrorError(f"Multiple exact Falcon users matched {email}")
    return matches[0] if matches else None


async def paginated_grants(
    session: ClientSession, user_uuid: str, *, direct_only: bool
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for offset in range(0, 10000, PAGE_SIZE):
        page = await call(
            session,
            "falcon_get_user_role_grants",
            {
                "user_uuid": user_uuid,
                "direct_only": direct_only,
                "limit": PAGE_SIZE,
                "offset": offset,
            },
        )
        typed_page = [row for row in page if isinstance(row, dict)]
        rows.extend(typed_page)
        if len(typed_page) < PAGE_SIZE:
            return rows
    raise MirrorError(f"Grant pagination exceeded the safety bound for {user_uuid}")


async def user_groups(session: ClientSession, user_uuid: str) -> set[str]:
    rows = await call(
        session,
        "falcon_query_mssp_user_group_members",
        {"parameters": {"user_uuid": user_uuid, "limit": 1000, "offset": 0}},
    )
    if len(rows) >= 1000:
        raise MirrorError("Group lookup reached the page limit. Verify all pages with the MCP tools.")
    return {row for row in rows if isinstance(row, str)}


def role_pairs(rows: list[dict[str, Any]]) -> set[tuple[str, str]]:
    return {
        (str(row["cid"]), str(row["role_id"]))
        for row in rows
        if row.get("cid") and row.get("role_id")
    }


async def snapshot(session: ClientSession, user: dict[str, Any]) -> dict[str, Any]:
    direct_rows = await paginated_grants(session, user["uuid"], direct_only=True)
    effective_rows = await paginated_grants(session, user["uuid"], direct_only=False)
    return {
        "user": user,
        "groups": await user_groups(session, user["uuid"]),
        "direct_pairs": role_pairs(direct_rows),
        "effective_pairs": role_pairs(effective_rows),
        "effective_cids": {str(row["cid"]) for row in effective_rows if row.get("cid")},
    }


async def validate_create(session: ClientSession, target: dict[str, str], primary_cid: str) -> None:
    await call(
        session,
        "falcon_create_user",
        {
            "confirm_execution": True,
            "validate_only": True,
            "uid": target["email"],
            "first_name": target["first_name"],
            "last_name": target["last_name"],
            "cid": primary_cid,
        },
    )


async def create_user(
    session: ClientSession, target: dict[str, str], primary_cid: str
) -> dict[str, Any]:
    rows = await call(
        session,
        "falcon_create_user",
        {
            "confirm_execution": True,
            "validate_only": False,
            "uid": target["email"],
            "first_name": target["first_name"],
            "last_name": target["last_name"],
            "cid": primary_cid,
        },
    )
    users = [row for row in rows if isinstance(row, dict) and row.get("uuid")]
    if len(users) != 1:
        raise MirrorError(f"Create did not return one user for {target['email']}")
    return users[0]


def comparison(source: dict[str, Any], target: dict[str, Any]) -> dict[str, Any]:
    return {
        "missing_groups": sorted(source["groups"] - target["groups"]),
        "extra_groups": sorted(target["groups"] - source["groups"]),
        "missing_direct_pairs": sorted(source["direct_pairs"] - target["direct_pairs"]),
        "extra_direct_pairs": sorted(target["direct_pairs"] - source["direct_pairs"]),
        "missing_effective_pairs": sorted(source["effective_pairs"] - target["effective_pairs"]),
        "extra_effective_pairs": sorted(target["effective_pairs"] - source["effective_pairs"]),
        "missing_cids": sorted(source["effective_cids"] - target["effective_cids"]),
        "extra_cids": sorted(target["effective_cids"] - source["effective_cids"]),
    }


def summarize_comparison(diff: dict[str, Any]) -> dict[str, Any]:
    return {
        key: value if key in {"missing_cids", "extra_cids"} else len(value)
        for key, value in diff.items()
    }


async def run(args: argparse.Namespace) -> dict[str, Any]:
    endpoint = discover_endpoint(args.endpoint)
    targets = parse_targets(args.target)
    report: dict[str, Any] = {
        "mode": "apply" if args.apply else "dry-run",
        "source": args.source,
        "changes": {"created": [], "group_memberships_added": {}, "role_grants_added": {}},
        "targets": {},
    }

    async with streamablehttp_client(endpoint) as (read_stream, write_stream, _):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()

            source_user = await search_user(session, args.source)
            if source_user is None:
                raise MirrorError(f"Source user not found: {args.source}")
            source = await snapshot(session, source_user)
            primary_cid = str(source_user["cid"])
            report["source_details"] = {
                "uuid": source_user["uuid"],
                "primary_cid": primary_cid,
                "groups": len(source["groups"]),
                "direct_role_pairs": len(source["direct_pairs"]),
                "effective_cids": len(source["effective_cids"]),
                "effective_cid_role_pairs": len(source["effective_pairs"]),
            }

            resolved: dict[str, dict[str, Any]] = {}
            for target in targets:
                existing = await search_user(session, target["email"])
                if existing is None:
                    await validate_create(session, target, primary_cid)
                    if args.apply:
                        existing = await create_user(session, target, primary_cid)
                        report["changes"]["created"].append(target["email"])
                if existing is not None:
                    resolved[target["email"]] = existing

            if args.apply:
                group_additions: dict[str, list[str]] = defaultdict(list)
                role_additions: dict[str, dict[str, list[str]]] = {}
                for email, user in resolved.items():
                    current = await snapshot(session, user)
                    for group_id in source["groups"] - current["groups"]:
                        group_additions[group_id].append(user["uuid"])
                    missing_direct = source["direct_pairs"] - current["direct_pairs"]
                    by_cid: dict[str, list[str]] = defaultdict(list)
                    for cid, role_id in sorted(missing_direct):
                        by_cid[cid].append(role_id)
                    role_additions[email] = dict(by_cid)

                if group_additions:
                    resources = [
                        {"user_group_id": group_id, "user_uuids": uuids}
                        for group_id, uuids in sorted(group_additions.items())
                    ]
                    await call(
                        session,
                        "falcon_add_mssp_user_group_members",
                        {"confirm_execution": True, "body": {"resources": resources}},
                    )
                    report["changes"]["group_memberships_added"] = {
                        group_id: len(uuids) for group_id, uuids in group_additions.items()
                    }

                for email, by_cid in role_additions.items():
                    for cid, role_ids in by_cid.items():
                        await call(
                            session,
                            "falcon_grant_user_roles",
                            {
                                "confirm_execution": True,
                                "user_uuid": resolved[email]["uuid"],
                                "role_ids": role_ids,
                                "cid": cid,
                            },
                        )
                    if by_cid:
                        report["changes"]["role_grants_added"][email] = {
                            cid: len(role_ids) for cid, role_ids in by_cid.items()
                        }

            for target in targets:
                email = target["email"]
                verified_user = await search_user(session, email)
                if verified_user is None:
                    report["targets"][email] = {
                        "account_found": False,
                        "validated_for_creation": True,
                        "would_create": True,
                    }
                    continue
                current = await snapshot(session, verified_user)
                diff = comparison(source, current)
                report["targets"][email] = {
                    "account_found": True,
                    "status": verified_user.get("status"),
                    "source_assignments_present": not diff["missing_groups"]
                    and not diff["missing_direct_pairs"],
                    "effective_access_match": not diff["missing_effective_pairs"]
                    and not diff["extra_effective_pairs"],
                    "effective_cids_match": not diff["missing_cids"] and not diff["extra_cids"],
                    "differences": summarize_comparison(diff),
                }

    return report


def apply_succeeded(report: dict[str, Any]) -> bool:
    if report["mode"] != "apply":
        return True
    for target in report["targets"].values():
        if not target.get("account_found") or target.get("status") != "active":
            return False
        if not target.get("source_assignments_present"):
            return False
        if not target.get("effective_access_match") or not target.get("effective_cids_match"):
            return False
    return True


def main() -> int:
    try:
        report = asyncio.run(run(parse_args()))
    except (MirrorError, OSError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}, indent=2))
        return 1
    print(json.dumps(report, indent=2))
    return 0 if apply_succeeded(report) else 2


if __name__ == "__main__":
    sys.exit(main())
