from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.shortcuts import redirect, render

from catalogue.models import Formation, StatutFormation
from certificats.models import Certificat
from comptes.models import Role, Utilisateur
from comptes.permissions import role_requis, url_espace
from cours.models import Inscription


@login_required
def index(request):
    return redirect(url_espace(request.user))


@role_requis(Role.APPRENANT)
def apprenant(request):
    inscriptions = request.user.inscriptions.select_related("formation", "formation__categorie")
    return render(request, "tableau_bord/apprenant.html", {"inscriptions": inscriptions})


@role_requis(Role.FORMATEUR)
def formateur(request):
    formations = request.user.formations.select_related("categorie").annotate(nb_inscrits=Count("inscriptions"))
    return render(request, "tableau_bord/formateur.html", {"formations": formations})


@role_requis(Role.ADMINISTRATEUR)
def administrateur(request):
    contexte = {
        "nb_utilisateurs": Utilisateur.objects.count(),
        "nb_formations": Formation.objects.count(),
        "nb_inscriptions": Inscription.objects.count(),
        "nb_certificats": Certificat.objects.count(),
        "a_valider": Formation.objects.filter(statut=StatutFormation.EN_ATTENTE).select_related("formateur", "categorie"),
    }
    return render(request, "tableau_bord/administrateur.html", {**contexte})
