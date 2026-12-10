@echo off
cd /d "%~dp0"
call "%~dp0.venv\Scripts\activate.bat"
"%~dp0.venv\Scripts\pythonw.exe" main.py
exit /b