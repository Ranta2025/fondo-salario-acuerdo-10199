# Checks on a real Windows that the packaged program can replace an installed one.
# Usage: pwsh packaging/test_update.ps1 dist/FondoSalario
param([Parameter(Mandatory)][string]$Package)
$ErrorActionPreference = "Stop"
$package = (Resolve-Path $Package).Path
$id = [Guid]::NewGuid().ToString("N").Substring(0, 8)
$root = Join-Path ([IO.Path]::GetTempPath()) "actualización de prueba $id"
$installed = Join-Path $root "Mis programas\FondoSalario"
$new = Join-Path $root "descargas\FondoSalario"
$env:FONDO_SALARIO_DATA_DIR = Join-Path $root "datos"
New-Item -ItemType Directory -Force (Split-Path $installed), (Split-Path $new) | Out-Null

function Reset-Folders {
    foreach ($folder in $installed, $new) {
        if (Test-Path $folder) { Remove-Item -Recurse -Force $folder }
        Copy-Item -Recurse $package $folder
    }
    Set-Content (Join-Path $installed "_internal\version-vieja.txt") "x"
    Set-Content (Join-Path $installed "mi informe.xlsx") "del usuario"
}

function Assert-Updated {
    if (Test-Path (Join-Path $installed "_internal\version-vieja.txt")) { throw "the old files are still there" }
    if ((Get-Content (Join-Path $installed "mi informe.xlsx")) -ne "del usuario") { throw "a user file changed" }
    $left = Get-ChildItem -Force $installed -Filter ".version-*"
    if ($left) { throw "the update left $($left.Name) behind" }
}

function Get-Mine([string]$folder = "") {
    # by the unique part of the path: the temporary folder may be written in its short form (RUNNER~1)
    Get-Process FondoSalario -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "*$id\$folder*" }
}

function Start-Old {
    $old = Start-Process (Join-Path $installed "FondoSalario.exe") -PassThru
    Start-Sleep 6
    if ($old.HasExited) { throw "the installed program did not stay open" }
    $old
}

function Start-Installer($old, [string]$extra) {
    # exactly what the program runs, with a folder that has spaces and accents
    Start-Process (Join-Path $new "FondoSalario.exe") -PassThru -WorkingDirectory $new `
        -ArgumentList "--apply-update `"$installed`" FondoSalario.exe $($old.Id) $extra"
}

try {
    Write-Host "1. Without windows, while the old program is still open"
    Reset-Folders
    $old = Start-Old
    $installer = Start-Installer $old "--quiet"
    Start-Sleep 3
    if ($installer.HasExited) { throw "the installer did not wait for the program to close" }
    $old.Kill()
    if (-not $installer.WaitForExit(90000)) { $installer.Kill(); throw "the installer did not finish" }
    if ($installer.ExitCode -ne 0) { throw "the installer failed with exit code $($installer.ExitCode)" }
    Assert-Updated
    $check = Start-Process (Join-Path $installed "FondoSalario.exe") -ArgumentList "--selftest" -PassThru
    if (-not $check.WaitForExit(90000)) { $check.Kill(); throw "the updated program did not finish its self-test" }
    if ($check.ExitCode -ne 0) { throw "the updated program failed its self-test" }

    Write-Host "2. As the user sees it: the program opens again by itself"
    Reset-Folders
    $old = Start-Old
    $installer = Start-Installer $old ""
    $old.Kill()
    if (-not $installer.WaitForExit(90000)) { $installer.Kill(); throw "the installer window did not finish" }
    Start-Sleep 6
    if (-not (Get-Mine "Mis programas")) { throw "the program did not open again" }
    Assert-Updated
    Write-Host "update OK"
}
finally {
    Get-Mine | Stop-Process -Force
    Start-Sleep 2
    Remove-Item -Recurse -Force $root -ErrorAction SilentlyContinue
}
