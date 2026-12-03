@echo off
setlocal EnableExtensions
chcp 65001 >nul
set "ROOT=%~dp0"
set "PROJECT=%ROOT%aflmain"
set "VENV=%ROOT%.venv"
set "PYTHONUTF8=1"

echo.
echo ============================================================
echo                 SCALLORA - INICIALIZADOR
echo ============================================================
echo.

if not exist "%PROJECT%\manage.py" (
  echo [ERRO] Nao encontrei aflmain\manage.py. Extraia o projeto mantendo a estrutura original.
  goto :failed
)

if not exist "%VENV%\Scripts\python.exe" (
  echo [1/7] Criando ambiente virtual em .venv...
  where py >nul 2>nul
  if not errorlevel 1 (
    py -3 -m venv "%VENV%"
  ) else (
    python -m venv "%VENV%"
  )
  if errorlevel 1 goto :failed
) else (
  echo [1/7] Ambiente virtual existente encontrado.
)

call "%VENV%\Scripts\activate.bat"
if errorlevel 1 goto :failed

echo [2/7] Atualizando pip...
python -m pip install --upgrade pip
if errorlevel 1 (
  echo [AVISO] Nao foi possivel atualizar o pip. Tentando instalar dependencias com a versao atual.
)

echo [3/7] Instalando dependencias do Scallora...
python -m pip install -r "%PROJECT%\requirements.txt"
if errorlevel 1 goto :failed

pushd "%PROJECT%"
echo [4/7] Preparando .env local e gerando segredos ausentes...
python scripts\configurar_local.py
if errorlevel 1 goto :failed_pop

REM Forca um ambiente local isolado, mesmo se o .env possuir valores de producao.
REM As variaveis valem apenas para este processo e seus filhos; o .env e preservado.
set "DEBUG=True"
set "ALLOWED_HOSTS=127.0.0.1,localhost"
set "DATABASE_URL=sqlite:///db.sqlite3"
set "CHANNEL_REDIS_URL="
set "SECURE_SSL_REDIRECT=False"
set "SECURE_HSTS_SECONDS=0"
set "EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend"

echo [5/7] Verificando configuracao e consistencia das migrations...
python manage.py check
if errorlevel 1 goto :failed_pop
python manage.py makemigrations --check --dry-run
if errorlevel 1 goto :failed_pop

echo Plano de migrations que sera aplicado:
python manage.py migrate --plan
if errorlevel 1 goto :failed_pop
echo [6/7] Aplicando migrations pendentes...
python manage.py migrate --noinput
if errorlevel 1 goto :failed_pop
python manage.py showmigrations
if errorlevel 1 goto :failed_pop

echo [7/7] Conferindo superuser e iniciando servidor local...
python scripts\create_superuser_if_missing.py
if errorlevel 1 goto :failed_pop

echo.
echo Scallora disponivel em http://127.0.0.1:8000/
echo Para encerrar, pressione CTRL+C nesta janela.
echo.
python manage.py runserver 127.0.0.1:8000
set "EXIT_CODE=%ERRORLEVEL%"
popd
if not "%EXIT_CODE%"=="0" goto :failed
endlocal
exit /b 0

:failed_pop
set "EXIT_CODE=%ERRORLEVEL%"
popd
echo.
echo [ERRO] Inicializacao interrompida. Codigo: %EXIT_CODE%
echo Corrija a mensagem acima e execute INICIAR_SCALLORA.bat novamente.
pause
endlocal
exit /b %EXIT_CODE%

:failed
echo.
echo [ERRO] Inicializacao interrompida. Confira Python, conexao de rede e dependencias.
pause
endlocal
exit /b 1
