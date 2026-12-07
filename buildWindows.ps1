$errorActionPreference = "Stop"
$expensesPath = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $env:LOCALAPPDATA "Expenses\venv\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $python)) {
    throw "Expenses Python environment not found: $python"
}
& $python -m pip install `
    --quiet --disable-pip-version-check `
    -r (Join-Path $expensesPath "requirements.txt")

Push-Location $expensesPath
try {
    & $python -m PyInstaller `
        --noconfirm --clean `
        --distpath $expensesPath `
        --workpath (Join-Path $expensesPath "build") `
        Expenses.spec
} finally {
    Pop-Location
}

$executable = Join-Path $expensesPath "Expenses.exe"
if (-not (Test-Path -LiteralPath $executable)) { throw "Build did not create $executable" }
Remove-Item -LiteralPath (Join-Path $expensesPath "build") -Recurse -Force -ErrorAction SilentlyContinue
Write-Host "Created $executable"
