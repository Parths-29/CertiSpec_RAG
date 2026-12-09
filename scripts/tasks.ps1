param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("install", "lint", "test", "api", "openapi", "download-rules")]
    [string]$Task,
    [int]$Year = 2026,
    [string]$Version = "1.0"
)

$ErrorActionPreference = "Stop"
switch ($Task) {
    "install" { python -m pip install -e ".[dev]" }
    "lint" { ruff check . }
    "test" { pytest }
    "api" { uvicorn api.app:app --reload }
    "openapi" { python scripts/export_openapi.py }
    "download-rules" { python scripts/download_rules.py --year $Year --version $Version }
}
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
