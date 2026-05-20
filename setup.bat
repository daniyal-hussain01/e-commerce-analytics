@echo off
echo.
echo ================================================
echo   E-Commerce Analytics - Setup
echo   Works with Python 3.10, 3.11, 3.12, 3.13
echo ================================================
echo.

python --version >NUL 2>&1
IF ERRORLEVEL 1 (
    echo [ERROR] Python not found. Install from python.org and check
    echo         "Add Python to PATH" during installation.
    pause & exit /b 1
)

echo [INFO] Python found:
python --version
echo.

IF EXIST "venv" rmdir /s /q venv

echo [INFO] Creating virtual environment...
python -m venv venv
call venv\Scripts\activate.bat

echo [INFO] Upgrading pip...
python -m pip install --upgrade pip --quiet

echo [INFO] Installing packages...
pip install pandas numpy openpyxl matplotlib Faker

echo.
echo [CHECK] Verifying...
python -c "import pandas;     print('  pandas    :', pandas.__version__)"
python -c "import numpy;      print('  numpy     :', numpy.__version__)"
python -c "import matplotlib; print('  matplotlib:', matplotlib.__version__)"
python -c "import openpyxl;   print('  openpyxl  :', openpyxl.__version__)"
python -c "import faker;      print('  Faker     : OK')"

echo.
echo ================================================
echo   Setup complete! Now run:  python main.py
echo   Or double-click:          run_pipeline.bat
echo ================================================
echo.
pause
