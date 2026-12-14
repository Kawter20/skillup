from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.core import signing
from django.core.mail import send_mail
from django.shortcuts import redirect, render
from django.urls import reverse
from django.conf import settings

from .forms import ConnexionForm, InscriptionForm, ProfilForm
from .models import Utilisateur
from .permissions import url_espace

SEL_CONFIRMATION = "confirmation-email"


class ConnexionView(auth_views.LoginView):
    template_name = "comptes/connexion.html"
    authentication_form = ConnexionForm
    redirect_authenticated_user = True

    def get_success_url(self):
        # Une seule connexion pour les trois rôles : redirection selon le rôle du compte.
        return self.get_redirect_url() or url_espace(self.request.user)


def _envoyer_confirmation(request, utilisateur):
    jeton = signing.dumps(utilisateur.pk, salt=SEL_CONFIRMATION)
    lien = request.build_absolute_uri(reverse("comptes:confirmer_email", args=[jeton]))
    send_mail(
        "SkillUp : confirmez votre email",
        f"Bonjour {utilisateur.prenom},\n\nPour activer votre compte, cliquez sur ce lien :\n{lien}\n\nL'équipe SkillUp",
        settings.DEFAULT_FROM_EMAIL,
        [utilisateur.email],
    )


def inscription(request):
    if request.user.is_authenticated:
        return redirect(url_espace(request.user))
    form = InscriptionForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        utilisateur = form.save()
        _envoyer_confirmation(request, utilisateur)
        return render(request, "comptes/compte_cree.html", {"email": utilisateur.email})
    return render(request, "comptes/inscription.html", {"form": form})


def confirmer_email(request, jeton):
    try:
        pk = signing.loads(jeton, salt=SEL_CONFIRMATION, max_age=settings.CONFIRMATION_EMAIL_MAX_AGE)
        utilisateur = Utilisateur.objects.get(pk=pk)
    except (signing.BadSignature, Utilisateur.DoesNotExist):
        return render(request, "comptes/confirmation_echec.html", status=400)
    if not utilisateur.email_verifie:
        utilisateur.email_verifie = True
        utilisateur.save(update_fields=["email_verifie"])
    messages.success(request, "Votre email est confirmé. Vous pouvez vous connecter.")
    return redirect("comptes:connexion")


@login_required
def profil(request):
    form = ProfilForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Modifications enregistrées.")
        return redirect("comptes:profil")
    return render(request, "comptes/profil.html", {"form": form})


def acces_refuse(request, exception=None):
    return render(request, "403.html", status=403)


def page_introuvable(request, exception=None):
    return render(request, "404.html", status=404)
