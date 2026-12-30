@echo off
setlocal DisableDelayedExpansion
set "PYTHONUTF8=1"
where py >nul 2>nul
if errorlevel 1 goto python
py -3 -B -I -c "import tkinter,sys; sys.exit(sys.version_info < (3,10))" >nul 2>nul
if errorlevel 1 goto python
py -3 -B -I -X utf8 "%~dp015-asset-tools\workbench\workbench.py"
goto finished
:python
python -B -I -c "import tkinter,sys; sys.exit(sys.version_info < (3,10))" >nul 2>nul
if errorlevel 1 goto missing
python -B -I -X utf8 "%~dp015-asset-tools\workbench\workbench.py"
:finished
if errorlevel 1 pause
exit /b
:missing
echo Install Python 3.10 or later with Tcl/Tk support.
pause
exit /b 2
