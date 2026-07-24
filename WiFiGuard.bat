@echo off
REM 双击此文件即可启动 WiFi Guard 独立窗口（Windows）
cd /d "%~dp0"

where py >nul 2>nul
if %errorlevel%==0 (
    py -3 app.py
) else (
    where python >nul 2>nul
    if %errorlevel%==0 (
        python app.py
    ) else (
        echo 未找到 Python，请先从 https://www.python.org/downloads/ 安装
        echo 安装时请勾选 "tcl/tk and IDLE"（图形界面需要）
        pause
        exit /b 1
    )
)
if errorlevel 1 pause
