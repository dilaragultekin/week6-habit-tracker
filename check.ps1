# check.ps1 - run all guardrails locally (Windows / PowerShell)
# Usage: .\check.ps1
# Same three steps as .github/workflows/ci.yml; stops at the first failure.

Write-Host "`n=== Formatting check (black) ===" -ForegroundColor Cyan
black --check .
if ($LASTEXITCODE -ne 0) {
    Write-Host "FAILED: run 'black .' to auto-fix." -ForegroundColor Red
    exit 1
}

Write-Host "`n=== Lint (ruff) ===" -ForegroundColor Cyan
ruff check .
if ($LASTEXITCODE -ne 0) {
    Write-Host "FAILED: fix the issues above (many are auto-fixable with 'ruff check --fix .')." -ForegroundColor Red
    exit 1
}

Write-Host "`n=== Tests (pytest) ===" -ForegroundColor Cyan
pytest
if ($LASTEXITCODE -ne 0) {
    Write-Host "FAILED: fix the failing tests above." -ForegroundColor Red
    exit 1
}

Write-Host "`nAll checks passed!" -ForegroundColor Green
