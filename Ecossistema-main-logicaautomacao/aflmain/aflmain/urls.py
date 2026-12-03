from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static


urlpatterns = [

    path(
        "admin/",
        admin.site.urls
    ),

    path("trafego-pago/", include("ads_manager.urls")),
    path("ltv/", include("ltv.urls", namespace="ltv")),
    path("cpa/", include("cpa.urls", namespace="cpa")),
    path("roi/", include("financeiro.urls", namespace="roi")),
    path("integracoes/", include("integrations.urls", namespace="integrations")),
    path("captura-afiliados/", include("affiliate_capture.urls", namespace="affiliate_capture")),
    path("notificacoes/", include("notifications.urls", namespace="notifications")),
    path("relatorios/", include("reports.urls", namespace="reports")),
    path(
        "",
        include("core.urls")
    ),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
