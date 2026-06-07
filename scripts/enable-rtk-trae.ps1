<#
.SYNOPSIS
    Enable RTK compression proxy in PowerShell for Trae terminal
.DESCRIPTION
    Creates proxy functions so git/cargo/pytest/npm commands
    automatically pass through RTK compression.
    Use raw- prefix (e.g. raw-git status) to bypass RTK.
.EXAMPLE
    .\enable-rtk-trae.ps1
#>

$rtkPath = "C:\Users\1\.cargo\bin\rtk.exe"
$profilePath = $PROFILE.CurrentUserAllHosts
$installDate = Get-Date -Format 'yyyy-MM-dd HH:mm'

# PowerShell profile content to inject
$profileContent = @"

# === RTK proxy functions (installed $installDate) ===
# Commands below auto-compress via RTK before output.
# Use raw- prefix to bypass (e.g. raw-git status).

function rtk-proxy-git {
    param([Parameter(ValueFromRemainingArguments)]`$args)
    & "$rtkPath" git `$args
}
function raw-git {
    param([Parameter(ValueFromRemainingArguments)]`$args)
    & git `$args
}
Set-Alias -Name git -Value rtk-proxy-git -Scope Global -Option AllScope

function rtk-proxy-cargo {
    param([Parameter(ValueFromRemainingArguments)]`$args)
    & "$rtkPath" cargo `$args
}
function raw-cargo {
    param([Parameter(ValueFromRemainingArguments)]`$args)
    & cargo `$args
}
Set-Alias -Name cargo -Value rtk-proxy-cargo -Scope Global -Option AllScope

function rtk-proxy-pytest {
    param([Parameter(ValueFromRemainingArguments)]`$args)
    & "$rtkPath" pytest `$args
}
function raw-pytest {
    param([Parameter(ValueFromRemainingArguments)]`$args)
    & pytest `$args
}
Set-Alias -Name pytest -Value rtk-proxy-pytest -Scope Global -Option AllScope

function rtk-proxy-npm {
    param([Parameter(ValueFromRemainingArguments)]`$args)
    & "$rtkPath" npm `$args
}
function raw-npm {
    param([Parameter(ValueFromRemainingArguments)]`$args)
    & npm `$args
}
Set-Alias -Name npm -Value rtk-proxy-npm -Scope Global -Option AllScope

# === RTK proxy end ===

"@

# Inject into current session
Write-Host "Injecting RTK proxy functions..." -ForegroundColor Cyan
try {
    Invoke-Expression $profileContent
    Write-Host "  [OK] git -> rtk git  (raw-git for original)" -ForegroundColor Green
    Write-Host "  [OK] cargo -> rtk cargo" -ForegroundColor Green
    Write-Host "  [OK] pytest -> rtk pytest" -ForegroundColor Green
    Write-Host "  [OK] npm -> rtk npm" -ForegroundColor Green
} catch {
    Write-Host "  [FAIL] injection error: $_" -ForegroundColor Red
}

# Write to PowerShell profile
$profileDir = Split-Path $profilePath -Parent
if (-not (Test-Path $profileDir)) {
    New-Item -ItemType Directory -Path $profileDir -Force | Out-Null
}

$existingContent = ""
if (Test-Path $profilePath) {
    $existingContent = Get-Content $profilePath -Raw
}

if ($existingContent -match "# === RTK proxy functions") {
    Write-Host "[SKIP] RTK proxy already in profile" -ForegroundColor Yellow
} else {
    $separator = if ($existingContent -and -not $existingContent.EndsWith("`n")) { "`n" } else { "" }
    Add-Content -Path $profilePath -Value "$separator$profileContent" -NoNewline
    Write-Host "[OK] Written to profile: $profilePath" -ForegroundColor Green
}

Write-Host ""
Write-Host "=== Done ===" -ForegroundColor Green
Write-Host "Usage in Trae terminal:"
Write-Host "  git status          -> auto-compressed via RTK"
Write-Host "  raw-git status      -> original output (bypass RTK)"
Write-Host "  rtk gain            -> view token savings stats"
Write-Host ""
Write-Host "Restart Trae for persistent effect. Current session is active." -ForegroundColor Cyan
