param(
    [int]$Port = 8080,
    [int]$AiPort = 8765,
    [string]$DataHome = '',
    [string]$DatabaseConfig = '',
    [ValidateRange(1,600)][int]$StartupTimeout = 180,
    [switch]$WithoutAI,
    [switch]$NoBrowser
)
$projectRoot = Split-Path -Parent $PSScriptRoot
if (-not $DataHome) { $DataHome = $projectRoot }
& (Join-Path $PSScriptRoot 'service_runtime.ps1') -AppDirectory $projectRoot -DataHome $DataHome -DatabaseConfig $DatabaseConfig -Port $Port -AiPort $AiPort -StartupTimeout $StartupTimeout -WithoutAI:$WithoutAI -NoBrowser:$NoBrowser
exit $LASTEXITCODE
