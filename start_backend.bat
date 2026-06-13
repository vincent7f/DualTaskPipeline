@echo off
setlocal
cd /d "%~dp0backend"

if not exist ".venv\Scripts\python.exe" (
  echo Creating virtual environment...
  python -m venv .venv
  if errorlevel 1 (
    echo Failed to create venv. Ensure Python 3.12+ is installed and on PATH.
    pause
    exit /b 1
  )
  call .venv\Scripts\pip install -r requirements.txt
  if errorlevel 1 (
    echo Failed to install dependencies.
    pause
    exit /b 1
  )
)

rem Default to SQLite when no DATABASE_URL is set (no Docker required).
rem Override via backend\.env or set DATABASE_URL before running this script.
if not defined DATABASE_URL (
  set "DATABASE_URL=sqlite+aiosqlite:///./taskpipeline.db"
)

echo Running database migrations...
call .venv\Scripts\alembic upgrade head
if errorlevel 1 (
  echo Alembic migration failed. Continuing with startup auto-migration...
)

echo Starting backend at http://127.0.0.1:8000
echo API docs: http://127.0.0.1:8000/docs
echo Database: %DATABASE_URL%
echo.

call .venv\Scripts\uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
