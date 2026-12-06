@echo off
rem Double-click to build and start RunAI on Windows, with a secure tunnel for testing on a phone.
cd /d "%~dp0"
echo === Building the app ===
cd frontend
call npm install || goto :err
call npm run build || goto :err
cd ..\backend
echo === Setting up Python ===
if not exist .venv python -m venv .venv
call .venv\Scripts\activate.bat
pip install -r requirements-dev.txt || goto :err
if not exist .env (
  echo DATABASE_URL=sqlite:///./runai.db> .env
  echo JWT_SECRET=runai-test-secret-key-change-me-1234567890>> .env
  echo APP_TIMEZONE=Asia/Seoul>> .env
)
echo === Starting the phone tunnel in a new window ===
where cloudflared >nul 2>nul || winget install --id Cloudflare.cloudflared --accept-source-agreements --accept-package-agreements
start "RunAI tunnel - copy the https address" cmd /k cloudflared tunnel --url http://localhost:8000
echo === Starting RunAI on http://localhost:8000 ===
uvicorn app.main:app --port 8000
goto :eof
:err
echo Something went wrong. Copy the error text above and send it to Claude.
pause
