import mimetypes

from django.contrib import messages
from django.db.models import Prefetch
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from comptes.models import Role
from comptes.permissions import role_requis
from cours.models import Inscription

from .models import Categorie, Formation, Niveau, Parcours, ParcoursFormation, StatutFormation


def accueil(request):
    """Page d'accueil et catalogue : formations publiées, avec recherche et filtres."""
    formations = Formation.objects.filter(statut=StatutFormation.PUBLIEE).select_related("categorie", "formateur")
    q = request.GET.get("q", "").strip()
    categorie = request.GET.get("categorie", "")
    niveau = request.GET.get("niveau", "")
    if q:
        formations = formations.filter(titre__icontains=q) | formations.filter(description__icontains=q)
    if categorie.isdigit():
        formations = formations.filter(categorie_id=int(categorie))
    if niveau in Niveau.values:
        formations = formations.filter(niveau=niveau)
    contexte = {
        "formations": formations.distinct(),
        "categories": Categorie.objects.all(),
        "niveaux": Niveau.choices,
        "q": q,
        "categorie_choisie": categorie,
        "niveau_choisi": niveau,
    }
    return render(request, "accueil.html", contexte)


def detail(request, pk):
    formation = get_object_or_404(
        Formation.objects.select_related("categorie", "formateur").prefetch_related("modules__lecons"),
        pk=pk, statut=StatutFormation.PUBLIEE,
    )
    inscription = None
    if request.user.is_authenticated and request.user.role == Role.APPRENANT:
        inscription = Inscription.objects.filter(apprenant=request.user, formation=formation).first()
    return render(request, "catalogue/detail.html", {"formation": formation, "inscription": inscription})


@role_requis(Role.APPRENANT)
@require_POST
def inscrire(request, pk):
    formation = get_object_or_404(Formation, pk=pk, statut=StatutFormation.PUBLIEE)
    # get_or_create gère aussi le cas de deux clics simultanés (contrainte d'unicité en base)
    _, cree = Inscription.objects.get_or_create(apprenant=request.user, formation=formation)
    if cree:
        messages.success(request, f"Inscription confirmée : « {formation.titre} ».")
    else:
        messages.info(request, "Vous êtes déjà inscrit à cette formation.")
    return redirect("tableau_bord:apprenant")


def parcours_liste(request):
    publiees = ParcoursFormation.objects.filter(formation__statut=StatutFormation.PUBLIEE).select_related("formation").order_by("ordre")
    parcours = Parcours.objects.prefetch_related(Prefetch("parcoursformation_set", queryset=publiees, to_attr="etapes"))
    return render(request, "catalogue/parcours_liste.html", {"parcours": [p for p in parcours if p.etapes]})


def parcours_detail(request, pk):
    parcours = get_object_or_404(Parcours, pk=pk)
    etapes = parcours.parcoursformation_set.filter(formation__statut=StatutFormation.PUBLIEE).select_related("formation", "formation__categorie").order_by("ordre")
    if not etapes:
        raise Http404
    return render(request, "catalogue/parcours_detail.html", {"parcours": parcours, "etapes": etapes, "duree_totale": sum(e.formation.duree for e in etapes)})


def couverture(request, pk):
    """Image de couverture d'une formation. Publique pour une formation publiée ; sinon réservée à
    son formateur, aux administrateurs et aux apprenants inscrits."""
    formation = get_object_or_404(Formation, pk=pk)
    publiee = formation.statut == StatutFormation.PUBLIEE
    visible = publiee
    utilisateur = request.user
    if not visible and utilisateur.is_authenticated:
        visible = (utilisateur.role == Role.ADMINISTRATEUR or formation.formateur_id == utilisateur.id
                   or Inscription.objects.filter(apprenant=utilisateur, formation=formation).exists())
    if not visible or not formation.image:
        raise Http404
    try:
        fichier = formation.image.open("rb")
    except (FileNotFoundError, ValueError):
        raise Http404
    reponse = FileResponse(fichier, content_type=mimetypes.guess_type(formation.image.name)[0] or "application/octet-stream")
    reponse["Cache-Control"] = ("public" if publiee else "private") + ", max-age=300"
    return reponse
