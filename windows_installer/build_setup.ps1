$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$DistDir = Join-Path $ProjectRoot "dist"
$IconIco = Join-Path $ProjectRoot "static\icon.ico"
$IconPng = Join-Path $ProjectRoot "static\icon.png"
$Csc = "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"

if (-not (Test-Path $Csc)) {
    throw "C# compiler not found at $Csc"
}

if (-not (Test-Path $DistDir)) {
    New-Item -ItemType Directory -Path $DistDir | Out-Null
}

$LauncherExe = Join-Path $DistDir "NowsheraSeedsPortal.exe"
$SetupExe = Join-Path $DistDir "NowsheraSeedsPortalSetup.exe"

Write-Host "Building NowsheraSeedsPortal.exe..."
& $Csc /nologo /optimize+ /target:winexe `
    "/win32icon:$IconIco" `
    "/out:$LauncherExe" `
    (Join-Path $PSScriptRoot "Launcher.cs")

if ($LASTEXITCODE -ne 0) {
    throw "Failed to compile Launcher.cs"
}

Write-Host "Building standalone installer NowsheraSeedsPortalSetup.exe..."
& $Csc /nologo /optimize+ /target:winexe `
    "/win32icon:$IconIco" `
    "/resource:$LauncherExe,NowsheraSeedsPortal.exe" `
    "/resource:$IconIco,icon.ico" `
    "/resource:$IconPng,icon.png" `
    "/out:$SetupExe" `
    (Join-Path $PSScriptRoot "Installer.cs")

if ($LASTEXITCODE -ne 0) {
    throw "Failed to compile Installer.cs"
}

Write-Host "Build complete:"
Get-Item $LauncherExe, $SetupExe | Select-Object Name, Length, FullName
