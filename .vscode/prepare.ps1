# Runs before every "Run RunAI" launch in VS Code. Fast when nothing changed.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root 'backend'
$frontend = Join-Path $root 'frontend'

# 1. Python virtual environment + dependencies (reinstalled only when requirements change)
$py = Join-Path $backend '.venv\Scripts\python.exe'
if (-not (Test-Path $py)) {
    Write-Host '=== Creating Python virtual environment ==='
    python -m venv (Join-Path $backend '.venv')
}
$reqs = Get-ChildItem $backend -Filter 'requirements*.txt' | Sort-Object Name
$hash = ($reqs | ForEach-Object { (Get-FileHash $_.FullName).Hash }) -join ''
$stamp = Join-Path $backend '.venv\.requirements-hash'
if (-not (Test-Path $stamp) -or (Get-Content $stamp -Raw).Trim() -ne $hash) {
    Write-Host '=== Installing Python packages ==='
    & $py -m pip install --disable-pip-version-check -r (Join-Path $backend 'requirements-dev.txt')
    if ($LASTEXITCODE -ne 0) { throw 'pip install failed' }
    Set-Content -Path $stamp -Value $hash -Encoding ascii
}

# 2. backend/.env (created once with local test settings)
$envFile = Join-Path $backend '.env'
if (-not (Test-Path $envFile)) {
    @(
        'DATABASE_URL=sqlite:///./runai.db',
        'JWT_SECRET=runai-test-secret-key-change-me-1234567890',
        'APP_TIMEZONE=Asia/Seoul'
    ) | Set-Content -Path $envFile -Encoding ascii
}

# 3. Rebuild the React app only if its source is newer than the last build and Node.js is installed
$distIndex = Join-Path $frontend 'dist\index.html'
$npm = Get-Command npm -ErrorAction SilentlyContinue
if ($npm) {
    $lastBuild = if (Test-Path $distIndex) { (Get-Item $distIndex).LastWriteTime } else { [datetime]::MinValue }
    $newest = Get-ChildItem (Join-Path $frontend 'src'), (Join-Path $frontend 'public'), (Join-Path $frontend 'index.html'), (Join-Path $frontend 'package.json') -Recurse -File |
        Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if ($newest.LastWriteTime -gt $lastBuild) {
        Write-Host '=== Building the frontend ==='
        Push-Location $frontend
        try {
            if (-not (Test-Path 'node_modules')) { npm install; if ($LASTEXITCODE -ne 0) { throw 'npm install failed' } }
            npm run build; if ($LASTEXITCODE -ne 0) { throw 'npm run build failed' }
        } finally { Pop-Location }
    }
} elseif (-not (Test-Path $distIndex)) {
    throw 'frontend/dist is missing and Node.js is not installed. Install Node.js from https://nodejs.org and run again.'
}

Write-Host '=== Ready: starting RunAI at http://localhost:8000 ==='
