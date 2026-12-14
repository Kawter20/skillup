from django.urls import path

from . import views

app_name = "formateur"

urlpatterns = [
    path("formations/nouvelle/", views.formation_creer, name="formation_creer"),
    path("formations/<int:pk>/modifier/", views.formation_modifier, name="formation_modifier"),
    path("formations/<int:pk>/soumettre/", views.formation_soumettre, name="formation_soumettre"),
    path("formations/<int:pk>/contenu/", views.contenu, name="contenu"),
    path("formations/<int:pk>/modules/nouveau/", views.module_creer, name="module_creer"),
    path("modules/<int:pk>/modifier/", views.module_modifier, name="module_modifier"),
    path("modules/<int:pk>/supprimer/", views.module_supprimer, name="module_supprimer"),
    path("formations/<int:pk>/lecons/nouvelle/", views.lecon_creer, name="lecon_creer"),
    path("lecons/<int:pk>/modifier/", views.lecon_modifier, name="lecon_modifier"),
    path("lecons/<int:pk>/supprimer/", views.lecon_supprimer, name="lecon_supprimer"),
    path("evaluations/", views.evaluations, name="evaluations"),
    path("quiz/nouveau/", views.quiz_creer, name="quiz_creer"),
    path("quiz/<int:pk>/modifier/", views.quiz_modifier, name="quiz_modifier"),
    path("quiz/<int:pk>/questions/", views.quiz_questions, name="quiz_questions"),
    path("quiz/<int:pk>/publier/", views.quiz_publier, name="quiz_publier"),
    path("quiz/<int:pk>/supprimer/", views.quiz_supprimer, name="quiz_supprimer"),
    path("questions/<int:pk>/supprimer/", views.question_supprimer, name="question_supprimer"),
    path("devoirs/nouveau/", views.devoir_creer, name="devoir_creer"),
    path("devoirs/<int:pk>/modifier/", views.devoir_modifier, name="devoir_modifier"),
    path("devoirs/<int:pk>/publier/", views.devoir_publier, name="devoir_publier"),
    path("devoirs/<int:pk>/supprimer/", views.devoir_supprimer, name="devoir_supprimer"),
    path("corrections/", views.corrections, name="corrections"),
    path("corrections/<int:pk>/", views.correction, name="correction"),
    path("suivi/", views.suivi, name="suivi"),
    path("suivi/<int:pk>/", views.suivi_detail, name="suivi_detail"),
]
