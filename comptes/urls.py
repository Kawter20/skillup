from django.contrib.auth import views as auth_views
from django.urls import path

from . import views
from .forms import DemandeReinitialisationForm

app_name = "comptes"

urlpatterns = [
    path("connexion/", views.ConnexionView.as_view(), name="connexion"),
    path("deconnexion/", auth_views.LogoutView.as_view(), name="deconnexion"),
    path("inscription/", views.inscription, name="inscription"),
    path("confirmer/<str:jeton>/", views.confirmer_email, name="confirmer_email"),
    path("profil/", views.profil, name="profil"),
    path("mot-de-passe-oublie/", auth_views.PasswordResetView.as_view(
        template_name="comptes/mdp_demande.html", form_class=DemandeReinitialisationForm,
        email_template_name="comptes/mdp_email.txt", subject_template_name="comptes/mdp_sujet.txt",
        success_url="/comptes/mot-de-passe-oublie/envoye/"), name="mdp_demande"),
    path("mot-de-passe-oublie/envoye/", auth_views.PasswordResetDoneView.as_view(template_name="comptes/mdp_envoye.html"), name="mdp_envoye"),
    path("reinitialiser/<uidb64>/<token>/", auth_views.PasswordResetConfirmView.as_view(
        template_name="comptes/mdp_nouveau.html", success_url="/comptes/reinitialiser/termine/"), name="password_reset_confirm"),
    path("reinitialiser/termine/", auth_views.PasswordResetCompleteView.as_view(template_name="comptes/mdp_termine.html"), name="mdp_termine"),
]
