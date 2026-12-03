@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title RelayAffiliatesBot - Diagnostico
if not exist "data" mkdir "data"
set "REPORT=data\diagnostico.txt"
> "%REPORT%" echo RelayAffiliatesBot - Diagnostico local
>> "%REPORT%" echo Data: %DATE% %TIME%
>> "%REPORT%" echo Pasta: %CD%
>> "%REPORT%" echo.
echo Gerando diagnostico em %REPORT%...
where py >> "%REPORT%" 2>&1
where python >> "%REPORT%" 2>&1
if exist ".venv\Scripts\python.exe" (
  .venv\Scripts\python.exe --version >> "%REPORT%" 2>&1
  .venv\Scripts\python.exe -c "import sys, tkinter, telethon, httpx, dotenv; print('Python:', sys.version); print('Tkinter: OK'); print('Telethon:', telethon.__version__); print('httpx:', httpx.__version__); print('python-dotenv: OK')" >> "%REPORT%" 2>&1
  .venv\Scripts\python.exe -m compileall -q app >> "%REPORT%" 2>&1
  if errorlevel 1 >> "%REPORT%" echo ERRO: compileall falhou.
  .venv\Scripts\python.exe -m app check-config >> "%REPORT%" 2>&1
) else (
  >> "%REPORT%" echo ERRO: ambiente .venv nao encontrado. Execute install.bat.
)
echo.
echo Diagnostico concluido. Abra %REPORT% e envie o conteudo se precisar de suporte.
echo O relatorio nao inclui tokens nem API Hash intencionalmente.
echo.
pause
