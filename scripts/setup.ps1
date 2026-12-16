<#
.SYNOPSIS  RePort Engine setup for Windows: Python venv + pinned tools (tools.lock.json) + Claude Code config.
.EXAMPLE   scripts\setup.ps1                       # required tools only
.EXAMPLE   scripts\setup.ps1 -Optional             # + Blender, clang, Node, REA, JDK, Ghidra, upstream refs
.EXAMPLE   scripts\setup.ps1 -Tools blender,rea -ToolsDir D:\report-tools
Never changes the global PATH or system settings. Downloads only pinned URLs and checks sha256.
#>
param([string[]]$Tools = @(), [switch]$Optional, [string]$ToolsDir = "", [switch]$NoVenv, [switch]$Force)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

function Find-Python {
  foreach ($c in @(@("py", "-3"), @("python"), @("python3"))) {
    $exe = Get-Command $c[0] -ErrorAction SilentlyContinue
    if ($exe) {
      $v = & $c[0] $c[1..9] -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
      if ($v -and [version]$v -ge [version]"3.11") { return ,$c }
    }
  }
  throw "Python >= 3.11 not found. Install it from https://www.python.org/downloads/ and re-run."
}

$py = Find-Python
Write-Host "Python: $($py -join ' ')"
if ($ToolsDir) {
  @{ tools_dir = $ToolsDir } | ConvertTo-Json | Set-Content -Encoding utf8 report.local.json
  Write-Host "Tools dir set in report.local.json: $ToolsDir"
}
if (-not $NoVenv) {
  if (-not (Test-Path .venv)) { & $py[0] $py[1..9] -m venv .venv }
  $py = @("$Root\.venv\Scripts\python.exe")
  & $py[0] -m pip install --disable-pip-version-check -q -e ".[assets]"
}
$args = @("-m", "report", "setup") + $Tools
if ($Optional) { $args += "--optional" }
if ($Force) { $args += "--force" }
& $py[0] $args
$setupOk = $LASTEXITCODE
& $py[0] scripts/gen_claude_config.py | Out-Null
& $py[0] scripts/doctor.py
if ($setupOk -ne 0) { Write-Warning "Some tools failed to install (see JSON above)."; exit 1 }
Write-Host "`nDone. Next: enable 'Studio as MCP server' in Roblox Studio, then: $($py[0]) -m report pipeline examples/platformer output/platformer"
