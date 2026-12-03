@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title RelayAffiliatesBot - Painel administrativo
if not exist ".venv\Scripts\python.exe" (
  echo Ambiente virtual nao encontrado.
  echo Execute install.bat primeiro.
  echo.
  pause
  exit /b 1
)
if not exist "data" mkdir "data"
echo Iniciando painel RelayAffiliatesBot...
echo Se ocorrer erro, copie a mensagem exibida nesta janela.
echo Para diagnostico, execute diagnostico.bat.
echo.
.venv\Scripts\python.exe -X utf8 -m app admin
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" (
  echo.
  echo O programa encerrou com codigo %RC%.
  echo Verifique data\runtime.log, se o arquivo existir.
  echo.
  pause
)
exit /b %RC%
