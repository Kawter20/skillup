from django.urls import path

from . import views

app_name = "tableau_bord"

urlpatterns = [
    path("", views.index, name="index"),
    path("apprenant/", views.apprenant, name="apprenant"),
    path("formateur/", views.formateur, name="formateur"),
    path("administrateur/", views.administrateur, name="administrateur"),
]
