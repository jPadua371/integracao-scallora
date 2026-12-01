from django.urls import path
from . import views

app_name = "integrations"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("configuracoes/", views.credentials_settings, name="credentials_settings"),
    path("configuracoes/meta/salvar/", views.save_meta_application, name="save_meta_application"),
    path("configuracoes/meta/<int:application_id>/remover/", views.remove_meta_application, name="remove_meta_application"),
    path("configuracoes/<str:provider>/salvar/", views.save_provider_credentials, name="save_provider_credentials"),
    path("configuracoes/<str:provider>/<int:connection_id>/ativar/", views.toggle_marketplace_account, name="toggle_account"),
    path("configuracoes/<str:provider>/<int:connection_id>/remover/", views.remove_marketplace_account, name="remove_account"),
    path("amazon/conectar/", views.save_amazon_connection, name="amazon_connect"),
    path("oauth/<str:provider>/<int:connection_id>/iniciar/", views.oauth_start, name="oauth_start"),
    path("oauth/<str:provider>/callback/", views.oauth_callback, name="oauth_callback"),
    path("<str:provider>/<int:connection_id>/validar/", views.validate_marketplace_connection, name="validate"),
    path("<str:provider>/<int:connection_id>/desconectar/", views.disconnect_marketplace, name="disconnect"),
    path("magalu/<int:connection_id>/sincronizar-pedidos/", views.sync_magalu_orders, name="magalu_sync"),
    path("historico/previa/", views.historical_import_preview, name="history_preview"),
    path("historico/<int:run_id>/confirmar/", views.historical_import_confirm, name="history_confirm"),
    path("produtos/<int:product_id>/gerar-link-amazon/", views.generate_amazon_affiliate_link, name="generate_amazon_link"),
]
