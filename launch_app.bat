@echo off
cd /d "%~dp0"

REM Initialize conda and activate billing_env
call C:\Users\Dyna\anaconda3\Scripts\activate.bat C:\Users\Dyna\anaconda3\envs\billing_env

REM Start the backend in a new window
echo.
echo Starting MobWiz...
start "MobWiz Backend" cmd /k "cd /d "%~dp0" && call C:\Users\Dyna\anaconda3\Scripts\activate.bat C:\Users\Dyna\anaconda3\envs\billing_env && python -m uvicorn api:app --reload --host 127.0.0.1 --port 8000"

REM Wait for backend to start
echo.
echo ⏳ Waiting for backend to initialize...
timeout /t 4 /nobreak

REM Open the frontend in default browser
echo.
echo 🌐 Opening Frontend...
start "" "http://127.0.0.1:8000/"

echo.
echo ✅ Application Started!
pause
