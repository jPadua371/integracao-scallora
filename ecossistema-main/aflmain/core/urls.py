from django.urls import path

from . import views
from . import desktop_api
from . import security_views
from . import frontend_api


from .health import health_check

urlpatterns = [
    path("healthz/", health_check, name="health_check"),
    path("perfil/tema/", views.set_theme_preference, name="set_theme_preference"),
    # API autenticada para o aplicativo desktop Scallora.
    path("api/desktop/login/", desktop_api.desktop_login, name="desktop_api_login"),
    path("api/desktop/me/", desktop_api.desktop_me, name="desktop_api_me"),
    path("api/desktop/dashboard/", desktop_api.desktop_dashboard, name="desktop_api_dashboard"),
    path("api/desktop/products/", desktop_api.desktop_products, name="desktop_api_products"),
    path("api/desktop/executions/", desktop_api.desktop_executions, name="desktop_api_executions"),
    path("api/desktop/executions/create/", desktop_api.desktop_create_execution, name="desktop_api_create_execution"),
    path("api/desktop/executions/<int:execution_id>/finish/", desktop_api.desktop_execution_finish, name="desktop_api_finish_execution"),
    path("api/desktop/logs/", desktop_api.desktop_logs, name="desktop_api_logs"),
    path("api/desktop/products/ingest/", desktop_api.desktop_ingest_product, name="desktop_api_ingest_product"),
    # Endpoints do front React (mesmo token Bearer).
    path("api/desktop/register/", frontend_api.frontend_register, name="frontend_api_register"),
    path("api/desktop/email-check/", frontend_api.frontend_email_check, name="frontend_api_email_check"),
    path("api/desktop/password-reset/", frontend_api.frontend_password_reset_request, name="frontend_api_password_reset"),
    path("api/desktop/password-reset/validate/", frontend_api.frontend_password_reset_validate, name="frontend_api_password_reset_validate"),
    path("api/desktop/password-reset/confirm/", frontend_api.frontend_password_reset_confirm, name="frontend_api_password_reset_confirm"),
    path("api/desktop/hot-products/", frontend_api.frontend_hot_products, name="frontend_api_hot_products"),
    path("api/desktop/hot-products/refresh/", frontend_api.frontend_hot_products_refresh, name="frontend_api_hot_products_refresh"),
    path("api/desktop/commission-rates/", frontend_api.frontend_commission_rates, name="frontend_api_commission_rates"),
    path("api/desktop/hot-products/<int:pk>/commission/", frontend_api.frontend_product_commission, name="frontend_api_product_commission"),
    path("api/desktop/catalog/", frontend_api.frontend_catalog, name="frontend_api_catalog"),
    path("api/desktop/catalog/stats/", frontend_api.frontend_catalog_stats, name="frontend_api_catalog_stats"),
    path("api/desktop/catalog/sync/", frontend_api.frontend_catalog_sync, name="frontend_api_catalog_sync"),
    path("api/desktop/catalog/<int:pk>/", frontend_api.frontend_catalog_detail, name="frontend_api_catalog_detail"),
    path("api/desktop/categories/", frontend_api.frontend_categories, name="frontend_api_categories"),
    path("api/desktop/metrics/", frontend_api.frontend_metrics, name="frontend_api_metrics"),
    path("api/desktop/integrations/", frontend_api.frontend_integrations, name="frontend_api_integrations"),
    path("api/desktop/integrations/<int:pk>/", frontend_api.frontend_integration_detail, name="frontend_api_integration_detail"),
    path("api/desktop/settings/", frontend_api.frontend_settings, name="frontend_api_settings"),
    path("api/desktop/dispatch/", frontend_api.frontend_dispatch, name="frontend_api_dispatch"),
    path("api/desktop/settings/devices/<int:device_id>/revoke/", frontend_api.frontend_revoke_device, name="frontend_api_revoke_device"),
    path("api/desktop/magalu/status/", desktop_api.desktop_magalu_status, name="desktop_api_magalu_status"),
    path("api/desktop/magalu/start/", desktop_api.desktop_magalu_start, name="desktop_api_magalu_start"),
    path("api/desktop/magalu/pause/", desktop_api.desktop_magalu_pause, name="desktop_api_magalu_pause"),
    path("api/desktop/magalu/resume/", desktop_api.desktop_magalu_resume, name="desktop_api_magalu_resume"),
    path("api/desktop/magalu/stop/", desktop_api.desktop_magalu_stop, name="desktop_api_magalu_stop"),
    path("api/desktop/magalu/logs/", desktop_api.desktop_magalu_logs, name="desktop_api_magalu_logs"),

    # =====================================================
    # PÁGINAS
    # =====================================================

    path(
        "",
        views.index,
        name="index"
    ),

    path(
        "login/",
        views.login,
        name="login"
    ),
    path("login/segundo-fator/", security_views.login_two_factor, name="login_two_factor"),
    path("login/recuperar/", security_views.request_login_recovery, name="security_recovery_request"),
    path("login/recuperar/<uidb64>/<token>/", security_views.confirm_login_recovery, name="security_recovery_confirm"),

    path("cadastro/", views.cadastro, name="cadastro"),
    path("onboarding/", views.onboarding, name="onboarding"),
    path("perfil/", views.perfil, name="perfil"),
    path("perfil/seguranca/", security_views.security_settings, name="security_settings"),
    path("perfil/seguranca/totp/iniciar/", security_views.start_totp_setup, name="security_totp_start"),
    path("perfil/seguranca/totp/confirmar/", security_views.confirm_totp_setup, name="security_totp_confirm"),
    path("perfil/seguranca/totp/desativar/", security_views.disable_totp, name="security_totp_disable"),
    path("perfil/seguranca/dispositivos/<int:device_id>/revogar/", security_views.revoke_trusted_device, name="security_device_revoke"),
    path("perfil/excluir/", views.excluir_conta, name="excluir_conta"),
    path("desenvolvimento/testes/", views.painel_testes, name="painel_testes"),
    path("desenvolvimento/testes/executar/", views.executar_testes_pela_interface, name="executar_testes"),
    path("home/", views.home, name="home"),
    path("avancado/", views.advanced_metrics, name="advanced_metrics"),
    path("coleta/", views.coleta_geral, name="coleta_geral"),
    path("coleta/categoria-personalizada/", views.criar_categoria_personalizada_view, name="criar_categoria_personalizada"),
    path("logout/", views.logout_view, name="logout"),

    path(
        "magalu/",
        views.magalu_bot,
        name="magalu_bot"
    ),

    # =====================================================
    # BOT MAGALU
    # =====================================================

    path(
        "magalu/iniciar/",
        views.iniciar_bot_view,
        name="iniciar_bot"
    ),

    path(
        "magalu/pausar/",
        views.pausar_bot_view,
        name="pausar_bot"
    ),

    path(
        "magalu/retomar/",
        views.retomar_bot_view,
        name="retomar_bot"
    ),

    path(
        "magalu/parar/",
        views.parar_bot_view,
        name="parar_bot"
    ),

    path("magalu/status/", views.status_bot_view, name="status_bot"),
    path("dashboard/coleta/controlar/", views.controlar_coleta_dashboard_view, name="controlar_coleta_dashboard"),
    path("magalu/logs/", views.logs_bot_view, name="logs_bot"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("ofertas/", views.ofertas_view, name="ofertas"),
    path("ofertas/templates/", views.templates_oferta_view, name="templates_oferta"),
    path("produtos-quentes/", views.produtos_quentes_view, name="produtos_quentes"),
    path("configuracoes/", views.configuracoes_view, name="configuracoes"),
    path("alertas/<int:alerta_id>/resolver/", views.resolver_alerta_view, name="resolver_alerta"),
    path("ofertas/<int:oferta_id>/enviar/", views.enviar_oferta_view, name="enviar_oferta"),

]