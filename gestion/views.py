from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from catalogue.models import Categorie, Formation, StatutFormation
from certificats.models import Certificat
from comptes.forms import DemandeReinitialisationForm
from comptes.models import Role, StatutUtilisateur, Utilisateur
from comptes.permissions import role_requis
from cours.models import Inscription
from evaluations.models import ResultatQuiz
from messagerie.models import Notification, TypeNotification

from .forms import CategorieForm, RefusForm, UtilisateurCreationForm, UtilisateurEditionForm

admin_requis = role_requis(Role.ADMINISTRATEUR)


def _formulaire(request, form, titre, bouton, annuler):
    return render(request, "gestion/formulaire.html", {"form": form, "titre": titre, "bouton": bouton, "annuler": annuler})


def _confirmation(request, question, explication, annuler, bouton="Confirmer"):
    return render(request, "gestion/confirmation.html", {"question": question, "explication": explication, "annuler": annuler, "bouton": bouton})


# ------------------------------------------------------------------ utilisateurs
@admin_requis
def utilisateurs(request):
    q, role, statut = request.GET.get("q", "").strip(), request.GET.get("role", ""), request.GET.get("statut", "")
    liste = Utilisateur.objects.all().order_by("nom", "prenom")
    if q:
        liste = liste.filter(Q(nom__icontains=q) | Q(prenom__icontains=q) | Q(email__icontains=q))
    if role in Role.values:
        liste = liste.filter(role=role)
    if statut in StatutUtilisateur.values:
        liste = liste.filter(statut=statut)
    page = Paginator(liste, 15).get_page(request.GET.get("page"))
    parametres = "&".join(f"{k}={v}" for k, v in (("q", q), ("role", role), ("statut", statut)) if v)
    return render(request, "gestion/utilisateurs.html", {"page": page, "q": q, "role_choisi": role, "statut_choisi": statut, "roles": Role.choices, "statuts": StatutUtilisateur.choices, "parametres": parametres})


@admin_requis
def utilisateur_creer(request):
    form = UtilisateurCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        utilisateur = form.save()
        messages.success(request, f"Compte créé pour {utilisateur.nom_complet}.")
        return redirect("gestion:utilisateurs")
    return _formulaire(request, form, "Nouvel utilisateur", "Créer le compte", "/gestion/utilisateurs/")


@admin_requis
def utilisateur_detail(request, pk):
    utilisateur = get_object_or_404(Utilisateur, pk=pk)
    form = UtilisateurEditionForm(request.POST or None, instance=utilisateur, courant=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Utilisateur modifié.")
        return redirect("gestion:utilisateur_detail", pk=pk)
    inscriptions = utilisateur.inscriptions.select_related("formation") if utilisateur.role == Role.APPRENANT else []
    formations = utilisateur.formations.all() if utilisateur.role == Role.FORMATEUR else []
    return render(request, "gestion/utilisateur_detail.html", {"cible": utilisateur, "form": form, "inscriptions": inscriptions, "formations": formations, "est_moi": utilisateur.pk == request.user.pk})


@admin_requis
def utilisateur_suspendre(request, pk):
    utilisateur = get_object_or_404(Utilisateur, pk=pk)
    if utilisateur.pk == request.user.pk:
        messages.error(request, "Vous ne pouvez pas suspendre votre propre compte.")
        return redirect("gestion:utilisateur_detail", pk=pk)
    if request.method == "POST":
        utilisateur.statut = StatutUtilisateur.SUSPENDU
        utilisateur.save(update_fields=["statut"])
        messages.success(request, f"{utilisateur.nom_complet} est suspendu : il ne peut plus se connecter.")
        return redirect("gestion:utilisateurs")
    return _confirmation(request, f"Suspendre {utilisateur.nom_complet} ?", "Il ne pourra plus se connecter tant que le compte est suspendu. Ses données sont conservées.", f"/gestion/utilisateurs/{pk}/", "Suspendre")


@admin_requis
@require_POST
def utilisateur_reactiver(request, pk):
    utilisateur = get_object_or_404(Utilisateur, pk=pk)
    utilisateur.statut = StatutUtilisateur.ACTIF
    utilisateur.save(update_fields=["statut"])
    messages.success(request, f"{utilisateur.nom_complet} est de nouveau actif.")
    return redirect("gestion:utilisateurs")


@admin_requis
@require_POST
def utilisateur_reinitialiser(request, pk):
    utilisateur = get_object_or_404(Utilisateur, pk=pk)
    formulaire = DemandeReinitialisationForm({"email": utilisateur.email})
    if formulaire.is_valid():
        formulaire.save(request=request, email_template_name="comptes/mdp_email.txt", subject_template_name="comptes/mdp_sujet.txt")
    messages.success(request, f"Un lien de réinitialisation a été envoyé à {utilisateur.email}.")
    return redirect("gestion:utilisateur_detail", pk=pk)


# ------------------------------------------------------------------ validation des formations
@admin_requis
def formations(request):
    base = Formation.objects.select_related("formateur", "categorie")
    return render(request, "gestion/formations.html", {
        "en_attente": base.filter(statut=StatutFormation.EN_ATTENTE),
        "publiees": base.filter(statut=StatutFormation.PUBLIEE),
        "archivees": base.filter(statut=StatutFormation.ARCHIVEE),
    })


@admin_requis
def formation_apercu(request, pk):
    formation = get_object_or_404(Formation.objects.select_related("formateur", "categorie").prefetch_related("modules__lecons", "modules__quiz", "modules__devoirs", "quiz"), pk=pk)
    if formation.statut == StatutFormation.BROUILLON:
        raise Http404  # un brouillon n'est visible que de son formateur
    examens = [q for q in formation.quiz.all() if q.type_quiz == "EXAMEN_FINAL"]
    return render(request, "gestion/apercu.html", {"formation": formation, "examens": examens, "form": RefusForm()})


@admin_requis
@require_POST
def formation_valider(request, pk):
    formation = get_object_or_404(Formation, pk=pk)
    try:
        formation.publier()
    except ValueError as erreur:
        messages.error(request, str(erreur))
    else:
        Notification.creer(formation.formateur, TypeNotification.FORMATION_VALIDEE, f"Votre formation « {formation.titre} » est publiée")
        messages.success(request, f"« {formation.titre} » est publiée.")
    return redirect("gestion:formations")


@admin_requis
@require_POST
def formation_refuser(request, pk):
    formation = get_object_or_404(Formation, pk=pk)
    form = RefusForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Le motif du refus est obligatoire.")
        return redirect("gestion:formation_apercu", pk=pk)
    try:
        formation.refuser(form.cleaned_data["motif"])
    except ValueError as erreur:
        messages.error(request, str(erreur))
        return redirect("gestion:formations")
    Notification.creer(formation.formateur, TypeNotification.FORMATION_REFUSEE, f"« {formation.titre} » a été refusée : {form.cleaned_data['motif'][:150]}")
    messages.info(request, f"« {formation.titre} » est refusée et renvoyée en brouillon.")
    return redirect("gestion:formations")


@admin_requis
@require_POST
def formation_archiver(request, pk):
    formation = get_object_or_404(Formation, pk=pk)
    try:
        formation.archiver()
    except ValueError as erreur:
        messages.error(request, str(erreur))
    else:
        messages.success(request, f"« {formation.titre} » est archivée : elle n'apparaît plus dans le catalogue.")
    return redirect("gestion:formations")


# ------------------------------------------------------------------ catégories
@admin_requis
def categories(request):
    form = CategorieForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Catégorie ajoutée.")
        return redirect("gestion:categories")
    return render(request, "gestion/categories.html", {"categories": Categorie.objects.annotate(nb=Count("formations")), "form": form})


@admin_requis
def categorie_modifier(request, pk):
    categorie = get_object_or_404(Categorie, pk=pk)
    form = CategorieForm(request.POST or None, instance=categorie)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Catégorie modifiée.")
        return redirect("gestion:categories")
    return _formulaire(request, form, "Modifier la catégorie", "Enregistrer", "/gestion/categories/")


@admin_requis
def categorie_supprimer(request, pk):
    categorie = get_object_or_404(Categorie, pk=pk)
    if request.method == "POST":
        if categorie.formations.exists():
            messages.error(request, "Cette catégorie contient des formations : déplacez-les avant de la supprimer.")
        else:
            categorie.delete()
            messages.success(request, "Catégorie supprimée.")
        return redirect("gestion:categories")
    return _confirmation(request, f"Supprimer la catégorie « {categorie.nom} » ?", "Les formations rattachées devront d'abord être déplacées vers une autre catégorie.", "/gestion/categories/", "Supprimer")


# ------------------------------------------------------------------ statistiques
@admin_requis
def statistiques(request):
    par_formation = list(Formation.objects.filter(statut=StatutFormation.PUBLIEE).annotate(nb=Count("inscriptions")).order_by("-nb", "titre"))
    maximum = max([f.nb for f in par_formation], default=0)
    for f in par_formation:
        f.largeur = int(100 * f.nb / maximum) if maximum else 0
    total_quiz = ResultatQuiz.objects.count()
    reussis = ResultatQuiz.objects.filter(reussi=True).count()
    return render(request, "gestion/statistiques.html", {
        "nb_utilisateurs": Utilisateur.objects.count(),
        "par_role": [(libelle, Utilisateur.objects.filter(role=valeur).count()) for valeur, libelle in Role.choices],
        "nb_inscriptions": Inscription.objects.count(),
        "nb_certificats": Certificat.objects.count(),
        "taux_reussite": round(100 * reussis / total_quiz) if total_quiz else None,
        "par_formation": par_formation,
        "par_statut": [(libelle, Formation.objects.filter(statut=valeur).count()) for valeur, libelle in StatutFormation.choices],
    })
