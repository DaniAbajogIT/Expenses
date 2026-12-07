$errorActionPreference = "Stop"
$expensesPath = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$python = Join-Path $env:LOCALAPPDATA "Expenses\venv\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $python)) {
    throw "Expenses Python environment not found: $python"
}
New-Item -ItemType Directory -Path (Join-Path $expensesPath "bin") -Force | Out-Null
& $python -m pip install `
    --quiet --disable-pip-version-check `
    -r (Join-Path $expensesPath "config\requirements.txt")
if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed." }

Push-Location $expensesPath
try {
    & $python -m PyInstaller `
        --noconfirm --clean `
        --distpath (Join-Path $expensesPath "bin") `
        --workpath (Join-Path $expensesPath "build") `
        (Join-Path $expensesPath "scripts\Expenses.spec")
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed with exit code $LASTEXITCODE." }
} finally {
    Pop-Location
}

$executable = Join-Path $expensesPath "bin\Expenses.exe"
if (-not (Test-Path -LiteralPath $executable)) { throw "Build did not create $executable" }
Remove-Item -LiteralPath (Join-Path $expensesPath "build") -Recurse -Force -ErrorAction SilentlyContinue
Write-Host "Created $executable"
