from django.contrib import admin
from django.urls import include, path

from catalogue import views as catalogue_views

handler403 = "comptes.views.acces_refuse"
handler404 = "comptes.views.page_introuvable"

urlpatterns = [
    path("", catalogue_views.accueil, name="accueil"),
    path("admin/", admin.site.urls),
    path("comptes/", include("comptes.urls")),
    path("catalogue/", include("catalogue.urls")),
    path("cours/", include("cours.urls")),
    path("evaluations/", include("evaluations.urls")),
    path("certificats/", include("certificats.urls")),
    path("messagerie/", include("messagerie.urls")),
    path("formateur/", include("formateur.urls")),
    path("gestion/", include("gestion.urls")),
    path("espace/", include("tableau_bord.urls")),
    path("", include("pages.urls")),
]
