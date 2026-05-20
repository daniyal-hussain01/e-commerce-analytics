@echo off
REM ============================================================
REM  E-Commerce Analytics Pipeline - Run Script
REM ============================================================

REM Try venv first, fall back to system python
IF EXIST "venv\Scripts\activate.bat" (
    call venv\Scripts\activate.bat
) ELSE (
    echo [WARN] No venv found. Run setup.bat first for best results.
    echo        Attempting to run with system Python...
)

echo.
echo Starting E-Commerce Analytics Pipeline...
echo.

python main.py

IF ERRORLEVEL 1 (
    echo.
    echo [ERROR] Pipeline failed. Check logs\pipeline.log for details.
) ELSE (
    echo.
    echo ============================================================
    echo   Done! Your output files are in:
    echo.
    echo   data\exports\analytics_dashboard.xlsx  ^<-- Excel Dashboard
    echo   data\exports\powerbi_export.xlsx       ^<-- Power BI Import
    echo   data\exports\charts\                   ^<-- PNG Charts
    echo   data\exports\data_quality_report.csv   ^<-- QA Report
    echo ============================================================
)
echo.
pause
