$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$DistDir = Join-Path $ProjectRoot "dist"
$BundleDir = Join-Path $DistDir "NowsheraSeedsERP"
$ZipPath = Join-Path $DistDir "NowsheraSeedsERP.zip"
$SetupExe = Join-Path $DistDir "NowsheraSeedsERPSetup.exe"
$IconIco = Join-Path $ProjectRoot "static\icon.ico"
$IconPng = Join-Path $ProjectRoot "static\icon.png"
$Csc = "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"

if (-not (Test-Path (Join-Path $BundleDir "NowsheraSeedsERP.exe"))) {
    Write-Host "Building PyInstaller bundle..."
    Push-Location $ProjectRoot
    python -m PyInstaller --noconfirm --clean (Join-Path $PSScriptRoot "NowsheraSeedsERP.spec")
    Pop-Location
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller build failed."
    }
}

Write-Host "Creating archive NowsheraSeedsERP.zip..."
if (Test-Path $ZipPath) {
    Remove-Item $ZipPath -Force
}
Add-Type -AssemblyName System.IO.Compression.FileSystem
[System.IO.Compression.ZipFile]::CreateFromDirectory($BundleDir, $ZipPath, [System.IO.Compression.CompressionLevel]::Optimal, $false)

Write-Host "Compiling standalone installer NowsheraSeedsERPSetup.exe..."
& $Csc /nologo /optimize+ /target:winexe `
    /r:System.IO.Compression.dll `
    /r:System.IO.Compression.FileSystem.dll `
    "/win32icon:$IconIco" `
    "/resource:$ZipPath,NowsheraSeedsERP.zip" `
    "/resource:$IconIco,icon.ico" `
    "/resource:$IconPng,icon.png" `
    "/out:$SetupExe" `
    (Join-Path $PSScriptRoot "OfflineInstaller.cs")

if ($LASTEXITCODE -ne 0) {
    throw "Failed to compile OfflineInstaller.cs"
}

Write-Host "Offline Setup build complete:"
Get-Item $SetupExe | Select-Object Name, Length, FullName
