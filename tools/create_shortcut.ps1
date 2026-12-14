# Create or refresh the ok-spa shortcuts (Desktop + Start Menu).
# The shortcut runs the Qt desktop UI with the base Python runtime's pythonw.exe
# (from .venv\pyvenv.cfg) through tools\run_ok_spa.pyw, so no console window is
# shown, the working directory is always the repo root, and the app does not
# inherit the workspace's Low integrity label (which breaks WGC and real input).
#
# Usage:
#   powershell -NoProfile -ExecutionPolicy Bypass -File tools\create_shortcut.ps1
#   powershell -NoProfile -ExecutionPolicy Bypass -File tools\create_shortcut.ps1 -DesktopOnly

param(
    [string]$Name = 'ok-spa',
    [switch]$DesktopOnly
)

$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $PSScriptRoot
$pyvenvCfg = Join-Path $root '.venv\pyvenv.cfg'
if (-not (Test-Path -LiteralPath $pyvenvCfg)) {
    throw "Required file not found: $pyvenvCfg"
}
$baseHome = (Get-Content -LiteralPath $pyvenvCfg | Where-Object { $_ -match '^home\s*=' } | Select-Object -First 1)
if (-not $baseHome) {
    throw "No 'home' entry found in $pyvenvCfg"
}
$baseHome = ($baseHome -replace '^home\s*=\s*', '').Trim()
$pythonw = Join-Path $baseHome 'pythonw.exe'
$launcher = Join-Path $root 'tools\run_ok_spa.pyw'
$main = Join-Path $root 'main.py'
$icon = Join-Path $root 'icons\icon.ico'

foreach ($required in @($pythonw, $launcher, $main, $icon)) {
    if (-not (Test-Path -LiteralPath $required)) {
        throw "Required file not found: $required"
    }
}

# Keep the shortcut icon outside the workspace. A DSH sandboxed session labels
# its workspace (and everything inherited inside it) as Low integrity, and the
# Explorer shortcut icon handler then falls back to the generic white-page icon.
$iconDir = Join-Path $env:LOCALAPPDATA 'ok-spa'
$iconDest = Join-Path $iconDir 'icon.ico'
New-Item -ItemType Directory -Path $iconDir -Force | Out-Null
Copy-Item -LiteralPath $icon -Destination $iconDest -Force
& icacls.exe $iconDest /setintegritylevel Medium | Out-Null
if ($LASTEXITCODE -ne 0) {
    throw "Failed to set the icon integrity level: $iconDest"
}

$directories = @([Environment]::GetFolderPath('Desktop'))
if (-not $DesktopOnly) {
    $directories += Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs'
}

$shell = New-Object -ComObject WScript.Shell
foreach ($dir in $directories) {
    if (-not (Test-Path -LiteralPath $dir)) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
    }
    $lnk = Join-Path $dir ($Name + '.lnk')
    $shortcut = $shell.CreateShortcut($lnk)
    $shortcut.TargetPath = $pythonw
    $shortcut.Arguments = '"' + $launcher + '"'
    $shortcut.WorkingDirectory = $root
    $shortcut.IconLocation = $iconDest + ',0'
    $shortcut.Description = 'ok-spa (Silver Palace assistant)'
    $shortcut.WindowStyle = 1
    $shortcut.Save()
    Write-Output ('Created: ' + $lnk)
}
