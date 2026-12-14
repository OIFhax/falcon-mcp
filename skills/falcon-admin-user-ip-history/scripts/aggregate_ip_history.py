#!/usr/bin/env python3
"""Aggregate Falcon AgentConnect and host network-history JSON."""

from __future__ import annotations

import argparse
import ipaddress
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


def walk_json(value: Any) -> Iterable[Any]:
    """Yield nested JSON values, including JSON encoded in MCP text blocks."""
    yield value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return
        yield from walk_json(parsed)
    elif isinstance(value, list):
        for item in value:
            yield from walk_json(item)
    elif isinstance(value, dict):
        for item in value.values():
            yield from walk_json(item)


def records_with(root: Any, required: set[str]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for value in walk_json(root):
        if isinstance(value, dict) and required.issubset(value):
            records.append(value)
    return records


def number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.replace(",", ""))
        except ValueError:
            return None
    if isinstance(value, dict):
        for key in ("value", "raw", "number"):
            if key in value:
                return number(value[key])
    return None


def timestamp_ms(value: Any) -> int | None:
    numeric = number(value)
    if numeric is not None:
        if abs(numeric) < 100_000_000_000:
            numeric *= 1000
        return int(numeric)
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return int(parsed.timestamp() * 1000)


def iso_utc(value: int | None) -> str | None:
    if value is None:
        return None
    return (
        datetime.fromtimestamp(value / 1000, timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


def valid_ip(value: Any) -> str | None:
    text = str(value or "").strip()
    try:
        return str(ipaddress.ip_address(text))
    except ValueError:
        return None


def new_item(ip: str) -> dict[str, Any]:
    return {
        "ip": ip,
        "first_ms": None,
        "last_ms": None,
        "observations": 0,
        "sources": set(),
        "peers": set(),
    }


def update_range(item: dict[str, Any], first: int | None, last: int | None) -> None:
    for key, value, reducer in (
        ("first_ms", first, min),
        ("last_ms", last, max),
    ):
        if value is None:
            continue
        current = item[key]
        item[key] = value if current is None else reducer(current, value)


def ip_sort_key(item: dict[str, Any]) -> tuple[int, int]:
    parsed = ipaddress.ip_address(item["ip"])
    return parsed.version, int(parsed)


def finish(items: dict[str, dict[str, Any]], peer_name: str) -> list[dict[str, Any]]:
    output = []
    for item in items.values():
        parsed = ipaddress.ip_address(item["ip"])
        output.append(
            {
                "ip": item["ip"],
                "globally_routable": parsed.is_global,
                "first_seen": iso_utc(item["first_ms"]),
                "last_seen": iso_utc(item["last_ms"]),
                "agent_connect_observations": item["observations"] or None,
                "sources": sorted(item["sources"]),
                peer_name: sorted(
                    item["peers"],
                    key=lambda value: (ipaddress.ip_address(value).version, int(ipaddress.ip_address(value))),
                ),
            }
        )
    return sorted(output, key=ip_sort_key)


def aggregate(agent_root: Any, network_root: Any | None) -> dict[str, Any]:
    local: dict[str, dict[str, Any]] = {}
    external: dict[str, dict[str, Any]] = {}
    seen_rows: set[tuple[Any, ...]] = set()
    pair_keys: set[tuple[str, str]] = set()
    event_count = 0
    earliest: int | None = None
    latest: int | None = None

    for row in records_with(agent_root, {"LocalAddressIP4", "aip"}):
        local_ip = valid_ip(row.get("LocalAddressIP4"))
        external_ip = valid_ip(row.get("aip"))
        if not local_ip or not external_ip:
            continue
        count_value = number(row.get("event_count"))
        count = int(count_value) if count_value is not None else 0
        first = timestamp_ms(row.get("first_seen"))
        last = timestamp_ms(row.get("last_seen"))
        signature = (local_ip, external_ip, count, first, last)
        if signature in seen_rows:
            continue
        seen_rows.add(signature)
        pair_keys.add((local_ip, external_ip))
        event_count += count
        if first is not None:
            earliest = first if earliest is None else min(earliest, first)
        if last is not None:
            latest = last if latest is None else max(latest, last)

        local_item = local.setdefault(local_ip, new_item(local_ip))
        external_item = external.setdefault(external_ip, new_item(external_ip))
        for item, peer in ((local_item, external_ip), (external_item, local_ip)):
            item["observations"] += count
            item["sources"].add("NGSIEM AgentConnect")
            item["peers"].add(peer)
            update_range(item, first, last)

    seen_network: set[tuple[str, int | None]] = set()
    if network_root is not None:
        for row in records_with(network_root, {"ip_address", "timestamp"}):
            address = valid_ip(row.get("ip_address"))
            observed = timestamp_ms(row.get("timestamp"))
            if not address or (address, observed) in seen_network:
                continue
            seen_network.add((address, observed))
            item = local.setdefault(address, new_item(address))
            item["sources"].add("Hosts API")
            update_range(item, observed, observed)

    return {
        "summary": {
            "local_address_count": len(local),
            "internet_facing_address_count": len(external),
            "local_external_pair_count": len(pair_keys),
            "agent_connect_event_count": event_count,
            "earliest_agent_connect": iso_utc(earliest),
            "latest_agent_connect": iso_utc(latest),
        },
        "internet_facing_addresses": finish(external, "local_addresses"),
        "local_addresses": finish(local, "internet_facing_addresses"),
    }


def markdown(result: dict[str, Any]) -> str:
    summary = result["summary"]
    lines = [
        "# Falcon User IP History Aggregate",
        "",
        f"- Endpoint-local addresses: {summary['local_address_count']}",
        f"- Internet-facing addresses: {summary['internet_facing_address_count']}",
        f"- AgentConnect events: {summary['agent_connect_event_count']}",
        f"- Earliest AgentConnect: {summary['earliest_agent_connect'] or '-'}",
        f"- Latest AgentConnect: {summary['latest_agent_connect'] or '-'}",
        "",
        "## Internet-Facing Addresses",
        "",
        "| IP | First seen (UTC) | Last seen (UTC) | Observations | Global |",
        "|---|---:|---:|---:|---|",
    ]
    for item in result["internet_facing_addresses"]:
        lines.append(
            f"| `{item['ip']}` | {item['first_seen'] or '-'} | "
            f"{item['last_seen'] or '-'} | {item['agent_connect_observations'] or '-'} | "
            f"{'yes' if item['globally_routable'] else 'no'} |"
        )
    lines.extend(
        [
            "",
            "## Endpoint-Local Addresses",
            "",
            "| IP | First seen (UTC) | Last seen (UTC) | Observations | Sources |",
            "|---|---:|---:|---:|---|",
        ]
    )
    for item in result["local_addresses"]:
        lines.append(
            f"| `{item['ip']}` | {item['first_seen'] or '-'} | "
            f"{item['last_seen'] or '-'} | {item['agent_connect_observations'] or '-'} | "
            f"{' + '.join(item['sources'])} |"
        )
    return "\n".join(lines) + "\n"


def load_json(path: Path) -> Any:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Aggregate Falcon AgentConnect and Hosts network-history JSON."
    )
    parser.add_argument("--agent-connect", required=True, type=Path)
    parser.add_argument("--network-history", type=Path)
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        agent_root = load_json(args.agent_connect)
        network_root = load_json(args.network_history) if args.network_history else None
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    result = aggregate(agent_root, network_root)
    if not result["internet_facing_addresses"] and not result["local_addresses"]:
        print("error: no Falcon IP history records found", file=sys.stderr)
        return 2
    if args.format == "markdown":
        sys.stdout.write(markdown(result))
    else:
        json.dump(result, sys.stdout, indent=2)
        sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
