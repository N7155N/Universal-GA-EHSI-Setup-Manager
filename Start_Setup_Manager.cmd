@echo off
setlocal
cd /d "%~dp0"
if exist "%~dp0dist\Universal_GA_EHSI_Setup_Manager.exe" (
  "%~dp0dist\Universal_GA_EHSI_Setup_Manager.exe" %*
) else (
  where py.exe >nul 2>&1
  if not errorlevel 1 (
    py.exe -3 "%~dp0Setup_Manager.py" %*
  ) else (
    python.exe "%~dp0Setup_Manager.py" %*
  )
)
if errorlevel 1 pause
