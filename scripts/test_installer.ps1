# Run on a clean Windows user profile. Never replace a user's installation.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$setup = Get-ChildItem -LiteralPath (Join-Path $root 'installer') -Filter 'BLEACHiXBRL-*-Setup.exe' |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not $setup) { throw 'No versioned setup found.' }
$key = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\BLEACHiXBRL'
$menu = Join-Path ([Environment]::GetFolderPath('Programs')) 'BLEACH iXBRL.lnk'
if ((Test-Path -LiteralPath $key) -or (Test-Path -LiteralPath $menu)) {
    throw 'Existing installation or Start shortcut. Use a clean test profile.'
}
$target = Join-Path ([IO.Path]::GetTempPath()) ("BLEACH QA " + [guid]::NewGuid().ToString('N'))
$exe = Join-Path $target 'BLEACHiXBRL.exe'
$uninstaller = Join-Path $target 'Uninstall.exe'
function Invoke-CheckedProcess([string]$File, [string]$Parameters) {
    $process = Start-Process -FilePath $File -ArgumentList $Parameters -WindowStyle Hidden -Wait -PassThru
    if ($process.ExitCode -ne 0) { throw "$File returned $($process.ExitCode)" }
}

$previousPath = $env:PATH
try {
    $env:PATH = "$env:SystemRoot\system32;$env:SystemRoot"
    Invoke-CheckedProcess $setup.FullName "/S /D=$target"
    if ((Get-ItemProperty -LiteralPath $key).InstallLocation -ne $target) { throw 'Wrong installation path.' }
    if (-not (Test-Path -LiteralPath $menu)) { throw 'Start shortcut missing.' }
    if ((Get-FileHash -LiteralPath $exe).Hash -ne (Get-FileHash -LiteralPath (Join-Path $root 'dist\windows\BLEACHiXBRL.exe')).Hash) {
        throw 'Installed binary differs from the build.'
    }
    Invoke-CheckedProcess $exe '--check-examples'
    Write-Output 'Installed EXE validated all eight examples with Arelle, with only Windows on PATH.'
    Invoke-CheckedProcess $setup.FullName "/S /D=$target"
    Invoke-CheckedProcess $exe '--self-test'
    Write-Output 'Reinstall and offline engine checks passed.'
} finally {
    if ((Test-Path -LiteralPath $uninstaller) -and (Test-Path -LiteralPath $key) -and
        ((Get-ItemProperty -LiteralPath $key).InstallLocation -eq $target)) {
        Invoke-CheckedProcess $uninstaller '/S'
    }
    $env:PATH = $previousPath
}
if ((Test-Path -LiteralPath $target) -or (Test-Path -LiteralPath $key) -or (Test-Path -LiteralPath $menu)) {
    throw 'Uninstall did not clean up the test installation.'
}
Write-Output 'Uninstall verified.'
