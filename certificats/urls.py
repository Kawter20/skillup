from django.urls import path

from . import views

app_name = "certificats"

urlpatterns = [
    path("", views.mes_certificats, name="mes_certificats"),
    path("<int:pk>/pdf/", views.telecharger, name="telecharger"),
    path("verifier/", views.verifier, name="verifier"),
]
