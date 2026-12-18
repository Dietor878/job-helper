@echo off
rem job-helper: doble clic para abrir el menu (buscar ofertas, iniciar sesion, acceso directo).
setlocal
chcp 65001 >nul
title job-helper
cd /d "%~dp0"

where uv >nul 2>nul
if errorlevel 1 (
    echo No se encuentra uv. Instalalo con:  winget install --id=astral-sh.uv -e
    echo Despues cierra esta ventana y vuelve a abrir job-helper.
    pause
    exit /b 1
)

echo Preparando job-helper. La primera vez puede tardar unos minutos...
uv sync --quiet
if errorlevel 1 (
    echo No se pudieron instalar las dependencias.
    pause
    exit /b 1
)

uv run --quiet python -m job_helper %*
set "CODE=%ERRORLEVEL%"
if not "%CODE%"=="0" pause
endlocal & exit /b %CODE%
