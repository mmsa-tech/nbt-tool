@echo off
rem SPDX-License-Identifier: GPL-3.0-only
chcp 65001 >nul
cd /d "%~dp0"
rem On GitHub Actions (CI=true) nothing waits for a key press
set PAUSE=pause
if defined CI set PAUSE=echo.
echo === NBT Tool 1.6.8: збирання exe ===

rem Python 3.13: на ньому збірку перевірено (рушій тепер nbt_ssh_open.py, але середовище збірки не міняємо)
set PY=
py -3.13 -c "import sys" >nul 2>&1 && set PY=py -3.13
if not defined PY (
  python -c "import sys; sys.exit(0 if sys.version_info[:2]==(3,13) else 1)" >nul 2>&1 && set PY=python
)
if not defined PY (
  echo [ПОМИЛКА] Не знайдено Python 3.13. Встанови його з python.org ^(галочка "Add to PATH"^) і запусти знову.
  %PAUSE% & exit /b 1
)
echo Python: & %PY% --version

if exist .venv (
  .venv\Scripts\python -c "import sys; sys.exit(0 if sys.version_info[:2]==(3,13) else 1)" >nul 2>&1 || (
    echo === .venv створено іншою версією Python - перестворюю ===
    rmdir /s /q .venv
  )
)
if not exist .venv (
  echo === Створюю окреме середовище .venv ===
  %PY% -m venv .venv || (echo [ПОМИЛКА] venv & %PAUSE% & exit /b 1)
)
echo === Встановлюю paramiko, customtkinter і pyinstaller ===
.venv\Scripts\python -m pip install --upgrade pip >nul
.venv\Scripts\python -m pip install "paramiko>=3.5,<4" "customtkinter>=6.0,<7" "pyinstaller>=6.10" || (echo [ПОМИЛКА] pip & %PAUSE% & exit /b 1)

echo === Збираю exe ===
.venv\Scripts\pyinstaller --noconfirm --clean --onefile --windowed --name NBT_Tool_1.6.8 --paths . --hidden-import nbt_ssh_open --hidden-import textdb_loc --hidden-import xdrive_mode --hidden-import apps_mode --hidden-import plugin_ids --hidden-import enet_diag --hidden-import nbt_dialog --icon nbt_tool.ico --collect-data customtkinter --add-data "fonts;fonts" --add-data "nbt_tool.ico;." --add-data "text_uk_slot17_multi.db;." --add-data "text_uk_inplace_v3.db;." --add-data "text_bmw_100162018_uk_slot17.db;." --add-data "text_bmw_100162018_uk_slot2.db;." --add-data "text_bmwi_uk_slot17.db;." --add-data "text_bmwi_uk_slot2.db;." --add-data "xdrive\libNbtXdMode.so;xdrive" --add-data "xdrive\nbt_xdrive;xdrive" --add-data "xdrive\NbtXdMode.manifest;xdrive" --add-data "xdrive\NbtXdMode.xml;xdrive" --add-data "xdrive\NbtXdMode_ALL_Texts.zip;xdrive" --add-data "xdrive\NbtXdMode_ALL_Images.zip;xdrive" --add-data "apps;apps" nbt_tool.py || (echo [ПОМИЛКА] pyinstaller & %PAUSE% & exit /b 1)

echo === Самоперевірка ===
dist\NBT_Tool_1.6.8.exe --selftest > selftest.txt 2>&1
set SELFTEST=%ERRORLEVEL%
type selftest.txt
echo.
if not "%SELFTEST%"=="0" (
  echo [ПОМИЛКА] Самоперевірка не пройшла - exe зібрано неповним, дивись рядок SELFTEST вище.
  %PAUSE% & exit /b 1
)
echo ГОТОВО: %cd%\dist\NBT_Tool_1.6.8.exe
%PAUSE%
