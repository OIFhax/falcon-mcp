# Falcon Compliance Evidence Source Patterns

## Source Selection

| Control intent | Preferred Falcon source | Default artifact | Required validation |
|---|---|---|---|
| File integrity monitoring | FileVantage Changes | Screenshot | Tenant/module context, Changes tab, relevant columns, current full timestamps, visible OS date/time when required |
| USB population or assigned policy | Hosts plus Device Control policy metadata | XLSX | One row per target host; policy ID/name, applied state, platform, last seen |
| USB enforcement or use | Device Control policy plus bounded NGSIEM device events | Screenshot and XLSX | Full-block setting; target AIDs/CID; event action, device, policy group, UTC time |
| Anti-malware enforcement | Prevention policy settings plus host assignments | Screenshot and XLSX | On-write detection/quarantine, ML/prevention levels, exceptions, applied state |
| External-media scanning | Prevention policy USB insertion/on-demand settings plus assignments | Screenshot and XLSX | Per-policy setting and target-host effective assignment |
| AutoRun or AutoPlay | Configuration Assessment | XLSX | Exact target AIDs; rule ID/name; pass/fail; assessment time; no hidden failures |
| Hash/custom IOC blocking | Prevention policy custom indicator blocking plus assignments | Screenshot and XLSX | Enabled setting and effective host assignment; do not imply blocklist contents |
| Removable-media inventory | Target host inventory plus Device Control assignment | XLSX | Full target population, platform, network fields, policy name and applied state |
| Falcon content currency | Content/channel state API | XLSX | Prior schema, content timestamps, update policy, override state, missing values |
| Malware last scan | On-demand scan history or another explicit scan source | Export or gap | A scan timestamp is mandatory; content update timestamps are not substitutes |

## Evidence Classification Rules

1. Follow the control description first and the prior artifact format second.
2. A screenshot proves visible console state at capture time. It does not prove fleet-wide assignment.
3. A policy export proves assignments only when it includes target hosts and applied state.
4. An event export proves observed activity only for its retained query window.
5. A Configuration Assessment export may demonstrate both pass and fail. Never summarize mixed results as compliant.
6. If the prior artifact came from Intune, another EDR, or a manual source, label the mismatch. Collect only what Falcon can actually prove.

## CID Scoping

Use this order:

1. Pass `member_cid` to a declared Falcon MCP tool when supported.
2. Build a target-CID AID snapshot through Hosts.
3. For APIs without child-CID filtering, query only those AIDs in bounded batches.
4. Reject or separately flag any returned record whose AID is outside the snapshot.
5. For NGSIEM, constrain both the repository/time window and target AIDs or child CID fields supported by the event schema.

Never rely on a UI tenant label alone to scope exported API data.

Keep a separate entity-to-CID map when a matrix covers multiple companies or business units. Keep each entity’s evidence separate even when Falcon tenant names share a prefix.

## Workstation-Only Cohorts

When the request excludes cloud and server assets, require all three host conditions before creating the AID allowlist:

1. `platform_name` is `Windows` or `Mac`
2. `product_type_desc` is `Workstation`
3. `service_provider` is empty

Filter every export by that AID allowlist. For event and assessment reports, allow fewer unique AIDs than the population only when the manifest records the expected event/assessment coverage. For FileVantage, filter the Changes view to a representative allowlisted Windows or Mac hostname and show Hostname and Platform columns; a workstation host-group filter alone is insufficient because cloud workstations can share that group.

## Manifest Schema

```json
{
  "collection": {
    "date": "2026-01-01",
    "screenshot_refresh_date": "2026-01-08",
    "screenshot_zoom": "110%",
    "screenshot_dimensions": "2560x1440",
    "screenshot_capture_method": "macOS full-display screencapture",
    "screenshot_clock": "Visible OS date and time in the same unedited image",
    "screenshot_timezone": "UTC",
    "tenant": "Example tenant",
    "member_cid": "32-character-cid",
    "host_count": 123,
    "aid_allowlist": "manifests/workstation_aids.txt",
    "cohort_csv": "manifests/workstation_cohort.csv",
    "population_filter": {
      "platforms": ["Windows", "Mac"],
      "product_type_desc": "Workstation",
      "exclude_service_provider": true
    }
  },
  "root": "/absolute/path/to/evidence-set",
  "artifacts": [
    {
      "item": "2",
      "control": "0903.10f1Organizational.1",
      "paths": ["current/USB_Policy_Example_2026_01_01.xlsx"],
      "type": "export",
      "source_csv": "current/workstation-inventory.csv",
      "expected_rows": 123,
      "expected_unique_hosts": 123,
      "destination": "https://sharepoint.example/path",
      "status": "verified",
      "notes": "Exact filename and upload-success alert verified.",
      "capture_time_local": "2026-01-08 11:20 UTC"
    }
  ]
}
```

Allowed status values are `verified`, `blocked`, and `pending`. A blocked entry requires `notes` explaining the concrete failure. Use `--require-verified` with the validator when no blockers are acceptable.

## Common Failure Handling

- **Child-CID filter unsupported:** query exact target AIDs; never accept unscoped results.
- **Stale host lacks policy metadata:** retain the row and mark metadata unavailable.
- **Prior workbook title conflicts with content:** preserve useful schema but name the actual evidence limitation.
- **No scan results:** report a source gap; do not replace scan history with content currency.
- **SharePoint link resolves elsewhere:** inspect the parent library read-only. Use a renamed/moved folder only when the same control ID, control semantics, and prior artifacts establish continuity; record original and resolved URLs. Never upload directly to the parent.
- **SharePoint folder unavailable:** preserve local evidence, mark blocked, and report the resolved error/folder.
- **Falcon session returns to the parent tenant:** switch back to the target child tenant and revalidate its visible name before capturing evidence.
- **Screenshot text is too small:** inspect effective browser zoom and recapture at 110% as the default clarity baseline; use 125% only when it does not hide required fields.
- **Zoom hides required columns or settings:** reduce one zoom step and prioritize complete, readable control evidence over maximum magnification.
- **Browser screenshot omits system date/time:** reject it and recapture the full operating-system display. On macOS, use `screencapture -x -D <display>` with the menu-bar clock fully visible.
- **Automation banner or product modal reappears:** close it immediately before the system capture and recapture if any part remains visible.
- **System capture records the wrong Chrome tab:** make Falcon the foreground tab and take a disposable candidate capture before changing the current evidence file.
- **Browser debugging banner cannot be cleared reliably:** complete navigation, release or cancel the browser-debugging session, then use the system screenshot tool. Reconnect only after capture when upload work remains.
- **macOS privacy or accessibility prompt appears:** do not include it and do not grant new access without approval. Dismiss or have the user resolve it, then recapture.
- **Clock is cropped, time-only, unreadable, or added as an overlay:** reject the image. The original system date/time must be legible in the same unedited image as the Falcon tenant and control state.
- **Screenshot extension does not match its binary signature:** convert it to the intended format or rename it before upload, re-run local validation, and replace any already-uploaded bad version.
- **Browser upload succeeds but file is absent:** keep status pending and retry verification; do not infer success from the chooser closing.
- **Explicit replacement requested:** verify the new dated filename before recycling only the exact superseded file, then confirm one new and zero old copies remain.
- **Corrected binary uses an existing current filename:** require replacement authorization, then choose repository version replacement; verify the modified time advanced and the prior dated filename is still absent.
