from django.urls import path

from . import views

urlpatterns = [
    path("alimentos", views.AlimentosView.as_view()),
    path("actividades", views.ActividadesView.as_view()),
]
