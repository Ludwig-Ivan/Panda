from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView

from panda.comun.salud import health

if settings.ADMIN_REQUIERE_OTP:
    from django_otp.admin import OTPAdminSite

    admin.site.__class__ = OTPAdminSite

admin.site.site_header = "Panda · Administración de catálogos"

urlpatterns = [
    path("health", health),
    path(settings.ADMIN_URL, admin.site.urls),
    path("api/v1/", include("panda.identidad.urls")),
    path("api/v1/", include("panda.catalogos.urls")),
    path("api/v1/", include("panda.estimacion.urls")),
    path("api/v1/", include("panda.comidas.urls")),
]

if settings.DEBUG or settings.ENV == "staging":
    urlpatterns += [
        path("api/schema", SpectacularAPIView.as_view(), name="schema"),
        path("api/docs", SpectacularSwaggerView.as_view(url_name="schema")),
        path("api/redoc", SpectacularRedocView.as_view(url_name="schema")),
    ]

if settings.DEBUG and settings.STORAGE_BACKEND == "local":
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

handler404 = "panda.comun.vistas.no_encontrado"
handler500 = "panda.comun.vistas.error_servidor"
