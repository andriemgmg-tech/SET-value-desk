@echo off
cd /d "%~dp0"

echo ============================================================
echo  SET Value Desk — Daily Update  %DATE% %TIME%
echo ============================================================

echo.
echo [1/2] Updating SET100 price data + database...
python update_data.py
if %ERRORLEVEL% neq 0 (
    echo ERROR: update_data.py failed. Aborting.
    exit /b %ERRORLEVEL%
)

echo.
echo [2/2] Regenerating ASW event study report...
python run_all.py
if %ERRORLEVEL% neq 0 (
    echo WARNING: run_all.py failed. Dashboard data is still updated.
)

echo.
echo Done.
