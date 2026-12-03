@echo off
setlocal
cd /d "%~dp0"
rem Tests always use SQLite; the operational DATABASE_URL is not used.
set "DATABASE_URL=sqlite:///tests-local.sqlite3"

if "%~1"=="" goto run_all
if /I "%~1"=="all" goto run_all
if /I "%~1"=="metricas" goto run_metricas
if /I "%~1"=="dashboard" goto run_dashboard
if /I "%~1"=="cpa" goto run_cpa
if /I "%~1"=="roi" goto run_roi
if /I "%~1"=="ltv" goto run_ltv
if /I "%~1"=="notificacoes" goto run_notificacoes
if /I "%~1"=="avancado" goto run_advanced
if /I "%~1"=="relatorios" goto run_reports
if /I "%~1"=="produtos" goto run_products
if /I "%~1"=="issue12" goto run_issue12

goto run_selected

:run_selected
python manage.py test %* --verbosity 2 --noinput
goto finish

:run_dashboard
python manage.py test core.test_dashboard core.test_metrics cpa.tests.test_analytics ltv.tests.test_metrics financeiro.tests.test_frontend --verbosity 2 --noinput
goto finish

:run_metricas
python manage.py test core.test_metrics cpa.tests.test_analytics ltv.tests.test_metrics financeiro.tests.test_frontend financeiro.tests.test_roi --verbosity 2 --noinput
goto finish

:run_cpa
python manage.py test cpa.tests.test_analytics cpa.tests.test_importer --verbosity 2 --noinput
goto finish

:run_roi
python manage.py test financeiro.tests.test_frontend financeiro.tests.test_roi financeiro.tests.test_provenance --verbosity 2 --noinput
goto finish

:run_ltv
python manage.py test ltv.tests.test_metrics ltv.tests.test_importer --verbosity 2 --noinput
goto finish

:run_notificacoes
python manage.py test notifications.tests --verbosity 2 --noinput
goto finish

:run_advanced
python manage.py test core.test_advanced_metrics core.test_metrics core.test_dashboard --verbosity 2 --noinput
goto finish

:run_reports
python manage.py test reports.tests core.test_advanced_metrics core.test_metrics --verbosity 2 --noinput
goto finish

:run_products
python manage.py test core.test_issue11_products integrations.tests core.test_desktop_api --verbosity 2 --noinput
goto finish

:run_issue12
python manage.py test core.test_issue12_production integrations.tests ads_manager.tests --verbosity 2 --noinput
goto finish

:run_all
python manage.py test core.test_issue12_production core.test_authentication core.test_security core.test_profile core.test_onboarding core.test_data_provenance core.test_metrics core.test_dashboard integrations.tests core.tests core.test_advanced_tools core.test_desktop_api core.test_testing_portal core.test_test_runner magalu_bot.tests.test_afiliados ads_manager.tests ltv.tests.test_importer ltv.tests.test_metrics cpa.tests.test_analytics cpa.tests.test_importer financeiro.tests.test_frontend financeiro.tests.test_roi financeiro.tests.test_provenance notifications.tests reports.tests core.test_advanced_metrics core.test_issue11_products desktop_app.tests.test_ml_output --verbosity 2 --noinput

:finish
set "TEST_EXIT_CODE=%ERRORLEVEL%"
endlocal & exit /b %TEST_EXIT_CODE%
