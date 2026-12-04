@echo off
title Imersao Modo Carreira - EA FC 27 (FCM 27)
color 0B
cd /d "%~dp0"

set "GAME_VERSION=fc27"
set "PORT=8027"

echo ========================================================
echo   IMERSAO MODO CARREIRA - EA SPORTS FC 27 ^& FCM 27
echo   Ambiente Dedicado (Porta 8027 - Isolado do FC 26)
echo   Localizando interpretador Python...
echo ========================================================
echo.

set PYTHON_EXE=

:: 0. Python Portatil Embutido na Pasta (se existir)
if exist "%~dp0python_runtime\python.exe" (
    set "PYTHON_EXE=%~dp0python_runtime\python.exe"
    goto :found_python
)

:: 1. Caminhos diretos conhecidos
if exist "%LOCALAPPDATA%\Python\bin\python.exe" (
    set "PYTHON_EXE=%LOCALAPPDATA%\Python\bin\python.exe"
    goto :found_python
)
if exist "%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe" (
    set "PYTHON_EXE=%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe"
    goto :found_python
)
if exist "%LOCALAPPDATA%\Programs\Python\Python314\python.exe" (
    set "PYTHON_EXE=%LOCALAPPDATA%\Programs\Python\Python314\python.exe"
    goto :found_python
)
if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" (
    set "PYTHON_EXE=%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
    goto :found_python
)
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
    set "PYTHON_EXE=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
    goto :found_python
)
if exist "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" (
    set "PYTHON_EXE=%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
    goto :found_python
)
if exist "C:\Program Files\Python314\python.exe" (
    set "PYTHON_EXE=C:\Program Files\Python314\python.exe"
    goto :found_python
)
if exist "C:\Program Files\Python313\python.exe" (
    set "PYTHON_EXE=C:\Program Files\Python313\python.exe"
    goto :found_python
)
if exist "C:\Program Files\Python312\python.exe" (
    set "PYTHON_EXE=C:\Program Files\Python312\python.exe"
    goto :found_python
)

py -c "import sys; sys.exit(0)" >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    set "PYTHON_EXE=py"
    goto :found_python
)

python -c "import sys; sys.exit(0)" >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    set "PYTHON_EXE=python"
    goto :found_python
)

echo [ERRO] Python nao foi localizado no sistema!
pause
exit /b 1

:found_python
echo [OK] Python localizado: "%PYTHON_EXE%"
echo [OK] Edicao ativa: EA FC 27 (FCM 27) ^| Porta: %PORT%
echo [OK] Pasta de extracao: Desktop\Imersao_Modo_Carreira_FC27
echo.
echo Iniciando servidor EA FC 27 e abrindo aplicacao...
echo.

"%PYTHON_EXE%" server.py

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo Ocorreu um erro na execucao do servidor EA FC 27.
    pause
)
