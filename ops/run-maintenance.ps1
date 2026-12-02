param([switch]$CheckOnly)
$ErrorActionPreference = 'Stop'
$repoDir = Split-Path -Parent $PSScriptRoot
$logDir = Join-Path $repoDir '.maintenance-logs'
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$stamp = [DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss')
$statusFile = Join-Path $logDir 'latest.json'
$codexExe = Join-Path $env:APPDATA 'npm\codex.cmd'
$env:PYTHONIOENCODING = 'utf-8'
$env:GH_TOKEN = (& gh auth token -u watcharaponthod-code)
if ($LASTEXITCODE -ne 0 -or -not $env:GH_TOKEN) { throw 'Personal GitHub authentication is unavailable' }
if (-not (Test-Path -LiteralPath $codexExe)) { throw 'Codex CLI was not found' }
Set-Location -LiteralPath $repoDir
& $codexExe login status
if ($LASTEXITCODE -ne 0) { throw 'Codex login needs renewal' }
& gh api repos/watcharaponthod-code/lilbro-shorts --jq '.full_name'
if ($LASTEXITCODE -ne 0) { throw 'Repository access failed' }
if ($CheckOnly) {
    Write-Output 'Preflight passed: Codex login and personal GitHub repository access are available.'
    exit 0
}
$dirty = & git status --porcelain
if ($LASTEXITCODE -ne 0) { throw 'Cannot inspect the repository' }
if ($dirty) { throw 'Working copy contains edits; leaving them untouched. Retry after the active session commits.' }
$status = @{started_at=[DateTime]::UtcNow.ToString('o'); state='running'; log="$stamp.jsonl"}
$status | ConvertTo-Json | Set-Content -LiteralPath $statusFile -Encoding utf8
$prompt = @'
Perform the scheduled Paper Crane Tales maintenance authorized by the owner. Read MAINTENANCE.md and execute its runbook fully: inspect actual uploads and failures, refill the reviewed surreal retro-anime script queue to 12, validate, commit/push, and repair/verify this channel's pipeline when necessary. Preserve other work and other channels. Report in Thai with evidence and current queue count. Do not wait for confirmation for ordinary authorized fixes or uploads. Do not run parallel agents. Do not expose secrets. If authentication needs user intervention, record precisely what is blocked while completing independent work.
'@
try {
    $prompt | & $codexExe exec --cd $repoDir --sandbox danger-full-access -c 'approval_policy="never"' --json --output-last-message (Join-Path $logDir "$stamp-report.md") - 1> (Join-Path $logDir "$stamp.jsonl") 2> (Join-Path $logDir "$stamp-stderr.log")
    $resultCode = $LASTEXITCODE
    $status.state = if ($resultCode -eq 0) {'completed'} else {'failed'}
    $status.exit_code = $resultCode
    $status.finished_at = [DateTime]::UtcNow.ToString('o')
    $status.report = "$stamp-report.md"
    $status | ConvertTo-Json | Set-Content -LiteralPath $statusFile -Encoding utf8
    exit $resultCode
} catch {
    $status.state = 'failed'
    $status.error = $_.Exception.Message
    $status | ConvertTo-Json | Set-Content -LiteralPath $statusFile -Encoding utf8
    throw
}
