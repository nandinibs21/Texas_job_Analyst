@echo off
setlocal
cd /d "%~dp0"
py -m venv .venv
call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip setuptools wheel
pip install -r requirements.txt
echo.
echo Setup completed.
pause
