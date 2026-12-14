#!/usr/bin/env python3
"""Normalize a local migration list. This script never contacts Falcon or migrates hosts."""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections.abc import Iterable, Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any, TypeAlias

TableRow: TypeAlias = tuple[int, Sequence[object], set[int]]
Provenance: TypeAlias = dict[str, str | int | None]
InputRow: TypeAlias = tuple[dict[str, object] | None, Provenance, set[str]]

FIELDS = ("hostname", "serial_number", "aid", "source_cid", "target_cid", "notes")
IDENTIFIERS = ("hostname", "serial_number", "aid")
SCOPE_FIELDS = set(FIELDS) - {"notes"}
HEX_ID = re.compile(r"[0-9a-fA-F]{32}\Z")


class InputError(ValueError):
    pass


def nonempty(value: object) -> bool:
    return value is not None and (not isinstance(value, str) or bool(value.strip()))


def header_name(value: object) -> str:
    if not isinstance(value, str):
        raise InputError("Column headers must be text.")
    name = value.strip().casefold().replace(" ", "_")
    return "aid" if name == "device_id" else name


def table_rows(
    rows: Iterable[TableRow], file_name: str, sheet: str | None = None
) -> Iterator[InputRow]:
    """rows yields (physical row number, values, formula column indexes)."""
    header: list[str | None] | None = None
    name: str | None
    seen_columns = set()
    for row_number, values, formulas in rows:
        provenance: Provenance = {"file": file_name, "sheet": sheet, "row": row_number}
        if not any(nonempty(v) for v in values):
            yield None, provenance, set()
            continue
        if header is None:
            header = []
            for index, value in enumerate(values):
                if not nonempty(value):
                    header.append(None)
                    continue
                if index in formulas:
                    raise InputError(f"Header row {row_number} contains a formula.")
                name = header_name(value)
                if name not in FIELDS:
                    raise InputError(f"Unsupported column {value!r}. Use: {', '.join(FIELDS)}.")
                if name in seen_columns:
                    raise InputError(f"Repeated column {name!r}.")
                seen_columns.add(name)
                header.append(name)
            if not seen_columns.intersection(IDENTIFIERS):
                raise InputError("The header must include hostname, serial_number, or aid.")
            continue
        item = {}
        formula_fields = set()
        for index, value in enumerate(values):
            name = header[index] if index < len(header) else None
            if name is None:
                if nonempty(value):
                    raise InputError(f"Row {row_number} has data in an unnamed column.")
                continue
            item[name] = value
            if index in formulas:
                formula_fields.add(name)
        yield item, provenance, formula_fields
    if header is None:
        raise InputError("The input has no header or data.")


def read_rows(path: Path, sheet: str | None, text_field: str) -> Iterator[InputRow]:
    file_name = str(path.resolve())
    suffix = path.suffix.casefold()
    if suffix != ".xlsx" and sheet:
        raise InputError("--sheet is only valid for XLSX input.")
    if suffix == ".txt":
        with path.open(encoding="utf-8-sig") as stream:
            for number, line in enumerate(stream, 1):
                value = line.strip()
                provenance: Provenance = {"file": file_name, "sheet": None, "row": number}
                yield ({text_field: value} if value else None), provenance, set()
        return
    if suffix in {".csv", ".tsv"}:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream, delimiter="\t" if suffix == ".tsv" else ",", strict=True)
            def rows() -> Iterator[TableRow]:
                while True:
                    number = reader.line_num + 1
                    try:
                        value = next(reader)
                    except StopIteration:
                        return
                    yield number, value, set()
            yield from table_rows(rows(), file_name)
        return
    if suffix != ".xlsx":
        raise InputError("Supported input formats: .csv, .tsv, .txt, .xlsx.")
    try:
        import openpyxl
    except ImportError as exc:
        raise InputError("XLSX input requires openpyxl in the selected Python runtime. No dependency was installed.") from exc
    workbook = openpyxl.load_workbook(path, read_only=True, data_only=False, keep_links=False)
    try:
        if sheet:
            if sheet not in workbook.sheetnames:
                raise InputError(f"Worksheet {sheet!r} was not found. Available: {', '.join(workbook.sheetnames)}.")
            selected = workbook[sheet]
        else:
            candidates = [ws for ws in workbook.worksheets if any(any(nonempty(c.value) for c in row) for row in ws.iter_rows())]
            if len(candidates) != 1:
                names = ", ".join(ws.title for ws in candidates) or "none"
                raise InputError(f"Select one nonempty worksheet with --sheet. Nonempty worksheets: {names}.")
            selected = candidates[0]
        def rows() -> Iterator[TableRow]:
            for number, cells in enumerate(selected.iter_rows(), 1):
                yield number, [c.value for c in cells], {i for i, c in enumerate(cells) if c.data_type == "f"}
        yield from table_rows(rows(), file_name, selected.title)
    finally:
        workbook.close()


def validate_id(value: str, label: str) -> str:
    if not HEX_ID.fullmatch(value):
        raise InputError(f"{label} must be exactly 32 hexadecimal characters (CID without checksum).")
    return value.lower()


def normalized_row(
    raw: Mapping[str, object], formula_fields: set[str], source_default: str | None,
    target_default: str | None,
) -> dict[str, str | None]:
    result: dict[str, str | None] = {}
    for key in FIELDS:
        value = raw.get(key)
        if key in SCOPE_FIELDS and key in formula_fields:
            raise InputError(f"{key} contains a formula; replace it with a literal text value.")
        if not nonempty(value):
            result[key] = None
            continue
        if key in SCOPE_FIELDS and not isinstance(value, str):
            raise InputError(f"{key} must be stored as text; numeric coercion can lose identifier characters.")
        text = str(value).strip()
        if key in SCOPE_FIELDS and (text.startswith("=") or any(ord(ch) < 32 for ch in text)):
            raise InputError(f"{key} must be a literal single-line identifier, not a formula or control sequence.")
        result[key] = validate_id(text, key) if key in {"aid", "source_cid", "target_cid"} else text
    result["source_cid"] = result["source_cid"] or source_default
    result["target_cid"] = result["target_cid"] or target_default
    if not any(result[key] for key in IDENTIFIERS):
        raise InputError("Provide at least one of hostname, serial_number, or aid.")
    if not result["target_cid"]:
        raise InputError("Provide target_cid in this row or use --target-cid after resolving the destination CID.")
    return result


def shared_identity(left: Mapping[str, Any], right: Mapping[str, Any], field: str) -> bool:
    if field != "hostname":
        return True
    if left["source_cid"] and right["source_cid"] and left["source_cid"] != right["source_cid"]:
        return False  # Hostnames are not unique across tenants.
    for stronger in ("aid", "serial_number"):
        if left[stronger] and right[stronger] and left[stronger].casefold() != right[stronger].casefold():
            return False  # Distinct strong identifiers still require live validation.
    return True


def find_conflicts(requests: list[dict[str, Any]]) -> list[dict[str, object]]:
    index: dict[tuple[str, str], list[int]] = {}
    reported = set()
    conflicts: list[dict[str, object]] = []
    for position, request in enumerate(requests):
        candidates: set[int] = set()
        for field in IDENTIFIERS:
            if request[field]:
                key = (field, request[field].casefold())
                for earlier in index.get(key, []):
                    if shared_identity(request, requests[earlier], field):
                        candidates.add(earlier)
                index.setdefault(key, []).append(position)
        for earlier in sorted(candidates):
            other = requests[earlier]
            differences = [key for key in ("source_cid", "target_cid", "aid", "serial_number", "hostname")
                           if request[key] and other[key] and request[key].casefold() != other[key].casefold()]
            if not differences:
                continue
            pair = (earlier, position)
            if pair in reported:
                continue
            reported.add(pair)
            conflicts.append({"request_ids": [other["request_id"], request["request_id"]],
                              "differing_fields": differences,
                              "message": "Overlapping identifiers have conflicting mappings; resolve against Falcon before selecting either row."})
            other["input_status"] = request["input_status"] = "conflict"
    return conflicts


def normalize(
    path: Path, sheet: str | None = None, text_field: str = "hostname",
    source_cid: str | None = None, target_cid: str | None = None,
) -> dict[str, Any]:
    report: dict[str, Any] = {"schema_version": 1, "validation_scope": "input_only", "validation_status": "invalid",
              "executable": False, "source_file": str(path.resolve()), "requests": [], "errors": [], "conflicts": []}
    counts = {"input_rows": 0, "blank_rows_skipped": 0, "requests": 0, "duplicate_rows_collapsed": 0,
              "errors": 0, "conflicts": 0, "requests_missing_source_cid": 0, "distinct_targets": 0}
    report["counts"] = counts
    seen: dict[tuple[str | None, ...], int] = {}
    try:
        source_cid = validate_id(source_cid.strip(), "--source-cid") if source_cid else None
        target_cid = validate_id(target_cid.strip(), "--target-cid") if target_cid else None
        for raw, provenance, formulas in read_rows(path, sheet, text_field):
            if raw is None:
                counts["blank_rows_skipped"] += 1
                continue
            counts["input_rows"] += 1
            try:
                row: dict[str, Any] = normalized_row(raw, formulas, source_cid, target_cid)
            except InputError as exc:
                report["errors"].append({"provenance": provenance, "message": str(exc)})
                continue
            key = tuple(row[field] for field in FIELDS)
            if key in seen:
                report["requests"][seen[key]]["provenance"].append(provenance)
                counts["duplicate_rows_collapsed"] += 1
                continue
            seen[key] = len(report["requests"])
            row.update({"request_id": f"r{len(report['requests']) + 1:06d}", "input_status": "unresolved",
                        "provenance": [provenance]})
            report["requests"].append(row)
    except Exception as exc:
        # File readers raise format-specific exceptions (ZIP/XML/XLSX included).
        # Return a non-executable report for unreadable input instead of partial success.
        report["errors"].append({"provenance": {"file": str(path.resolve()), "sheet": sheet, "row": None}, "message": str(exc)})
    if not counts["input_rows"] and not report["errors"]:
        report["errors"].append({"provenance": {"file": str(path.resolve()), "sheet": sheet, "row": None}, "message": "The input contains no system rows."})
    report["conflicts"] = find_conflicts(report["requests"])
    counts.update({"requests": len(report["requests"]), "errors": len(report["errors"]), "conflicts": len(report["conflicts"]),
                   "requests_missing_source_cid": sum(not row["source_cid"] for row in report["requests"]),
                   "distinct_targets": len({row["target_cid"] for row in report["requests"]})})
    report["target_cids"] = sorted({row["target_cid"] for row in report["requests"]})
    report["validation_status"] = "invalid" if report["errors"] or report["conflicts"] else "valid"
    report["next_step"] = "Resolve each row to one current Falcon host and validate destination, permissions, policy plan, and execution authorization. Deduplicate resolved AIDs before creating jobs."
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", type=Path, help="Write JSON here; otherwise use stdout.")
    parser.add_argument("--overwrite", action="store_true", help="Allow replacing an existing JSON output file.")
    parser.add_argument("--sheet", help="XLSX worksheet name; required when several worksheets contain data.")
    parser.add_argument("--source-cid", help="Fill blank source_cid cells with this CID; source can remain unresolved.")
    parser.add_argument("--target-cid", help="Fill blank target_cid cells with this CID; explicit row destinations remain unchanged.")
    parser.add_argument("--text-field", choices=IDENTIFIERS, default="hostname", help="Identifier type for TXT lines (default: hostname).")
    args = parser.parse_args()
    if args.output and args.output.resolve() == args.input.resolve():
        parser.error("The JSON output must not replace the input file.")
    report = normalize(args.input, args.sheet, args.text_field, args.source_cid, args.target_cid)
    serialized = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    try:
        if args.output:
            with args.output.open("w" if args.overwrite else "x", encoding="utf-8") as stream:
                stream.write(serialized)
        else:
            sys.stdout.write(serialized)
    except OSError as exc:
        parser.error(f"Could not write output: {exc}")
    counts = report["counts"]
    print(f"Input validation: {report['validation_status']}; {counts['requests']} requests; "
          f"{counts['duplicate_rows_collapsed']} duplicate rows collapsed; {counts['errors']} errors; "
          f"{counts['conflicts']} conflicts. No Falcon calls performed.", file=sys.stderr)
    return 0 if report["validation_status"] == "valid" else 2


if __name__ == "__main__":
    raise SystemExit(main())
