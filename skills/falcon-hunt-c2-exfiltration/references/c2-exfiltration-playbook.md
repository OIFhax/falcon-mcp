# C2 And Exfiltration Playbook

## Hunt Matrix

| Hypothesis | Primary evidence | Corroboration | ATT&CK |
|---|---|---|---|
| Application-layer C2 | Repeated process-to-destination communication | timing pattern, rare process, intelligence, alert | T1071 |
| Tool or payload transfer | Connection followed by file or process evidence | hash, execution, alert, graph sighting | T1105 |
| Exfiltration over C2 | Staged data followed by measurable outbound transfer | repeated volume, destination context, alert | T1041 |
| Exfiltration over alternate protocol | Transfer over DNS or another unusual protocol | payload characteristics, volume, reputation | T1048 |
| Archive collection or staging | Archive or encryption immediately before transfer | process lineage, assessed archive, egress | T1560.001 |
| Exfiltration to web service | Unsanctioned cloud, webmail, or file-transfer use with data movement | bytes, archive, user anomaly, DLP action | T1567.002 |

Do not assign an exfiltration technique when only a connection is observed.

## Tool Sequence

1. Verify server capabilities as described in SKILL.md and freeze the UTC window.
2. Inventory repository and event coverage.
3. Search exact CAO hunting guides and intelligence queries.
4. Page all Alerts v2 products for the activity window.
5. Separate Data Protection anomaly and rule-based records.
6. Run bounded network, DNS, process, archive, and egress queries.
7. Resolve hosts and application identity.
8. Enrich exact indicators with Intelligence and ThreatGraph.
9. Search linked case metadata.
10. Build observed timelines and classify each hypothesis.

## MCP Response Normalization

Inspect all content blocks before counting results:

- Alerts v2: usually one JSON text block with `{results, pagination, filter_used}`.
- CAO, NGSIEM, hosts, and applications: may emit one JSON object per text block.
- Clean zero: may be an empty `content` array with `isError: false`.
- Tool failure: can be a structured error inside a successful MCP transport response.

Do not assume the first content block is the complete response.

## Alerts Pagination

Use an explicit offset loop:

```text
offset = 0
while offset < pagination.total:
  request(limit, offset, activity timestamp filter)
  process every result
  stop if returned page is empty
  offset += returned result count
```

Continue even when `pagination.next` is null. Deduplicate by composite alert ID and report the unique count.

## Data Protection Semantics

Keep these evidence classes separate:

| Evidence | Meaning | Volume rule |
|---|---|---|
| Rule-based DLP alert | File or content matched a policy rule | Sum only distinct file/event records |
| Anomaly DLP alert | Detector identified unusual aggregate behavior | Label as detector-reported; do not add to rule volume |
| `DataEgress` | Event-level transfer to a destination | Prefer for specific bytes and event time |
| `DataEgressEnriched` | Egress plus destination or classification context | Correlate to the base egress event |
| `DataProtectionDataEncryption` | Data was encrypted before transfer | Use as staging corroboration |
| `DataProtectionArchiveAssessed` | Archive metadata was assessed | Correlate by process and time; redact filenames |
| `ZipFileWritten` or archive event | Archive creation or write | Supports T1560.001 when linked to transfer |

Preserve response actions exactly. `not_covered` is a control gap, `allowed` is an observed policy decision, and `blocked` shows prevention worked. A null response action on anomaly records is not equivalent to allowed.

The alert timestamp can fall inside the hunt while the underlying transfer timestamp falls outside it. State both and use the alert activity timestamp for paging completeness.

## Discovery Seeds

Verify fields before adding constraints:

```text
#event_simpleName=NetworkConnectIP4
#event_simpleName=NetworkConnectIP6
#event_simpleName=DnsRequest
#event_simpleName=ProcessRollup2
#event_simpleName=DataEgress
#event_simpleName=DataEgressEnriched
#event_simpleName=DataProtectionDataEncryption
#event_simpleName=DataProtectionArchiveAssessed
#event_simpleName=ZipFileWritten
```

Use `search-all` for broad discovery, `investigate_view` for endpoint telemetry, and `third-party` only after confirming a source exists. Endpoint connection records commonly lack byte counts.

## Analytic Sequence

Evaluate each lead in this order:

1. Resolve hostname, AID, user, process, parent, command line, and hash.
2. Resolve the executable to application inventory and expected business ownership.
3. Normalize destination IP, domain, URL, port, and protocol.
4. Measure host, user, process, and destination prevalence.
5. Assess first seen, recurrence, timing regularity, and fallback destinations.
6. Search exact indicators and preserve confidence and publication context.
7. Pivot ThreatGraph with a valid type and interpret empty results as no retained sightings.
8. Correlate archive, encryption, DLP, and event-level egress.
9. Link Alerts v2 and case metadata.

Mark each relationship observed, inferred, or unavailable.

## ThreatGraph Types

Use these exact ran-on types:

| Indicator | ThreatGraph type |
|---|---|
| Domain | `domain` |
| IPv4 address | `ipv4` |
| IPv6 address | `ipv6` |
| MD5 | `md5` |
| SHA-1 | `sha1` |
| SHA-256 | `sha256` |

Do not pass Intelligence type `ip_address` directly. A 404 or normalized empty result means no retained vertex or sightings.

## Suspicion Factors

Increase suspicion only when multiple factors align:

- rare or new destination with unusual process context
- regular low-variation connection timing
- long or high-volume DNS labels unexplained by common cloud telemetry
- destination port inconsistent with process role
- archive or encryption immediately before egress
- measurable transfer to public webmail, cloud storage, or file-transfer service
- DLP `not_covered` or allowed sensitive-content transfer
- alert, malicious intelligence, or graph context supporting the same sequence

## Benign Controls

Test these before escalation:

- approved VPN, secure web gateway, proxy, CDN, update, and telemetry software
- sanctioned cloud storage and collaboration platforms
- RMM and support tools such as enterprise remote-control agents
- legal, eDiscovery, editorial, media-production, backup, and removable-media workflows
- browser, developer package manager, compiler, and build activity
- shared NAT, split tunnel, roaming endpoint, and internal resolver behavior

Use application vendor/version, executable path, hash prevalence, destination ownership, business owner, device encryption, and change window. Tune narrowly by signed product, exact path, hash, or expected destination rather than suppressing a process name globally.

## CAO Query Handling

- Treat phrase search as discovery only; it can return prefix-noisy content.
- Retrieve by exact content ID or full name before execution.
- Preserve full multiline CQL and the intended query language.
- Record query IDs and zero results.
- Do not infer broad absence from a current-IOC query with zero matches.

## Report Redaction

Do not include:

- raw URL query strings or upload account identifiers
- tokens, keys, passwords, cookies, or command-line secrets
- personal external email addresses
- sensitive archive or document filenames
- unrelated personal data observed in DLP payload metadata

Use descriptions such as `encrypted archive`, `desktop ZIP`, or `legal/eDiscovery collection archive` while preserving bytes, timestamps, host, AID, policy action, and Falcon alert ID.

## Validation Checklist

- Use one UTC activity window across searches.
- Inspect all MCP content blocks.
- Complete explicit Alerts v2 pagination and deduplicate IDs.
- Record repository and event-source coverage.
- Resolve hosts, processes, and application identity.
- Separate connection from transfer evidence.
- Separate anomaly from rule-based DLP volumes.
- Preserve blocked, allowed, not-covered, and null actions.
- Map ThreatGraph types correctly and list edge types before pivots.
- Record intelligence no-match as unknown.
- Record query caps, zero results, denied scopes, and unavailable telemetry.
- Redact sensitive file, URL, account, and secret content.
