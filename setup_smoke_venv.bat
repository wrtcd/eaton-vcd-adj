@echo off
setlocal
cd /d "%~dp0"
set "SMOKE=%~dp0smoke"
if exist "%SMOKE%\Scripts\python.exe" (
  echo smoke venv already exists: %SMOKE%
  "%SMOKE%\Scripts\python.exe" -m pip install -U pip setuptools wheel
  "%SMOKE%\Scripts\python.exe" -m pip install -e .
  goto :done
)
py -3 -m venv "%SMOKE%"
if errorlevel 1 (
  echo ERROR: py -3 -m venv failed. Install Python 3.10+ and retry.
  exit /b 1
)
call "%SMOKE%\Scripts\activate.bat"
python -m pip install -U pip setuptools wheel
python -m pip install -e .
:done
echo.
echo Done. Activate with:
echo   call "%SMOKE%\Scripts\activate.bat"
echo Or run Python directly:
echo   "%SMOKE%\Scripts\python.exe" your_script.py
endlocal
