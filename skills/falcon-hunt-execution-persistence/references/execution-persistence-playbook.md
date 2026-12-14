# Execution And Persistence Playbook

## Contents

1. Hunt matrix
2. Response and coverage controls
3. Tested CQL seeds
4. Chain reconstruction
5. Correlation and scoring
6. Evidence and report checks

## Hunt Matrix

| Hypothesis | Primary evidence | Corroboration | ATT&CK |
|---|---|---|---|
| Encoded or obfuscated scripting | Interpreter command and parent-child chain | decoded intent, download, detection, persistence action | T1059.001, T1027 |
| Trusted binary proxy execution | LOLBin with unusual content, parent, path, or network activity | rarity, payload hash, detection | T1218 |
| User-execution chain | Office, browser, archive, or document parent launches a script or binary | downloaded file, detection, zone or browser context | T1204 |
| Scheduled-task persistence | Task creation or modification with unusual principal, path, or command | creator process, later execution, detection | T1053.005 |
| Service persistence | New or modified service launches unusual content | service event, process start, deployment ownership | T1543.003 |
| Registry or startup persistence | Autorun value points to unusual content | value writer, subsequent execution, rarity | T1547.001 |
| WMI execution or persistence | WMI process, consumer, filter, or binding evidence | repeated execution, script intent, detection | T1047 |
| Systemd persistence | New unit has an unusual path, command, or owner | process execution, package ownership, first seen | T1543.002 |
| Kernel driver abuse | Driver load from user or temporary path, or vulnerable-driver detection | hash context, quarantine, service creation | T1068, T1547 |

## Response And Coverage Controls

### Normalize MCP Results

Falcon MCP responses can have one text content block per result or a single wrapper object. For every tool response:

1. Iterate every `content` block.
2. Parse each text block as JSON when possible.
3. Flatten `results`, `resources`, or event arrays when present.
4. Preserve errors, pagination, and metadata separately.
5. Count normalized records, not top-level content blocks alone.

### Detect Truncation

- A `table(..., limit=500)` result with 500 rows is capped.
- Use `count()` or `groupBy(..., function=count())` over the full window before sampling raw events.
- If a grouped result reaches its limit, group on fewer fields or split the UTC window into non-overlapping slices.
- Keep the same repository, start, and end values for correlated searches.
- Report partial coverage explicitly; never extrapolate a complete count from the newest capped rows.

### Protect Secrets

Do not persist or display raw command lines before redaction. Replace authentication material with typed placeholders such as `[REDACTED_OAUTH_CODE]`, `[REDACTED_TOKEN_PATH]`, or `[REDACTED_PASSWORD]`. Review URLs, script arguments, environment variables, installer commands, and RTR output. Delete temporary raw exports after the report is validated.

## Tested CQL Seeds

Use bounded `start`, `end`, and `repository` parameters with every query. First inspect a few records to confirm fields for the tenant:

```text
#event_simpleName=ScheduledTaskRegistered | head(5)
#event_simpleName=CreateService | head(5)
#event_simpleName=RegSystemConfigValueUpdate | head(5)
#event_simpleName=WmiFilterConsumerBindingEtw | head(5)
#event_simpleName=SystemdServiceCreated | head(5)
```

These are discovery seeds, not final analytics.

### Encoded PowerShell And Reflection

Aggregate before retrieving raw commands:

```text
#event_simpleName=ProcessRollup2 | CommandLine=*-EncodedCommand* | groupBy([ParentBaseFileName, FileName], function=count(), limit=500)
```

```text
#event_simpleName=ProcessRollup2 | event_platform=Win FileName=/powershell(?:_ise)?\.exe$/iF | CommandLine=/System\.Reflection\.BindingFlags|\.GetMethod\('Main'|\.GetMethods\(/iF | "UTC Time" := formatTime("%Y/%m/%d %H:%M:%S", field=@timestamp, locale="en_US", timezone="Z") | table(["UTC Time", cid, aid, ComputerName, UserName, ParentBaseFileName, FileName, CommandLine, ParentProcessId, ProcessId, SHA256HashData], limit=500)
```

Decode only selected commands in an isolated analysis context. Inspect intent, network access, file writes, and persistence behavior; do not label all encoded management commands suspicious.

### LOLBins

```text
#event_simpleName=ProcessRollup2 | FileName=/^(mshta|regsvr32|rundll32|certutil|bitsadmin|wmic|installutil|msbuild|regasm|regsvcs|cmstp)(\.exe)?$/i | groupBy([FileName, ParentBaseFileName], function=count(), limit=500)
```

Narrow rare parent-child pairs and inspect the sanitized command, signer, path, user, and prevalence. Common use by vendor software is a tuning candidate only after ownership validation.

### Office And Browser Child Processes

```text
#event_simpleName=ProcessRollup2 | ParentBaseFileName=/^(WINWORD|EXCEL|POWERPNT|OUTLOOK|MSACCESS|ONENOTE|VISIO|AcroRd32|chrome|msedge|firefox|7zFM|WinRAR)(\.exe)?$/i | FileName=/^(powershell|pwsh|cmd|wscript|cscript|mshta|rundll32|regsvr32|certutil|bitsadmin|curl|wmic)(\.exe)?$/i | groupBy([ParentBaseFileName, FileName], function=count(), limit=500)
```

Validate print-monitor callbacks, SSO helpers, ClickOnce applications, approved browser maintenance, and document-management integrations before escalation.

### Scheduled Tasks

```text
#event_simpleName=ScheduledTaskRegistered | TaskExecCommand=/powershell|pwsh|cmd(?:\.exe)?|mshta|wscript|cscript|rundll32|regsvr32/iF | groupBy([TaskName, TaskAuthor, TaskExecCommand, TaskExecArguments], function=count(), limit=500)
```

Inspect unusual task authors, user-writable paths, token or credential references, hidden tasks, and one-host prevalence. Correlate task creation with the creator process and later execution.

### Windows Services

```text
#event_simpleName=/CreateService|ModifyServiceBinary/ | ServiceImagePath=/\\Users\\|\\AppData\\|\\Temp\\|\\ProgramData\\|powershell|cmd\.exe|rundll32|regsvr32|mshta|wscript|cscript/iF | groupBy([#event_simpleName, ServiceDisplayName, ServiceObjectName, ServiceImagePath, ServiceStart], function=count(), limit=500)
```

Distinguish service installation, repeated status telemetry, and actual process execution. Verify deployment ownership for software installed from domain logon paths, management agents, remote-access tools, and security products.

### Registry Autoruns

```text
#event_simpleName=/Reg.*ValueUpdate/ | RegObjectName=/\\Software\\Microsoft\\Windows\\CurrentVersion\\(Run|RunOnce)(\\|$)|\\Explorer\\StartupApproved\\/i | groupBy([RegObjectName, RegValueName, RegStringValue], function=count(), limit=500)
```

```text
#event_simpleName=/Reg.*ValueUpdate/ | RegObjectName=/\\Software\\Microsoft\\Windows NT\\CurrentVersion\\(Winlogon|Windows)$/i | RegValueName=/^(Shell|Userinit|Taskman|VmApplet|AppInit_DLLs|Load|Run)$/i | groupBy([RegObjectName, RegValueName, RegStringValue], function=count(), limit=500)
```

Zero matches are supported only for the tested window and repository. Do not generalize to longer retention.

### WMI

```text
#event_simpleName=WmiCreateProcess | CommandLine=*-EncodedCommand* | count()
```

```text
#event_simpleName=WmiCreateProcess | CommandLine=/mshta|rundll32|regsvr32|certutil|bitsadmin|curl|wget|https?:|downloadstring|frombase64/i | groupBy([CommandLine], function=count(), limit=500)
```

```text
#event_simpleName=WmiFilterConsumerBindingEtw | groupBy([WmiConsumerName, WmiConsumerType, WmiFilterName, WmiFilterQuery], function=count(), limit=500)
```

WMI-launched encoded PowerShell is common in scanners and management tooling. Decode representative rare commands and identify vendor intent before escalating.

### Systemd

```text
#event_simpleName=SystemdServiceCreated | groupBy([SystemdUnitName, SystemdUnitPath], function=count(), limit=500)
```

Investigate units outside standard package paths, commands from writable locations, unusual users, and units appearing on a single host.

### Driver Loads

Discover driver event fields, then narrow by unusual path, hash, or detection. A representative detail shape is:

```text
#event_simpleName=/^(DriverLoad|ClassifiedModuleLoad)$/ | table([timestamp, ComputerName, aid, ImageFileName, FileName, FilePath, SHA256HashData, MD5HashData, SignatureState, SignerName], limit=100)
```

Prioritize user-profile or temporary paths, known vulnerable-driver detections, rootkit-capable open-source drivers, and unexpected firmware utilities. Verify whether Falcon quarantined the file and whether the driver remained loaded.

## CAO Content Validation

Use `falcon_search_hunting_guides` and `falcon_search_intelligence_queries`, then retrieve details. Search terms such as `encoded PowerShell`, `scheduled task`, `service creation`, `WMI persistence`, and `registry run key` are starting points only.

Before reusing content, confirm:

- name and description match the hypothesis
- language is CQL
- event source and fields exist in the selected repository
- query text is complete and does not mutate data
- returned content is not merely a phrase-prefix false match

If combining `q` and `filter` returns no results, retry broad search and validate details client-side. Record selected content IDs and rejected semantic mismatches.

## Chain Reconstruction

For every material lead capture:

1. Earliest activity timestamp
2. Hostname, AID, platform, user, and logon context
3. Parent, process, child, paths, IDs, and sanitized command
4. Payload source, dropped file, service, task, registry value, WMI object, unit, or driver
5. Hash and prevalence across hosts, users, parents, and time
6. Detection ID and control outcome such as prevented, killed, or quarantined
7. Intelligence result and ThreatGraph disposition
8. Deployment or system owner and required validation

A persistence artifact without subsequent execution can be material, but classify it as an unresolved attempt unless other evidence proves activation.

## Correlation And Scoring

### Detections

Use the detection FQL guide and activity `timestamp` for the hunt window. Creation time alone can omit activity attached to older detection containers. Deduplicate repeated records by stable detection ID and behavior timestamp before counting.

### Hosts

Use the live schema for canonical `falcon_search_hosts`. Resolve exact hostnames and reject ambiguous results. Retrieve known AIDs directly. Record last seen, sensor version, reduced-functionality mode, containment state, platform, and exposure.

### Intelligence And ThreatGraph

- An exact intelligence match can corroborate a finding; review confidence and labels rather than treating any record as malicious.
- No intelligence record means unknown, not benign.
- ThreatGraph HTTP 404 means graph data is unavailable or outside retention for that pivot. Label it a coverage gap.

### Confidence

- **High:** complete chain plus an independent signal such as malicious content, a high-quality detection, confirmed persistence execution, quarantine, or validated intelligence.
- **Medium:** complete, rare, suspicious chain with unresolved ownership or limited independent evidence.
- **Low:** incomplete chain, unknown prevalence, truncated commands, or likely administration awaiting confirmation.

Use `control success` when Falcon prevented, killed, or quarantined the immediate artifact, while still assigning follow-up severity for vulnerable software or repeated delivery.

## Evidence And Report Checks

| Field | Required content |
|---|---|
| Time | First and last UTC activity |
| Host | Exact hostname and AID |
| Principal | User, service account, or root context |
| Chain | Parent, process, child, and persistence or driver event |
| Command | Sanitized value only |
| Indicators | Paths, hashes, domains, IPs, or redacted URL |
| Falcon reference | Detection, lead, case, CAO content, intelligence, or graph result |
| Prevalence | Hosts, users, parents, and event count |
| Assessment | Classification, severity, confidence, rationale, and owner action |

Before delivery:

- verify every count is complete or labeled capped
- separate zero results, denied scope, unsupported tools, and retention gaps
- ensure detections use activity time
- ensure each hostname maps to one AID
- verify all command lines and URLs are sanitized
- state that the hunt was read-only
- list prioritized owner, remediation, validation, and containment actions
