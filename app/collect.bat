@echo off
rem SPDX-License-Identifier: GPL-3.0-only
chcp 65001 >nul
cd /d "%~dp0"
echo === Збір інформації з NBT (тільки читання, нічого не змінюється) ===
if not exist .venv\Scripts\python.exe (
  echo Спершу запусти build.bat ^(він створює .venv з paramiko^).
  pause & exit /b 1
)
set /p IP=IP магнітоли [Enter = 169.254.199.99]: 
if "%IP%"=="" set IP=169.254.199.99
.venv\Scripts\python nbt_collect.py %IP%
pause
