# Sends a Ruby file to the running SketchUp (Claude Bridge) and prints the result JSON.
# Usage: powershell -File send.ps1 -Path code.rb [-Timeout 60]
param(
  [Parameter(Mandatory = $true)][string]$Path,
  [int]$Timeout = 60
)
$root = 'C:\Users\Public\sketchup-bridge'
$alive = Join-Path $root 'outbox\_alive.json'
if (-not (Test-Path $alive) -or ((Get-Date) - (Get-Item $alive).LastWriteTime).TotalSeconds -gt 10) {
  Write-Output '{"ok":false,"error":"SketchUp bridge not responding (SketchUp closed or bridge off)"}'
  exit 2
}
$id = 'cmd_' + (Get-Date -Format 'yyyyMMdd_HHmmss_fff')
$tmp = Join-Path $root "inbox\$id.tmp"
Copy-Item -LiteralPath $Path -Destination $tmp
Rename-Item -LiteralPath $tmp -NewName "$id.rb"
$out = Join-Path $root "outbox\$id.json"
$sw = [Diagnostics.Stopwatch]::StartNew()
while (-not (Test-Path $out)) {
  if ($sw.Elapsed.TotalSeconds -gt $Timeout) {
    $run = Join-Path $root 'outbox\_running.json'
    $state = 'lost (no result, not running)'
    if (Test-Path (Join-Path $root "inbox\$id.rb")) { $state = 'not picked up yet (SketchUp busy)' }
    elseif ((Test-Path $run) -and ((Get-Content -LiteralPath $run -Raw) -match $id)) { $state = 'still running in SketchUp; result will appear in outbox' }
    Write-Output "{""ok"":false,""error"":""timeout waiting for $id"",""state"":""$state""}"
    exit 1
  }
  Start-Sleep -Milliseconds 150
}
Get-Content -LiteralPath $out -Raw -Encoding UTF8
