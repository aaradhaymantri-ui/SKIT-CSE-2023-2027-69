@echo off
setlocal enabledelayedexpansion

set "ROOT_DIR=%~dp0"
set "PROJECT_DIR=%ROOT_DIR%Gamified-Environmental-Education-main"
set "BACKEND_DIR=%PROJECT_DIR%\backend"
set "FRONTEND_DIR=%PROJECT_DIR%\frontend"
set "VENV_DIR=%ROOT_DIR%venv"

color 0A

echo ==========================================
echo   EcoQuest Startup Script
echo ==========================================
echo.

if not exist "%PROJECT_DIR%\backend\app.py" (
    echo [ERROR] Project folder not found at "%PROJECT_DIR%"
    echo Expected to find backend\app.py inside the project folder.
    pause
    exit /b 1
)

set "PYTHON_EXE="
for %%V in (3.12 3.11 3.10) do (
    py -%%V -c "import sys; print(sys.executable)" >nul 2>&1
    if not errorlevel 1 (
        for /f "delims=" %%P in ('py -%%V -c "import sys; print(sys.executable)"') do set "PYTHON_EXE=%%P"
        goto :python_ready
    )
)
:python_ready

if not defined PYTHON_EXE (
    echo [ERROR] No compatible Python version was found. Install Python 3.10-3.12 and try again.
    pause
    exit /b 1
)

if not exist "%VENV_DIR%\Scripts\activate.bat" (
    echo [*] Creating a Python virtual environment with %PYTHON_EXE%...
    "%PYTHON_EXE%" -m venv "%VENV_DIR%"
    if errorlevel 1 (
        echo [ERROR] Failed to create the virtual environment.
        pause
        exit /b 1
    )
) else (
    "%VENV_DIR%\Scripts\python.exe" -c "import sys; raise SystemExit(0 if sys.version_info[:2] >= (3, 10) and sys.version_info[:2] < (3, 13) else 1)" >nul 2>&1
    if errorlevel 1 (
        echo [*] Recreating the virtual environment with a compatible Python version...
        rmdir /s /q "%VENV_DIR%"
        "%PYTHON_EXE%" -m venv "%VENV_DIR%"
    )
)

call "%VENV_DIR%\Scripts\activate.bat"

echo [*] Installing backend dependencies...
python -m pip install --upgrade pip
python -m pip install -r "%BACKEND_DIR%\requirements.txt"

if not defined SECRET_KEY (
    for /f "delims=" %%I in ('python -c "import secrets; print(secrets.token_urlsafe(48))"') do set "SECRET_KEY=%%I"
)
if not defined TEACHER_SIGNUP_CODE (
    for /f "delims=" %%I in ('python -c "import secrets; print(secrets.token_urlsafe(32))"') do set "TEACHER_SIGNUP_CODE=%%I"
)

where npm >nul 2>nul
if errorlevel 1 (
    echo [ERROR] npm was not found in PATH. Install Node.js and try again.
    pause
    exit /b 1
)

if not exist "%FRONTEND_DIR%\node_modules" (
    echo [*] Installing frontend dependencies...
    cd /d "%FRONTEND_DIR%"
    npm install
)
:: 3. Ensure core dependencies are installed
echo [*] Verifying dependencies...
pip show psycopg2-binary >nul 2>&1
if errorlevel 1 (
    echo [*] Installing missing dependencies...
    pip install flask==2.3.3 werkzeug==2.3.7 flask-cors flask-sqlalchemy requests python-dotenv psycopg2-binary supabase
)

:: 4. Navigate to backend directory if at project root
if exist "Gamified-Environmental-Education-main\backend\app.py" (
    cd Gamified-Environmental-Education-main\backend
)

:: 5. Run the Flask app
echo.
echo [*] Starting EcoQuest Backend Server...
echo [*] Server will be available at: http://localhost:5000
echo [*] Press Ctrl+C to stop the server.
echo ==========================================
echo.

echo.
echo [*] Starting EcoQuest backend and frontend...
start "EcoQuest Backend" "%COMSPEC%" /k "call \"!VENV_DIR!\Scripts\activate.bat\" ^& cd /d \"!BACKEND_DIR!\" ^& set APP_ENV=development ^& set SECRET_KEY=!SECRET_KEY! ^& set TEACHER_SIGNUP_CODE=!TEACHER_SIGNUP_CODE! ^& set FLASK_DEBUG=1 ^& python app.py"
start "EcoQuest Frontend" "%COMSPEC%" /k "cd /d \"!FRONTEND_DIR!\" ^& npm run dev -- --host 0.0.0.0"

echo [*] Backend: http://localhost:5000
echo [*] Frontend: http://localhost:5173
echo [*] Both app processes were started in separate windows.
echo.
pause
pause
