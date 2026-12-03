from django.urls import path
from . import views

app_name = "affiliate_capture"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("configuracoes/salvar/", views.save_settings, name="save_settings"),
    path("origens/adicionar/", views.add_source, name="add_source"),
    path("origens/<int:source_id>/remover/", views.delete_source, name="delete_source"),
    path("categorias/adicionar/", views.add_category, name="add_category"),
    path("categorias/<int:category_id>/ativar/", views.toggle_category, name="toggle_category"),
    path("destinos/adicionar/", views.add_destination, name="add_destination"),
    path("destinos/<int:destination_id>/remover/", views.delete_destination, name="delete_destination"),
    path("templates/adicionar/", views.add_template, name="add_template"),
    path("templates/<int:template_id>/ativar/", views.toggle_template, name="toggle_template"),
    path("referencias/adicionar/", views.add_reference, name="add_reference"),
    path("referencias/<int:reference_id>/remover/", views.delete_reference, name="delete_reference"),
    path("autenticacao/enviar/", views.submit_auth, name="submit_auth"),
    path("worker/iniciar/", views.start_worker, name="start_worker"),
    path("worker/parar/", views.stop_worker, name="stop_worker"),
    path("worker/repescar/", views.request_replay, name="request_replay"),
    path("api/status/", views.status_json, name="status_json"),
]
