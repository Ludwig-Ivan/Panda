from django.urls import path

from . import views

urlpatterns = [
    path("estimaciones", views.EstimacionesView.as_view()),
    path("comidas", views.ComidasView.as_view()),
    path("comidas/<uuid:comida_id>", views.ComidaDetalleView.as_view()),
]
