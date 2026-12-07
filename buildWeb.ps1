$errorActionPreference = "Stop"
$expensesPath = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $env:LOCALAPPDATA "Expenses\venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) {
    $python = "py"
}
Push-Location $expensesPath
try {
    & $python (Join-Path $expensesPath "buildWeb.py")
} finally {
    Pop-Location
}
