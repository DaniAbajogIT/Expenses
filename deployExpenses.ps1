param(
    [string]$CommitMessage = "Deploy Expenses update"
)

$errorActionPreference = "Stop"
$expensesPath = Split-Path -Parent $MyInvocation.MyCommand.Path
$git = "C:\Program Files\Git\cmd\git.exe"
$python = Join-Path $env:LOCALAPPDATA "Expenses\venv\Scripts\python.exe"
$pagesUrl = "https://daniabajogit.github.io/Expenses"

function InvokeCheckedCommand {
    param(
        [string]$FilePath,
        [string[]]$Arguments
    )
    & $FilePath @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Command failed: $FilePath $($Arguments -join ' ')"
    }
}

if (-not (Test-Path -LiteralPath $git)) {
    throw "Git is not installed at $git"
}
if (-not (Test-Path -LiteralPath $python)) {
    throw "Expenses build environment was not found at $python"
}

Push-Location $expensesPath
try {
    $applicationPaths = @(
        (Join-Path $expensesPath "bin\Expenses.exe"),
        (Join-Path $expensesPath "Expenses.exe"))
    $running = Get-CimInstance Win32_Process |
        Where-Object {
            $_.ExecutablePath -in $applicationPaths
        }
    if ($running) {
        throw "Close Expenses.exe before deploying. Running PID(s): $($running.ProcessId -join ', ')"
    }

    InvokeCheckedCommand $git @(
        "fetch", "origin", "master")
    & $git merge-base --is-ancestor origin/master HEAD
    if ($LASTEXITCODE -ne 0) {
        throw "The local branch is behind origin/master. Merge or rebase it before deploying."
    }

    Write-Host "Building optimized Windows executable..."
    & (Join-Path $expensesPath "buildWindows.ps1")
    if (-not $?) {
        throw "The Windows executable build failed."
    }

    Write-Host "Building the browser/mobile package..."
    InvokeCheckedCommand $python @(
        (Join-Path $expensesPath "buildWeb.py"))

    Write-Host "Running the focused web regression..."
    InvokeCheckedCommand $python @(
        "-m", "unittest",
        "tests.testWeb.TestExpensesWeb.testDashboardReadsDesktopDatabase")

    $protectedFiles = & $git ls-files `
        "*.sqlite" "*.sqlite3" "*.db" "*.exe" `
        "client.json" "token.json"
    if ($protectedFiles) {
        throw "Protected data is tracked: $($protectedFiles -join ', ')"
    }

    $stamp = (Get-Date).ToUniversalTime().ToString("yyyyMMddHHmmss")
    $version = [ordered]@{
        release = $stamp
        commit = (& $git rev-parse --short=12 HEAD).Trim()
        builtAt = (Get-Date).ToUniversalTime().ToString("o")
    }
    $version | ConvertTo-Json |
        Set-Content -LiteralPath (
            Join-Path $expensesPath "web\static\version.json") `
        -Encoding utf8

    InvokeCheckedCommand $git @("add", "-A")
    & $git diff --cached --quiet
    if ($LASTEXITCODE -eq 0) {
        throw "No release changes were staged."
    }

    InvokeCheckedCommand $git @(
        "commit", "-m", $CommitMessage,
        "-m",
        "Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>")
    $releasedCommit = (& $git rev-parse --short=12 HEAD).Trim()
    InvokeCheckedCommand $git @(
        "push", "origin", "master")

    Write-Host "Waiting for GitHub Pages release $stamp..."
    $published = $false
    for ($attempt = 1; $attempt -le 180; $attempt++) {
        try {
            $content = (Invoke-WebRequest -UseBasicParsing `
                "$pagesUrl/version.json?release=$stamp-$attempt").Content
            $deployed = $content.TrimStart([char]0xFEFF) |
                ConvertFrom-Json
            if ([string]$deployed.release -eq $stamp) {
                $published = $true
                break
            }
        } catch {
        }
        Start-Sleep -Seconds 5
    }
    if (-not $published) {
        throw "The commit was pushed, but GitHub Pages did not publish release $stamp."
    }

    $executable = Get-Item (
        Join-Path $expensesPath "bin\Expenses.exe")
    Write-Host "Deployment complete."
    Write-Host "Commit: $releasedCommit"
    Write-Host "Windows: $($executable.FullName)"
    Write-Host "Web: $pagesUrl/"
    Write-Host "Web package: $(Join-Path $expensesPath 'bin\ExpensesWeb.zip')"
} finally {
    Pop-Location
}
