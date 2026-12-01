from django.urls import path

from . import views

app_name = "reports"

urlpatterns = [
    path("", views.report_history, name="history"),
    path("gerar/", views.create_report, name="create"),
    path("<int:report_id>/baixar/", views.download_report, name="download"),
    path("<int:report_id>/tentar-novamente/", views.retry_report_view, name="retry"),
]
