from django.urls import path

from . import views

app_name = "gestion"

urlpatterns = [
    path("utilisateurs/", views.utilisateurs, name="utilisateurs"),
    path("utilisateurs/nouveau/", views.utilisateur_creer, name="utilisateur_creer"),
    path("utilisateurs/<int:pk>/", views.utilisateur_detail, name="utilisateur_detail"),
    path("utilisateurs/<int:pk>/suspendre/", views.utilisateur_suspendre, name="utilisateur_suspendre"),
    path("utilisateurs/<int:pk>/reactiver/", views.utilisateur_reactiver, name="utilisateur_reactiver"),
    path("utilisateurs/<int:pk>/reinitialiser/", views.utilisateur_reinitialiser, name="utilisateur_reinitialiser"),
    path("formations/", views.formations, name="formations"),
    path("formations/<int:pk>/", views.formation_apercu, name="formation_apercu"),
    path("formations/<int:pk>/valider/", views.formation_valider, name="formation_valider"),
    path("formations/<int:pk>/refuser/", views.formation_refuser, name="formation_refuser"),
    path("formations/<int:pk>/archiver/", views.formation_archiver, name="formation_archiver"),
    path("categories/", views.categories, name="categories"),
    path("categories/<int:pk>/modifier/", views.categorie_modifier, name="categorie_modifier"),
    path("categories/<int:pk>/supprimer/", views.categorie_supprimer, name="categorie_supprimer"),
    path("statistiques/", views.statistiques, name="statistiques"),
]
