@echo off
setlocal
cd /d "%~dp0"
echo Installing dependencies (first run only)...
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo Dependency installation failed. Check your Python installation and internet connection.
  pause
  exit /b 1
)
echo.
echo Starting the platform at http://127.0.0.1:8000
start "" http://127.0.0.1:8000
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
pause
