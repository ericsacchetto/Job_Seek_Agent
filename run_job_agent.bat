@echo off
REM Job Seek Agent - Scheduled Task Runner (Batch version)
REM This script can be used as an alternative to the PowerShell version

setlocal enabledelayedexpansion

REM Get the directory where this script is located
set SCRIPT_DIR=%~dp0
cd /d %SCRIPT_DIR%

REM Create logs directory if it doesn't exist
if not exist "logs" mkdir logs

REM Generate timestamp for log file
for /f "tokens=2-4 delims=/ " %%a in ('date /t') do (set mydate=%%c%%a%%b)
for /f "tokens=1-2 delims=/:" %%a in ('time /t') do (set mytime=%%a%%b)
set LOG_FILE=logs\job_agent_!mydate!_!mytime!.log

REM Log function
setlocal enabledelayedexpansion
set "LOG_MSG=call :log_message"

:main_start
echo [%date% %time%] [INFO] ======================================== >> "%LOG_FILE%"
echo [%date% %time%] [INFO] Job Seek Agent - Scheduled Run Started >> "%LOG_FILE%"
echo [%date% %time%] [INFO] ======================================== >> "%LOG_FILE%"

REM Activate virtual environment
echo [%date% %time%] [INFO] Activating virtual environment... >> "%LOG_FILE%"
call .venv\Scripts\activate.bat
if errorlevel 1 (
    echo [%date% %time%] [ERROR] Failed to activate virtual environment >> "%LOG_FILE%"
    goto error_exit
)

echo [%date% %time%] [INFO] Virtual environment activated >> "%LOG_FILE%"

REM Run the agent
echo [%date% %time%] [INFO] Starting full job search and analysis pipeline... >> "%LOG_FILE%"
python agent.py full-run >> "%LOG_FILE%" 2>&1
if errorlevel 1 (
    echo [%date% %time%] [ERROR] Pipeline exited with error >> "%LOG_FILE%"
    echo [%date% %time%] [ERROR] ======================================== >> "%LOG_FILE%"
    exit /b 1
)

echo [%date% %time%] [INFO] Pipeline completed successfully >> "%LOG_FILE%"
echo [%date% %time%] [INFO] ======================================== >> "%LOG_FILE%"
exit /b 0

:error_exit
echo [%date% %time%] [ERROR] ======================================== >> "%LOG_FILE%"
exit /b 1
