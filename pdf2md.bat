@echo off
rem pdf2md one-click launcher: drag a PDF file or a folder onto this file.
rem Usage: drag one or more PDFs / folders onto the pdf2md.bat icon.
setlocal
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found on PATH. Install Python 3.10+ first.
  pause
  exit /b 1
)

if "%~1"=="" (
  echo.
  echo   Drag a PDF file or a folder onto pdf2md.bat to convert it.
  echo.
  pause
  exit /b 0
)

:next
if "%~1"=="" goto done
echo.
echo   Converting: %~1
echo.
python "skills\pdf2md\scripts\run.py" md "%~1" --slim --force -o "%~dp0out"
shift
goto next

:done
echo.
echo   Finished. Output is in the "out" folder.
pause
