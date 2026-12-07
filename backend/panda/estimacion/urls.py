from django.urls import path

from . import views

urlpatterns = [
    path("comidas/texto", views.ComidaTextoView.as_view()),
    path("actividad/catalogo", views.ActividadCatalogoView.as_view()),
    path("actividad/calcular", views.ActividadCalculoView.as_view()),
    path("asistente", views.AsistenteView.as_view()),
]
