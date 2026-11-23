<#
.SYNOPSIS
    Sign Glance binaries with Microsoft Authenticode / SignTool.

.DESCRIPTION
    Signs Glance.exe and GlanceSetup-1.0.0.exe with an EV or standard code signing certificate
    and timestamps using RFC 3161 compliant timestamp authorities.
#>

param(
    [string]$CertFile = "",          # Path to .pfx certificate file (or use cert store)
    [string]$CertPassword = "",      # Password for the .pfx certificate
    [string]$TimestampUrl = "http://timestamp.digicert.com"
)

$RootDir = Split-Path -Parent $PSScriptRoot
$ExePath = Join-Path $RootDir "dist\Glance\Glance.exe"
$InstallerPattern = Join-Path $RootDir "dist-installer\GlanceSetup-*.exe"

$SignTool = & {
    $paths = @(
        "${env:ProgramFiles(x86)}\Windows Kits\10\bin\*\x64\signtool.exe",
        "${env:ProgramFiles}\Windows Kits\10\bin\*\x64\signtool.exe"
    )
    (Get-Item $paths -ErrorAction SilentlyContinue | Select-Object -Last 1).FullName
}

if (-not $SignTool) {
    Write-Warning "signtool.exe not found in Windows Kits. Please install the Windows SDK."
    exit 1
}

Write-Host "Using SignTool: $SignTool"

function Sign-File([string]$TargetFile) {
    if (-not (Test-Path $TargetFile)) {
        Write-Warning "File not found: $TargetFile"
        return
    }

    Write-Host "Signing: $TargetFile"
    if ($CertFile) {
        & $SignTool sign /f $CertFile /p $CertPassword /fd SHA256 /tr $TimestampUrl /td SHA256 $TargetFile
    } else {
        # Auto-select from Windows Certificate Store (Current User / Local Machine)
        & $SignTool sign /a /fd SHA256 /tr $TimestampUrl /td SHA256 $TargetFile
    }

    if ($LASTEXITCODE -eq 0) {
        Write-Host "Successfully signed and timestamped: $TargetFile" -ForegroundColor Green
    } else {
        Write-Error "Failed to sign $TargetFile"
    }
}

if (Test-Path $ExePath) {
    Sign-File $ExePath
}

Get-ChildItem -Path $InstallerPattern -ErrorAction SilentlyContinue | ForEach-Object {
    Sign-File $_.FullName
}
