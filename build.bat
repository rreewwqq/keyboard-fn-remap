@echo off
chcp 936 >nul
cd /d "%~dp0"

set PY=D:\Tools\lessons\python.exe
if not exist "%PY%" set PY=python

"%PY%" -m PyInstaller --version >nul 2>&1
if errorlevel 1 (
    echo 未安装 PyInstaller，正在安装...
    "%PY%" -m pip install pyinstaller
    if errorlevel 1 (
        echo 安装 PyInstaller 失败，请检查网络。
        pause
        exit /b 1
    )
)

"%PY%" -m PyInstaller --noconfirm --onefile --windowed --name remap remap.py
if errorlevel 1 (
    echo 打包失败。
    pause
    exit /b 1
)

set OUT=dist\KeyboardFnRemap
if exist "%OUT%" rmdir /s /q "%OUT%"
mkdir "%OUT%"

copy /y dist\remap.exe "%OUT%\" >nul
copy /y config.json "%OUT%\" >nul
copy /y 启动重启.bat "%OUT%\" >nul
copy /y 暂停.bat "%OUT%\" >nul
copy /y 卸载.bat "%OUT%\" >nul
copy /y launch.ps1 "%OUT%\" >nul
copy /y stop.ps1 "%OUT%\" >nul
copy /y uninstall.ps1 "%OUT%\" >nul
copy /y README.md "%OUT%\" >nul
copy /y 键盘说明_拼图-1.png "%OUT%\" >nul

if exist "C:\Program Files\7-Zip\7z.exe" (
    if exist dist\KeyboardFnRemap.zip del /q dist\KeyboardFnRemap.zip
    pushd dist
    "C:\Program Files\7-Zip\7z.exe" a -tzip KeyboardFnRemap.zip KeyboardFnRemap -mx=9 >nul
    popd
) else (
    powershell -NoProfile -Command "Compress-Archive -Path '%~dp0dist\KeyboardFnRemap' -DestinationPath '%~dp0dist\KeyboardFnRemap.zip' -Force"
)

echo.
echo 构建完成：
echo   %CD%\dist\KeyboardFnRemap\
echo   %CD%\dist\KeyboardFnRemap.zip
pause
