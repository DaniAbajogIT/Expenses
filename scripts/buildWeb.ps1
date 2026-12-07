$errorActionPreference = "Stop"
$expensesPath = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$python = Join-Path $env:LOCALAPPDATA "Expenses\venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) {
    $python = "py"
}
Push-Location $expensesPath
try {
    & $python (Join-Path $expensesPath "scripts\buildWeb.py")
} finally {
    Pop-Location
}
