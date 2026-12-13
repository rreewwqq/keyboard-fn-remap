@echo off
chcp 936 >nul
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0launch.ps1"
timeout /t 2 /nobreak >nul
