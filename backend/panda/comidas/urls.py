from django.urls import path

from . import views

urlpatterns = [
    path("estimaciones", views.EstimacionesView.as_view()),
    path("comidas", views.ComidasView.as_view()),
    path("comidas/<uuid:comida_id>", views.ComidaDetalleView.as_view()),
    # path("comidas/<uuid:comida_id>/foto", views.ComidaFotoView.as_view()),
    path("comidas/<uuid:comida_id>/items", views.ItemsView.as_view()),
    path("comidas/<uuid:comida_id>/items/<uuid:item_id>", views.ItemDetalleView.as_view()),
    path("comidas/<uuid:comida_id>/correcciones", views.CorreccionesView.as_view()),
]
