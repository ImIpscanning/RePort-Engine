@echo off
set "ROOT=%~dp0.."
set "PY=python"
if exist "%ROOT%\.venv\Scripts\python.exe" set "PY=%ROOT%\.venv\Scripts\python.exe"
set "PYTHONPATH=%ROOT%;%PYTHONPATH%"
"%PY%" -m report %*
