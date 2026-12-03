param(
    [int]$Port = 8080,
    [int]$AiPort = 8765,
    [string]$DataHome = '',
    [string]$DatabaseConfig = '',
    [ValidateRange(1,600)][int]$StartupTimeout = 180,
    [switch]$WithoutAI,
    [switch]$NoBrowser,
    [switch]$PrepareIfNeeded
)
$projectRoot = Split-Path -Parent $PSScriptRoot
if ($PrepareIfNeeded -and $PSBoundParameters.Count -eq 1 -and -not $env:LOSTFOUND_DB_CONFIG -and -not $env:LOSTFOUND_DB_USERNAME) {
    $required = @('.venv/Scripts/python.exe', 'target/lost-found-1.0.0.jar', 'target/dependency', 'data/database.json')
    if (@($required | Where-Object { -not (Test-Path -LiteralPath (Join-Path $projectRoot $_)) }).Count -gt 0) {
        & (Join-Path $PSScriptRoot 'deploy.ps1') -Start -SkipTests
        exit $LASTEXITCODE
    }
}
if (-not $DataHome) { $DataHome = $projectRoot }
& (Join-Path $PSScriptRoot 'service_runtime.ps1') -AppDirectory $projectRoot -DataHome $DataHome -DatabaseConfig $DatabaseConfig -Port $Port -AiPort $AiPort -StartupTimeout $StartupTimeout -WithoutAI:$WithoutAI -NoBrowser:$NoBrowser
exit $LASTEXITCODE
