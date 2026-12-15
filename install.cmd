@echo off
rem opencode-setup bootstrap for Windows cmd.exe — delegates to install.ps1.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" %*
exit /b %ERRORLEVEL%
