#!/usr/bin/env python3
"""Validate local Falcon compliance artifacts and their upload manifest."""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import zipfile
from pathlib import Path

DATE_PATTERN = re.compile(r"20\d{2}[-_]\d{2}[-_]\d{2}")
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
ALLOWED_STATUS = {"verified", "blocked", "pending"}


def resolve_path(root: Path, value: str) -> Path:
    path = Path(value).expanduser()
    return path if path.is_absolute() else root / path


def validate_file(path: Path) -> list[str]:
    errors: list[str] = []
    if not path.is_file():
        return [f"missing file: {path}"]
    if path.stat().st_size < 1024:
        errors.append(f"file is unexpectedly small: {path}")
    if not DATE_PATTERN.search(path.name):
        errors.append(f"filename lacks a YYYY-MM-DD or YYYY_MM_DD date: {path.name}")

    suffix = path.suffix.lower()
    if suffix == ".png":
        with path.open("rb") as handle:
            if handle.read(8) != PNG_SIGNATURE:
                errors.append(f"invalid PNG signature: {path}")
    elif suffix == ".xlsx":
        try:
            with zipfile.ZipFile(path) as workbook:
                names = set(workbook.namelist())
                required = {"[Content_Types].xml", "xl/workbook.xml"}
                missing = sorted(required - names)
                if missing:
                    errors.append(f"invalid XLSX structure in {path}: missing {missing}")
                if not any(name.startswith("xl/worksheets/sheet") for name in names):
                    errors.append(f"XLSX has no worksheets: {path}")
                bad_member = workbook.testzip()
                if bad_member:
                    errors.append(f"corrupt XLSX member in {path}: {bad_member}")
        except zipfile.BadZipFile:
            errors.append(f"invalid XLSX ZIP container: {path}")
    else:
        errors.append(f"unsupported artifact type: {path}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument(
        "--require-verified",
        action="store_true",
        help="Fail when any artifact destination is pending or blocked.",
    )
    args = parser.parse_args()

    manifest_path = args.manifest.expanduser().resolve()
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: cannot read manifest: {exc}", file=sys.stderr)
        return 1

    root = Path(manifest.get("root", manifest_path.parent)).expanduser()
    if not root.is_absolute():
        root = (manifest_path.parent / root).resolve()

    errors: list[str] = []
    warnings: list[str] = []
    collection = manifest.get("collection", {})
    allowlist: set[str] | None = None
    allowlist_value = collection.get("aid_allowlist")
    if allowlist_value:
        allowlist_path = resolve_path(root, str(allowlist_value))
        try:
            allowlist = {
                line.strip()
                for line in allowlist_path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            }
        except OSError as exc:
            errors.append(f"cannot read AID allowlist {allowlist_path}: {exc}")
        expected_host_count = collection.get("host_count")
        if allowlist is not None and expected_host_count != len(allowlist):
            errors.append(
                f"AID allowlist has {len(allowlist)} IDs; "
                f"collection host_count is {expected_host_count}"
            )

    population_filter = collection.get("population_filter", {})
    allowed_platforms = set(population_filter.get("platforms", []))
    required_type = population_filter.get("product_type_desc")
    require_no_provider = bool(population_filter.get("exclude_service_provider"))
    cohort_value = collection.get("cohort_csv")
    if cohort_value:
        cohort_path = resolve_path(root, str(cohort_value))
        try:
            with cohort_path.open(newline="", encoding="utf-8-sig") as handle:
                cohort_reader = csv.DictReader(handle)
                cohort_fields = cohort_reader.fieldnames or []
                cohort_rows = list(cohort_reader)
        except OSError as exc:
            errors.append(f"cannot read cohort CSV {cohort_path}: {exc}")
        else:
            required_fields = {"Host ID", "Platform", "Type", "Service Provider"}
            missing_fields = sorted(required_fields - set(cohort_fields))
            if missing_fields:
                errors.append(f"cohort CSV is missing fields: {missing_fields}")
            cohort_ids = {row.get("Host ID", "").strip() for row in cohort_rows}
            cohort_ids.discard("")
            expected_host_count = collection.get("host_count")
            if len(cohort_rows) != expected_host_count:
                errors.append(
                    f"cohort CSV has {len(cohort_rows)} rows; "
                    f"collection host_count is {expected_host_count}"
                )
            if len(cohort_ids) != len(cohort_rows):
                errors.append("cohort CSV contains missing or duplicate Host ID values")
            if allowlist is not None and cohort_ids != allowlist:
                errors.append("cohort CSV Host IDs do not exactly match the AID allowlist")
            if allowed_platforms:
                cohort_platforms = {
                    row.get("Platform", "").strip() for row in cohort_rows
                }
                invalid = sorted(cohort_platforms - allowed_platforms)
                if invalid:
                    errors.append(f"cohort CSV contains disallowed platforms: {invalid}")
            if required_type:
                invalid_types = sorted(
                    {
                        row.get("Type", "").strip()
                        for row in cohort_rows
                        if row.get("Type", "").strip() != required_type
                    }
                )
                if invalid_types:
                    errors.append(
                        f"cohort CSV contains non-{required_type} types: {invalid_types}"
                    )
            if require_no_provider:
                providers = sorted(
                    {
                        row.get("Service Provider", "").strip()
                        for row in cohort_rows
                    }
                    - {""}
                )
                if providers:
                    errors.append(f"cohort CSV contains service providers: {providers}")
            member_cid = str(collection.get("member_cid", ""))
            if member_cid and "Falcon CID" in cohort_fields:
                invalid_cids = sorted(
                    {
                        row.get("Falcon CID", "").strip()
                        for row in cohort_rows
                        if row.get("Falcon CID", "").strip() != member_cid
                    }
                )
                if invalid_cids:
                    errors.append(f"cohort CSV contains unexpected CIDs: {invalid_cids}")
    elif population_filter:
        errors.append("population_filter requires collection.cohort_csv")

    checked_sources: set[tuple[str, int | None, int | None]] = set()
    artifacts = manifest.get("artifacts")
    if not isinstance(artifacts, list) or not artifacts:
        errors.append("manifest must contain a non-empty artifacts list")
        artifacts = []

    for entry in artifacts:
        item = str(entry.get("item", "?"))
        status = entry.get("status")
        if status not in ALLOWED_STATUS:
            errors.append(f"item {item}: invalid status {status!r}")
        if status == "blocked" and not str(entry.get("notes", "")).strip():
            errors.append(f"item {item}: blocked status requires notes")
        if args.require_verified and status != "verified":
            errors.append(f"item {item}: status is {status!r}, not verified")
        elif status != "verified":
            warnings.append(f"item {item}: upload status is {status}")

        destination = str(entry.get("destination", ""))
        if not destination.startswith("https://"):
            errors.append(f"item {item}: destination must be an HTTPS URL")

        paths = entry.get("paths")
        if not isinstance(paths, list) or not paths:
            errors.append(f"item {item}: paths must be a non-empty list")
            continue
        for value in paths:
            path = resolve_path(root, str(value))
            errors.extend(f"item {item}: {message}" for message in validate_file(path))

        source_value = entry.get("source_csv")
        if not source_value:
            continue
        source_path = resolve_path(root, str(source_value))
        expected_rows = entry.get("expected_rows")
        expected_unique = entry.get("expected_unique_hosts")
        source_key = (str(source_path), expected_rows, expected_unique)
        if source_key in checked_sources:
            continue
        checked_sources.add(source_key)
        try:
            with source_path.open(newline="", encoding="utf-8-sig") as handle:
                reader = csv.DictReader(handle)
                fields = reader.fieldnames or []
                rows = list(reader)
        except OSError as exc:
            errors.append(f"item {item}: cannot read source CSV {source_path}: {exc}")
            continue

        if "Host ID" not in fields:
            errors.append(f"item {item}: source CSV lacks Host ID: {source_path}")
            continue
        host_ids = {row.get("Host ID", "").strip() for row in rows}
        host_ids.discard("")
        if expected_rows is not None and len(rows) != expected_rows:
            errors.append(
                f"item {item}: source CSV has {len(rows)} rows; expected {expected_rows}"
            )
        if expected_unique is not None and len(host_ids) != expected_unique:
            errors.append(
                f"item {item}: source CSV has {len(host_ids)} unique hosts; "
                f"expected {expected_unique}"
            )
        if allowlist is not None:
            outside = sorted(host_ids - allowlist)
            if outside:
                errors.append(
                    f"item {item}: source CSV contains {len(outside)} AIDs "
                    f"outside the allowlist; first={outside[0]}"
                )
        if allowed_platforms and "Platform" in fields:
            observed = {row.get("Platform", "").strip() for row in rows}
            observed.discard("")
            invalid = sorted(observed - allowed_platforms)
            if invalid:
                errors.append(f"item {item}: disallowed platforms in source CSV: {invalid}")
        if required_type and "Type" in fields:
            invalid_types = sorted(
                {
                    row.get("Type", "").strip()
                    for row in rows
                    if row.get("Type", "").strip() != required_type
                }
            )
            if invalid_types:
                errors.append(
                    f"item {item}: source CSV contains non-{required_type} types: "
                    f"{invalid_types}"
                )
        if require_no_provider and "Service Provider" in fields:
            providers = sorted(
                {row.get("Service Provider", "").strip() for row in rows}
                - {""}
            )
            if providers:
                errors.append(
                    f"item {item}: source CSV contains service providers: {providers}"
                )

    for warning in warnings:
        print(f"WARN: {warning}")
    for error in errors:
        print(f"ERROR: {error}", file=sys.stderr)

    verified = sum(entry.get("status") == "verified" for entry in artifacts)
    print(
        f"Validated {len(artifacts)} manifest entries: "
        f"{verified} verified, {len(warnings)} not verified, {len(errors)} errors."
    )
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
