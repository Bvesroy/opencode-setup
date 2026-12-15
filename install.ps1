<#
.SYNOPSIS
  opencode-setup bootstrap for Windows (PowerShell 5.1+).
.DESCRIPTION
  irm https://raw.githubusercontent.com/Bvesroy/opencode-setup/main/install.ps1 | iex
  .\install.ps1 [-DryRun] [-SkipOpencode] [-Yes] [-ConfigDir PATH] [-AgentsDir PATH]

  If Node.js is available this delegates to bin/opencode-setup.js (the shared
  engine). Otherwise it falls back to a plain copy + token rewrite.
#>
param(
  [switch]$DryRun,
  [switch]$SkipOpencode,
  [switch]$Yes,
  [string]$ConfigDir,
  [string]$AgentsDir,
  [string]$OpenCodeHome,
  [string]$HomeDir
)
$ErrorActionPreference = 'Stop'

$Repo = 'Bvesroy/opencode-setup'
$Branch = if ($env:OPENCODE_SETUP_BRANCH) { $env:OPENCODE_SETUP_BRANCH } else { 'main' }
if (-not $HomeDir) { $HomeDir = $HOME }
if (-not $ConfigDir) { $ConfigDir = Join-Path $HomeDir '.config\opencode' }
if (-not $AgentsDir) { $AgentsDir = Join-Path $HomeDir '.agents' }
if (-not $OpenCodeHome) { $OpenCodeHome = Join-Path $HomeDir '.opencode' }

function Say($m) { Write-Host $m }
function Warn($m) { Write-Warning $m }

# --- locate payload: local checkout next to this script, else download zip
$Root = $null
$TempWork = $null
$scriptDir = if ($PSScriptRoot) { $PSScriptRoot } else { (Get-Location).Path }
if (Test-Path (Join-Path $scriptDir 'payload\config\opencode.jsonc')) {
  $Root = $scriptDir
} else {
  $TempWork = Join-Path $env:TEMP ("opencode-setup-" + [guid]::NewGuid().ToString('N'))
  New-Item -ItemType Directory -Path $TempWork | Out-Null
  $zip = Join-Path $TempWork 'repo.zip'
  Say "Downloading opencode-setup payload from github.com/$Repo ..."
  Invoke-WebRequest -Uri "https://codeload.github.com/$Repo/zip/refs/heads/$Branch" -OutFile $zip
  Expand-Archive -Path $zip -DestinationPath $TempWork
  $Root = (Get-ChildItem $TempWork -Directory | Where-Object { $_.Name -like 'opencode-setup-*' } | Select-Object -First 1).FullName
  if (-not $Root -or -not (Test-Path (Join-Path $Root 'payload\config\opencode.jsonc'))) {
    throw 'Payload download did not contain payload/config'
  }
}

# --- preferred path: shared Node engine
$node = Get-Command node -ErrorAction SilentlyContinue
$engine = Join-Path $Root 'bin\opencode-setup.js'
if ($node -and (Test-Path $engine)) {
  $nodeArgs = @($engine)
  if ($DryRun) { $nodeArgs += '--dry-run' }
  if ($SkipOpencode) { $nodeArgs += '--skip-opencode' }
  if ($Yes) { $nodeArgs += '--yes' }
  $nodeArgs += @('--config-dir', $ConfigDir, '--agents-dir', $AgentsDir, '--opencode-home', $OpenCodeHome, '--home', $HomeDir)
  & node @nodeArgs
  exit $LASTEXITCODE
}

# --- fallback: plain copy + token rewrite (no Node)
Say 'Node.js not found - using fallback copy installer.'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'

function Copy-Merge($srcRel, $dst, $label) {
  $src = Join-Path $Root $srcRel
  if (-not (Test-Path $src)) { return }
  Say "Installing $label -> $dst"
  if ($DryRun) { return }
  if ((Test-Path $dst) -and (Get-ChildItem $dst -Force | Select-Object -First 1)) {
    $backup = "$dst.setup-backup-$stamp"
    Copy-Item -Recurse -Force $dst $backup
    Say "  previous $label backed up to $backup"
  }
  New-Item -ItemType Directory -Path $dst -Force | Out-Null
  Copy-Item -Recurse -Force (Join-Path $src '*') $dst
}

Copy-Merge 'payload\config' $ConfigDir 'config'
Copy-Merge 'payload\agents-home' $AgentsDir 'agents home'
Copy-Merge 'payload\opencode-home' $OpenCodeHome 'opencode home'

if (-not $DryRun) {
  $reps = @{
    '__CONFIG_DIR__' = ($ConfigDir -replace '\\', '/')
    '__AGENTS_DIR__' = ($AgentsDir -replace '\\', '/')
    '__HOME__'       = ($HomeDir -replace '\\', '/')
  }
  $exts = @('*.json', '*.jsonc', '*.md', '*.mjs', '*.js', '*.ts', '*.tsx', '*.py', '*.sh', '*.toml', '*.txt')
  foreach ($base in @($ConfigDir, $AgentsDir, $OpenCodeHome)) {
    if (-not (Test-Path $base)) { continue }
    Get-ChildItem -Recurse -File -Include $exts -Path $base | ForEach-Object {
      $text = Get-Content -Raw -LiteralPath $_.FullName
      $orig = $text
      foreach ($k in $reps.Keys) { $text = $text.Replace($k, $reps[$k]) }
      if ($text -ne $orig) { Set-Content -LiteralPath $_.FullName -Value $text -NoNewline -Encoding UTF8 }
    }
  }
  # skill farm junctions (best effort; needs no admin for junctions via mklink /J)
  $farm = Join-Path $HomeDir 'skills'
  New-Item -ItemType Directory -Path $farm -Force | Out-Null
  foreach ($srcDir in @((Join-Path $AgentsDir 'skills'), (Join-Path $ConfigDir 'skills'))) {
    if (-not (Test-Path $srcDir)) { continue }
    Get-ChildItem -Directory $srcDir | ForEach-Object {
      $link = Join-Path $farm $_.Name
      if (-not (Test-Path $link)) {
        try { New-Item -ItemType Junction -Path $link -Target $_.FullName | Out-Null } catch { Warn "skill farm junction skipped for $($_.Name)" }
      }
    }
  }
  # blank env template
  $envExample = Join-Path $Root 'payload\config\.env.example'
  $envDest = Join-Path $ConfigDir '.env'
  if ((-not (Test-Path $envDest)) -and (Test-Path $envExample)) {
    Copy-Item $envExample $envDest
    Say "Wrote env template: $envDest (fill it, then export - see docs/ENV-VARS.md)"
  }
}

# --- OpenCode itself
if (-not $SkipOpencode) {
  $oc = Get-Command opencode -ErrorAction SilentlyContinue
  if (-not $oc) {
    Say 'Installing OpenCode v2 ...'
    if ($DryRun) {
      Say '  (dry run: skipped)'
    } elseif (Get-Command npm -ErrorAction SilentlyContinue) {
      & npm install -g '@opencode/cli'
    } else {
      $arch = if ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64') { 'arm64' } else { 'x64' }
      $url = "https://opencode.ai/update/api/latest/cli/opencode/opencode-windows-$arch.zip"
      $dest = Join-Path $env:LOCALAPPDATA 'Programs\opencode'
      New-Item -ItemType Directory -Path $dest -Force | Out-Null
      $zip = Join-Path $env:TEMP 'opencode-windows.zip'
      Invoke-WebRequest -Uri $url -OutFile $zip
      Expand-Archive -Force $zip $dest
      Warn "Add to PATH if opencode is not found: $dest"
    }
  } else {
    Say "opencode already installed: $(& opencode --version)"
  }
}
Say "Done. Next: fill $ConfigDir\.env, export the values, run: opencode auth login, then: opencode"
