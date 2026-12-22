@echo off
rem LedgerProof for Windows: double-click to start. Nothing to install beforehand.
rem The first start downloads uv (https://docs.astral.sh/uv/, the official installer), Python and the libraries
rem into %LOCALAPPDATA%\LedgerProof. Later starts take a few seconds. To remove everything, delete that folder and this one.
setlocal
chcp 65001 >nul
title LedgerProof
cd /d "%~dp0"
if not exist "pyproject.toml" goto not_unpacked

set "LP_HOME=%LOCALAPPDATA%\LedgerProof"
set "UV_PROJECT_ENVIRONMENT=%LP_HOME%\venv"
set "PYTHONUTF8=1"
set "UV=uv"
where uv >nul 2>nul && goto run
set "UV=%LP_HOME%\bin\uv.exe"
if exist "%UV%" goto run

echo.
echo   Первый запуск: скачиваю всё нужное. Это займёт несколько минут, нужен интернет.
echo.
set "UV_INSTALL_DIR=%LP_HOME%\bin"
set "UV_NO_MODIFY_PATH=1"
rem a value inherited from PowerShell 7 breaks the built-in Windows PowerShell
set "PSModulePath="
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; [Net.ServicePointManager]::SecurityProtocol='Tls12'; irm https://astral.sh/uv/install.ps1 | iex"
if not exist "%UV%" goto no_uv

:run
"%UV%" run --no-dev --frozen ledgerproof ui %*
if errorlevel 1 goto failed
exit /b 0

:not_unpacked
echo.
echo   Сначала распакуйте архив: правая кнопка мыши, "Извлечь всё". Потом запустите файл из распакованной папки.
echo.
pause
exit /b 1

:no_uv
echo.
echo   Не получилось скачать установщик. Проверьте интернет и запустите файл ещё раз.
echo.
pause
exit /b 1

:failed
echo.
echo   Программа остановилась с ошибкой. Сделайте снимок этого окна и пришлите его нам:
echo   https://github.com/makkentoshi/ledgerproof/issues
echo.
pause
exit /b 1
