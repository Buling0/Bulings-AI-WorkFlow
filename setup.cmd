@echo off
setlocal DisableDelayedExpansion
python -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1
if errorlevel 1 goto try_launcher
python "%~dp0setup_bulings.py" %*
goto finish

:try_launcher
py -3 -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1
if errorlevel 1 goto missing_python
py -3 "%~dp0setup_bulings.py" %*
goto finish

:missing_python
echo Install Python 3.10 or newer, then run setup again.
if "%~1"=="" pause
exit /b 1

:finish
set "bulings_setup_exit=%errorlevel%"
if "%~1"=="" pause
exit /b %bulings_setup_exit%
