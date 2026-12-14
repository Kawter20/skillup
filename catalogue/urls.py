from django.urls import path

from . import views

app_name = "catalogue"

urlpatterns = [
    path("parcours/", views.parcours_liste, name="parcours"),
    path("parcours/<int:pk>/", views.parcours_detail, name="parcours_detail"),
    path("<int:pk>/", views.detail, name="detail"),
    path("<int:pk>/couverture/", views.couverture, name="couverture"),
    path("<int:pk>/inscrire/", views.inscrire, name="inscrire"),
]
