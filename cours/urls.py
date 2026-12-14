from django.urls import path

from . import views

app_name = "cours"

urlpatterns = [
    path("mes-formations/", views.mes_formations, name="mes_formations"),
    path("inscription/<int:pk>/suivi/", views.suivi, name="suivi"),
    path("inscription/<int:pk>/continuer/", views.continuer, name="continuer"),
    path("inscription/<int:pk>/lecon/<int:lecon_id>/", views.lecon, name="lecon"),
    path("inscription/<int:pk>/lecon/<int:lecon_id>/terminer/", views.terminer_lecon, name="terminer_lecon"),
    path("inscription/<int:pk>/abandonner/", views.abandonner, name="abandonner"),
    path("inscription/<int:pk>/reinscrire/", views.reinscrire, name="reinscrire"),
]
