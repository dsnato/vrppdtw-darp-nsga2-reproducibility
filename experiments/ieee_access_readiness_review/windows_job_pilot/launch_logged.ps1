param(
    [Parameter(Mandatory = $true)][string]$Exe,
    [Parameter(Mandatory = $true)][string]$CommandLine,
    [Parameter(Mandatory = $true)][string]$Workspace,
    [Parameter(Mandatory = $true)][int]$TimeoutMs,
    [Parameter(Mandatory = $true)][string]$StdoutPath,
    [Parameter(Mandatory = $true)][string]$StderrPath,
    [string]$ReadyPath,
    [string]$ReadyToken,
    [int]$ReadyWaitMs = 15000
)
$ErrorActionPreference = 'Stop'
if ($ReadyPath -or $ReadyToken) {
    if (-not $ReadyPath -or -not $ReadyToken -or $ReadyWaitMs -le 0) { throw 'Invalid identity handshake' }
    $clock = [System.Diagnostics.Stopwatch]::StartNew()
    $confirmed = $false
    while ($clock.ElapsedMilliseconds -lt $ReadyWaitMs) {
        if (Test-Path -LiteralPath $ReadyPath -PathType Leaf) {
            try {
                $value = [System.IO.File]::ReadAllText($ReadyPath).Trim()
                if ($value -eq $ReadyToken) { $confirmed = $true; break }
            } catch [System.IO.IOException] { }
        }
        Start-Sleep -Milliseconds 50
    }
    if (-not $confirmed) { throw 'Identity handshake not confirmed; scientific process not started' }
}
$source = Join-Path $Workspace 'experiments/ieee_access_readiness_review/windows_job_pilot/JobPilot.cs'
Add-Type -Path $source
[JobPilot]::RunToFiles($Exe, $CommandLine, $Workspace, $TimeoutMs, $StdoutPath, $StderrPath)
