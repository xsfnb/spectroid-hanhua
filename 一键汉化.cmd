@echo off
chcp 65001 >nul
setlocal
title Spectroid 汉化 - 一键构建

echo ================================================
echo   Spectroid 汉化 + 液态玻璃 UI  一键构建
echo   需要: Windows + Python 3 (不装任何 pip 包)
echo ================================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [错误] 没有找到 python，请先安装 Python 3 并勾选 "Add python.exe to PATH"
    echo        下载: https://www.python.org/downloads/
    pause
    exit /b 1
)

set "APK=%~1"
if "%APK%"=="" set /p "APK=把原版 Spectroid 1.1.2 的 APK 拖到这个窗口，然后回车: "

if not exist "%APK%" (
    echo.
    echo [错误] 找不到文件: %APK%
    pause
    exit /b 1
)

echo.
echo 开始构建...
echo.
python "%~dp0build.py" "%APK%" "%~dp0Spectroid_hanhua_glass.apk"
if errorlevel 1 (
    echo.
    echo [失败] 把上面的报错贴到 GitHub Issues 即可
    pause
    exit /b 1
)

echo.
echo 完成: %~dp0Spectroid_hanhua_glass.apk
echo 安装前记得先卸载手机上原来的 Spectroid。
pause
