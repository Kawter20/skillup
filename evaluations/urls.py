from django.urls import path

from . import views

app_name = "evaluations"

urlpatterns = [
    path("quiz/<int:quiz_id>/", views.passer_quiz, name="passer_quiz"),
    path("resultat/<int:pk>/", views.resultat_quiz, name="resultat_quiz"),
    path("devoirs/", views.devoirs, name="devoirs"),
    path("devoirs/<int:pk>/", views.devoir_detail, name="devoir_detail"),
    path("devoirs/<int:pk>/sujet/", views.telecharger_sujet, name="telecharger_sujet"),
    path("remises/<int:pk>/telecharger/", views.telecharger_remise, name="telecharger_remise"),
    path("resultats/", views.resultats, name="resultats"),
]
