# Windows RTR Collection

Use these patterns for targeted read-only endpoint diagnostics. Replace dates and IDs with task-specific values. Keep `runscript -Raw` commands short; split health, application events, and system events into separate commands when Falcon rejects a long command.

## RTR sequence

1. Initialize an RTR session for one exact AID.
2. Execute a read-only or admin `runscript` command against the session.
3. Capture the returned cloud request ID.
4. Poll the matching status tool until `complete:true`.
5. Inspect both `stdout` and `stderr`.
6. Delete the session when collection and validation are finished.

Always pass the Flight Control `member_cid` when the host belongs to a child tenant.

## Current health and top memory consumers

Run through the RTR admin-command tool with `base_command=runscript`:

```powershell
runscript -Raw="$os=Get-CimInstance Win32_OperatingSystem;[pscustomobject]@{LastBoot=$os.LastBootUpTime;TotalRAMGB=[math]::Round($os.TotalVisibleMemorySize/1MB,1);FreeRAMGB=[math]::Round($os.FreePhysicalMemory/1MB,1)}|ConvertTo-Json -Compress;Get-CimInstance Win32_LogicalDisk|Where-Object DeviceID -eq 'C:'|ForEach-Object{[pscustomobject]@{Disk=$_.DeviceID;SizeGB=[math]::Round($_.Size/1GB,1);FreeGB=[math]::Round($_.FreeSpace/1GB,1);FreePct=[math]::Round(100*$_.FreeSpace/$_.Size,1)}}|ConvertTo-Json -Compress;Get-Process|Sort-Object WS -Descending|Select-Object -First 15 Name,Id,@{N='MemMB';E={[math]::Round($_.WS/1MB,1)}},CPU,Handles|ConvertTo-Csv -NoTypeInformation"
```

Interpret CPU as cumulative process CPU time, not instantaneous utilization. High handle counts can justify application-specific follow-up but do not prove a leak by themselves.

## Application events

Set `$since` to the local complaint-start date on the endpoint:

```powershell
runscript -Raw="$since=[datetime]'YYYY-MM-DD';Get-WinEvent -FilterHashtable @{LogName='Application';StartTime=$since;Level=1,2,3} -ErrorAction SilentlyContinue|Where-Object{$_.ProviderName -match 'Application Hang|Application Error|Windows Error Reporting|Office|Outlook|Teams' -or $_.Message -match 'OUTLOOK.EXE|ms-teams.exe|Teams.exe|OneDrive.exe'}|Select-Object -First 30 @{N='Time';E={$_.TimeCreated.ToString('s')}},ProviderName,Id,LevelDisplayName,@{N='Message';E={$m=$_.Message -replace '[\r\n]+',' ';if($m.Length -gt 500){$m.Substring(0,500)}else{$m}}}|ConvertTo-Csv -NoTypeInformation"
```

Adapt the provider and message patterns to the named applications. Relevant providers commonly include:

- `Application Hang`
- `Application Error`
- `Windows Error Reporting`
- `Outlook`
- `Microsoft Office 16 Alerts`

## System fault events

```powershell
runscript -Raw="$since=[datetime]'YYYY-MM-DD';Get-WinEvent -FilterHashtable @{LogName='System';StartTime=$since;Level=1,2,3} -ErrorAction SilentlyContinue|Where-Object{$_.ProviderName -match 'disk|stornvme|storahci|Ntfs|volmgr|FilterManager|WHEA|Resource-Exhaustion|Kernel-Power'}|Select-Object -First 40 @{N='Time';E={$_.TimeCreated.ToString('s')}},ProviderName,Id,LevelDisplayName,@{N='Message';E={$m=$_.Message -replace '[\r\n]+',' ';if($m.Length -gt 500){$m.Substring(0,500)}else{$m}}}|ConvertTo-Csv -NoTypeInformation"
```

High-value providers include:

- `Disk`, `stornvme`, `storahci`, `Ntfs`, and `volmgr` for storage faults
- `FilterManager` for filesystem filter issues
- `WHEA-Logger` for hardware errors
- `Microsoft-Windows-Resource-Exhaustion-Detector` for memory pressure
- `Microsoft-Windows-Kernel-Power` for thermal, power, and unexpected shutdown events

## Built-in fallbacks

Use these when PowerShell is unavailable or unnecessary:

- `mount` for volume capacity
- `ps` for process inventory
- `eventlog view Application <count> <source>` for a narrow provider
- `eventlog view System <count> <source>` for a narrow provider

If a broad built-in event-log command remains incomplete, do not repeatedly queue duplicates. Switch to the targeted PowerShell patterns and retain the incomplete request ID in notes.

## Evidence rules

- Convert endpoint local timestamps to the user's timezone before comparing events.
- Count repeated event IDs and list the first/last occurrence.
- State when no matching disk, filesystem, or resource-exhaustion events were returned.
- Treat an Outlook indexing warning as application evidence, not proof of a Falcon cause.
- Treat repeated thermal-critical events as a hardware/OS fault condition requiring desktop support.
