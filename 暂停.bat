@echo off
chcp 936 >nul
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0stop.ps1" -Pause
if errorlevel 3 (
  echo.
  echo 取消提权，暂停没有完成。
  pause
  exit /b
)
if errorlevel 1 (
  echo.
  echo 停止失败。请右键本文件，选择"以管理员身份运行"再试一次。
  pause
  exit /b
)
echo.
echo 已暂停。要恢复请双击 启动重启.bat
pause
