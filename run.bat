@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m src.depgraph %*
) else (
    py -m src.depgraph %*
)
exit /b %errorlevel%
