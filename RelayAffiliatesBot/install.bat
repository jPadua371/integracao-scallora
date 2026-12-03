@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title RelayAffiliatesBot - Instalacao
set "LOG=%~dp0install.log"
set "PYTHON=py -3.12"

echo ============================================================
echo   RelayAffiliatesBot - Instalador
echo ============================================================
echo.
echo O resultado completo sera salvo em: install.log

echo [1/6] Verificando Python Launcher...
where py >nul 2>nul
if errorlevel 1 (
  where python >nul 2>nul
  if errorlevel 1 goto python_ausente
  set "PYTHON=python"
) else (
  py -3.12 --version >nul 2>nul
  if errorlevel 1 set "PYTHON=py -3"
)

> "%LOG%" echo RelayAffiliatesBot installer log
>> "%LOG%" echo Data: %DATE% %TIME%
>> "%LOG%" echo Comando Python: %PYTHON%

%PYTHON% --version >> "%LOG%" 2>&1
if errorlevel 1 goto erro_python
%PYTHON% -c "import sys; print(sys.version); raise SystemExit(0 if sys.version_info >= (3,10) else 1)" >> "%LOG%" 2>&1
if errorlevel 1 goto versao_invalida
%PYTHON% -c "import tkinter; print('Tkinter OK')" >> "%LOG%" 2>&1
if errorlevel 1 goto tkinter_ausente

echo [2/6] Criando ambiente virtual...
if not exist ".venv\Scripts\python.exe" (
  %PYTHON% -m venv .venv >> "%LOG%" 2>&1
  if errorlevel 1 goto erro_venv
) else (
  echo Ambiente virtual existente sera reutilizado.
)

if not exist ".venv\Scripts\python.exe" goto erro_venv

echo [3/6] Atualizando pip...
.venv\Scripts\python.exe -m pip install --upgrade pip >> "%LOG%" 2>&1
if errorlevel 1 goto erro_pip

echo [4/6] Instalando dependencias...
.venv\Scripts\python.exe -m pip install -r requirements.txt >> "%LOG%" 2>&1
if errorlevel 1 goto erro_dependencias

echo [5/6] Verificando dependencias e interface grafica...
.venv\Scripts\python.exe -c "import telethon, httpx, dotenv, tkinter; print('Telethon:', telethon.__version__); print('httpx:', httpx.__version__); print('Tkinter: OK')" >> "%LOG%" 2>&1
if errorlevel 1 goto erro_verificacao

echo [6/6] Preparando arquivos locais...
if not exist "data" mkdir "data"
if not exist ".env" if exist ".env.example" copy ".env.example" ".env" >nul

echo.
echo ============================================================
echo   INSTALACAO CONCLUIDA COM SUCESSO
echo ============================================================
echo Agora execute run.bat.
echo Log: %LOG%
echo.
pause
exit /b 0

:python_ausente
echo ERRO: Python Launcher (py) e Python (python) nao encontrados.
echo Instale Python 3.12 x64 e marque Add Python to PATH.
goto falha
:erro_python
echo ERRO: nao foi possivel executar Python. Consulte install.log.
goto falha
:versao_invalida
echo ERRO: esta versao do Python e antiga. O minimo e Python 3.10.
goto falha
tkinter_ausente
echo ERRO: Tkinter nao esta instalado nesta distribuicao do Python.
echo Reinstale Python oficial para Windows incluindo Tcl/Tk.
goto falha
:erro_venv
echo ERRO: nao foi possivel criar o ambiente virtual .venv.
goto falha
:erro_pip
echo ERRO: falha ao atualizar pip. Verifique internet/proxy e install.log.
goto falha
:erro_dependencias
echo ERRO: falha ao instalar requirements.txt. Verifique internet/proxy e install.log.
goto falha
:erro_verificacao
echo ERRO: as dependencias foram instaladas, mas a verificacao falhou.
goto falha
:falha
echo.
echo A instalacao NAO foi concluida. O terminal permanecera aberto.
echo Consulte o log abaixo: %LOG%
if exist "%LOG%" type "%LOG%"
echo.
pause
exit /b 1
