from django.contrib import messages
from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from catalogue.models import Formation, StatutFormation
from comptes.models import Role, Utilisateur
from comptes.permissions import role_requis
from cours.models import Inscription, Lecon, Module
from evaluations.models import Devoir, Question, Quiz, Remise, Reponse, ResultatQuiz, StatutEvaluation, TypeQuiz
from messagerie.models import Notification, TypeNotification

from .forms import CorrectionForm, DevoirForm, FormationForm, LeconForm, ModuleForm, QuestionForm, QuizForm

formateur_requis = role_requis(Role.FORMATEUR)


# ------------------------------------------------------------------ outils
def _formation(request, pk):
    return get_object_or_404(Formation.objects.select_related("categorie"), pk=pk, formateur=request.user)


def _contenu_modifiable(formation):
    """Le contenu se modifie en brouillon ou une fois publié (pas pendant la validation, ni archivé)."""
    return formation.statut in (StatutFormation.BROUILLON, StatutFormation.PUBLIEE)


def _verrou(request, formation):
    if not _contenu_modifiable(formation):
        messages.warning(request, "Cette formation n'est pas modifiable dans son état actuel (en validation ou archivée).")
        return redirect("formateur:contenu", pk=formation.pk)
    return None


def _formulaire(request, form, titre, bouton, annuler, multipart=False):
    return render(request, "formateur/formulaire.html", {"form": form, "titre": titre, "bouton": bouton, "annuler": annuler, "multipart": multipart})


def _confirmation(request, question, explication, annuler, bouton="Supprimer"):
    return render(request, "formateur/confirmation.html", {"question": question, "explication": explication, "annuler": annuler, "bouton": bouton})


# ------------------------------------------------------------------ formations
@formateur_requis
def formation_creer(request):
    form = FormationForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        formation = form.save(commit=False)
        formation.formateur = request.user
        formation.save()
        messages.success(request, "Formation créée en brouillon. Ajoutez maintenant ses modules et leçons.")
        return redirect("formateur:contenu", pk=formation.pk)
    return _formulaire(request, form, "Nouvelle formation", "Enregistrer le brouillon", "/espace/formateur/", multipart=True)


@formateur_requis
def formation_modifier(request, pk):
    formation = _formation(request, pk)
    if not _contenu_modifiable(formation):
        messages.warning(request, "Cette formation ne peut pas être modifiée pendant sa validation ou une fois archivée.")
        return redirect("formateur:contenu", pk=pk)
    form = FormationForm(request.POST or None, request.FILES or None, instance=formation)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Formation enregistrée.")
        return redirect("formateur:contenu", pk=pk)
    return _formulaire(request, form, f"Modifier : {formation.titre}", "Enregistrer", f"/formateur/formations/{pk}/contenu/", multipart=True)


@formateur_requis
@require_POST
def formation_soumettre(request, pk):
    formation = _formation(request, pk)
    if not Lecon.objects.filter(module__formation=formation).exists():
        messages.error(request, "Ajoutez au moins un module avec une leçon avant de soumettre la formation.")
        return redirect("formateur:contenu", pk=pk)
    try:
        formation.soumettre()
    except ValueError as erreur:
        messages.error(request, str(erreur))
    else:
        for admin in Utilisateur.objects.filter(role=Role.ADMINISTRATEUR, statut="ACTIF"):
            Notification.creer(admin, TypeNotification.FORMATION_A_VALIDER, f"« {formation.titre} » attend votre validation")
        messages.success(request, "Formation soumise : un administrateur va la valider.")
    return redirect("tableau_bord:formateur")


@formateur_requis
def contenu(request, pk):
    formation = _formation(request, pk)
    modules = formation.modules.prefetch_related("lecons", "quiz", "devoirs")
    return render(request, "formateur/contenu.html", {"formation": formation, "modules": modules, "modifiable": _contenu_modifiable(formation)})


# ------------------------------------------------------------------ modules et leçons
@formateur_requis
def module_creer(request, pk):
    formation = _formation(request, pk)
    if (retour := _verrou(request, formation)):
        return retour
    form = ModuleForm(request.POST or None, formation=formation)
    if request.method == "POST" and form.is_valid():
        module = form.save(commit=False)
        module.formation = formation
        module.save()
        messages.success(request, "Module ajouté.")
        return redirect("formateur:contenu", pk=pk)
    return _formulaire(request, form, "Nouveau module", "Ajouter", f"/formateur/formations/{pk}/contenu/")


@formateur_requis
def module_modifier(request, pk):
    module = get_object_or_404(Module.objects.select_related("formation"), pk=pk, formation__formateur=request.user)
    if (retour := _verrou(request, module.formation)):
        return retour
    form = ModuleForm(request.POST or None, instance=module, formation=module.formation)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Module modifié.")
        return redirect("formateur:contenu", pk=module.formation_id)
    return _formulaire(request, form, "Modifier le module", "Enregistrer", f"/formateur/formations/{module.formation_id}/contenu/")


@formateur_requis
def module_supprimer(request, pk):
    module = get_object_or_404(Module.objects.select_related("formation"), pk=pk, formation__formateur=request.user)
    if (retour := _verrou(request, module.formation)):
        return retour
    retour_url = f"/formateur/formations/{module.formation_id}/contenu/"
    if request.method == "POST":
        if Remise.objects.filter(devoir__module=module).exists():
            messages.error(request, "Ce module contient des devoirs déjà rendus : il ne peut pas être supprimé.")
        else:
            module.delete()
            messages.success(request, "Module supprimé avec ses leçons et évaluations.")
        return redirect(retour_url)
    return _confirmation(request, f"Supprimer le module « {module.titre} » ?", "Ses leçons, quiz et devoirs seront aussi supprimés.", retour_url)


@formateur_requis
def lecon_creer(request, pk):
    formation = _formation(request, pk)
    if (retour := _verrou(request, formation)):
        return retour
    if not formation.modules.exists():
        messages.warning(request, "Créez d'abord un module.")
        return redirect("formateur:contenu", pk=pk)
    initial = {}
    module_id = request.GET.get("module", "")
    if module_id.isdigit() and formation.modules.filter(pk=module_id).exists():
        module = formation.modules.get(pk=module_id)
        initial = {"module": module, "ordre": (module.lecons.order_by("-ordre").values_list("ordre", flat=True).first() or 0) + 1}
    form = LeconForm(request.POST or None, formation=formation, initial=initial)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Leçon ajoutée.")
        return redirect("formateur:contenu", pk=pk)
    return _formulaire(request, form, "Nouvelle leçon", "Ajouter", f"/formateur/formations/{pk}/contenu/")


@formateur_requis
def lecon_modifier(request, pk):
    lecon = get_object_or_404(Lecon.objects.select_related("module__formation"), pk=pk, module__formation__formateur=request.user)
    formation = lecon.module.formation
    if (retour := _verrou(request, formation)):
        return retour
    form = LeconForm(request.POST or None, instance=lecon, formation=formation)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Leçon modifiée.")
        return redirect("formateur:contenu", pk=formation.pk)
    return _formulaire(request, form, "Modifier la leçon", "Enregistrer", f"/formateur/formations/{formation.pk}/contenu/")


@formateur_requis
def lecon_supprimer(request, pk):
    lecon = get_object_or_404(Lecon.objects.select_related("module__formation"), pk=pk, module__formation__formateur=request.user)
    formation = lecon.module.formation
    if (retour := _verrou(request, formation)):
        return retour
    retour_url = f"/formateur/formations/{formation.pk}/contenu/"
    if request.method == "POST":
        lecon.delete()
        for inscription in formation.inscriptions.all():
            inscription.recalculer_progression()
        messages.success(request, "Leçon supprimée.")
        return redirect(retour_url)
    return _confirmation(request, f"Supprimer la leçon « {lecon.titre} » ?", "Cette action est définitive.", retour_url)


# ------------------------------------------------------------------ évaluations
@formateur_requis
def evaluations(request):
    type_filtre = request.GET.get("type", "")
    quiz = Quiz.objects.filter(formation__formateur=request.user).select_related("formation", "module").annotate(nb_questions=Count("questions"))
    devoirs = Devoir.objects.filter(module__formation__formateur=request.user).select_related("module__formation").annotate(nb_remises=Count("remises"), a_corriger=Count("remises", filter=Q(remises__note__isnull=True)))
    if type_filtre == "quiz":
        quiz, devoirs = quiz.filter(type_quiz=TypeQuiz.MODULE), devoirs.none()
    elif type_filtre == "examen":
        quiz, devoirs = quiz.filter(type_quiz=TypeQuiz.EXAMEN_FINAL), devoirs.none()
    elif type_filtre == "devoir":
        quiz = quiz.none()
    formations = request.user.formations.exclude(statut=StatutFormation.ARCHIVEE)
    return render(request, "formateur/evaluations.html", {"quiz": quiz, "devoirs": devoirs, "type_filtre": type_filtre, "formations": formations})


def _formation_pour_creation(request):
    """Formation visée par un « + Nouveau quiz / devoir » : paramètre ?formation=, ou ?module=."""
    module_id, formation_id = request.GET.get("module", ""), request.GET.get("formation", "")
    if module_id.isdigit():
        module = get_object_or_404(Module.objects.select_related("formation"), pk=module_id, formation__formateur=request.user)
        return module.formation, module
    if formation_id.isdigit():
        return _formation(request, formation_id), None
    return None, None


@formateur_requis
def quiz_creer(request):
    formation, module = _formation_pour_creation(request)
    if formation is None:
        messages.info(request, "Choisissez d'abord la formation concernée.")
        return redirect("formateur:evaluations")
    if (retour := _verrou(request, formation)):
        return retour
    form = QuizForm(request.POST or None, formation=formation, initial={"module": module})
    if request.method == "POST" and form.is_valid():
        quiz = form.save()
        messages.success(request, "Quiz enregistré en brouillon. Ajoutez maintenant ses questions.")
        return redirect("formateur:quiz_questions", pk=quiz.pk)
    return _formulaire(request, form, f"Nouveau quiz : {formation.titre}", "Enregistrer", "/formateur/evaluations/")


def _quiz(request, pk):
    return get_object_or_404(Quiz.objects.select_related("formation", "module"), pk=pk, formation__formateur=request.user)


@formateur_requis
def quiz_modifier(request, pk):
    quiz = _quiz(request, pk)
    if (retour := _verrou(request, quiz.formation)):
        return retour
    form = QuizForm(request.POST or None, instance=quiz, formation=quiz.formation)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Quiz modifié.")
        return redirect("formateur:quiz_questions", pk=pk)
    return _formulaire(request, form, "Modifier le quiz", "Enregistrer", f"/formateur/quiz/{pk}/questions/")


@formateur_requis
def quiz_questions(request, pk):
    quiz = _quiz(request, pk)
    form = QuestionForm(request.POST or None)
    if request.method == "POST":
        if (retour := _verrou(request, quiz.formation)):
            return retour
        if form.is_valid():
            question = Question.objects.create(quiz=quiz, enonce=form.cleaned_data["enonce"])
            for texte, juste in form.reponses():
                Reponse.objects.create(question=question, texte=texte, est_correcte=juste)
            messages.success(request, "Question ajoutée.")
            return redirect("formateur:quiz_questions", pk=pk)
    return render(request, "formateur/quiz_questions.html", {"quiz": quiz, "questions": quiz.questions.prefetch_related("reponses"), "form": form})


@formateur_requis
def question_supprimer(request, pk):
    question = get_object_or_404(Question.objects.select_related("quiz__formation"), pk=pk, quiz__formation__formateur=request.user)
    retour_url = f"/formateur/quiz/{question.quiz_id}/questions/"
    if request.method == "POST":
        question.delete()
        messages.success(request, "Question supprimée.")
        return redirect(retour_url)
    return _confirmation(request, "Supprimer cette question ?", question.enonce[:120], retour_url)


@formateur_requis
@require_POST
def quiz_publier(request, pk):
    quiz = _quiz(request, pk)
    if quiz.statut == StatutEvaluation.PUBLIE:
        quiz.statut = StatutEvaluation.BROUILLON
        messages.info(request, "Quiz repassé en brouillon : il n'est plus visible des apprenants.")
    elif not quiz.questions.exists():
        messages.error(request, "Ajoutez au moins une question avant de publier.")
        return redirect("formateur:quiz_questions", pk=pk)
    else:
        quiz.statut = StatutEvaluation.PUBLIE
        messages.success(request, "Quiz publié : il est visible des apprenants inscrits.")
    quiz.save(update_fields=["statut"])
    return redirect("formateur:evaluations")


@formateur_requis
def quiz_supprimer(request, pk):
    quiz = _quiz(request, pk)
    if request.method == "POST":
        quiz.delete()
        messages.success(request, "Quiz supprimé.")
        return redirect("formateur:evaluations")
    return _confirmation(request, f"Supprimer « {quiz.titre} » ?", "Les questions et les résultats des apprenants seront aussi supprimés.", "/formateur/evaluations/")


@formateur_requis
def devoir_creer(request):
    formation, module = _formation_pour_creation(request)
    if formation is None:
        messages.info(request, "Choisissez d'abord la formation concernée.")
        return redirect("formateur:evaluations")
    if (retour := _verrou(request, formation)):
        return retour
    form = DevoirForm(request.POST or None, request.FILES or None, formation=formation, initial={"module": module})
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Devoir enregistré en brouillon.")
        return redirect("formateur:evaluations")
    return _formulaire(request, form, f"Nouveau devoir : {formation.titre}", "Enregistrer", "/formateur/evaluations/", multipart=True)


def _devoir(request, pk):
    return get_object_or_404(Devoir.objects.select_related("module__formation"), pk=pk, module__formation__formateur=request.user)


@formateur_requis
def devoir_modifier(request, pk):
    devoir = _devoir(request, pk)
    if (retour := _verrou(request, devoir.module.formation)):
        return retour
    form = DevoirForm(request.POST or None, request.FILES or None, instance=devoir, formation=devoir.module.formation)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Devoir modifié.")
        return redirect("formateur:evaluations")
    return _formulaire(request, form, "Modifier le devoir", "Enregistrer", "/formateur/evaluations/", multipart=True)


@formateur_requis
@require_POST
def devoir_publier(request, pk):
    devoir = _devoir(request, pk)
    devoir.statut = StatutEvaluation.BROUILLON if devoir.statut == StatutEvaluation.PUBLIE else StatutEvaluation.PUBLIE
    devoir.save(update_fields=["statut"])
    messages.success(request, "Devoir publié." if devoir.statut == StatutEvaluation.PUBLIE else "Devoir repassé en brouillon.")
    return redirect("formateur:evaluations")


@formateur_requis
def devoir_supprimer(request, pk):
    devoir = _devoir(request, pk)
    if request.method == "POST":
        if devoir.remises.exists():
            messages.error(request, "Des apprenants ont déjà rendu ce devoir : il ne peut pas être supprimé.")
        else:
            devoir.delete()
            messages.success(request, "Devoir supprimé.")
        return redirect("formateur:evaluations")
    return _confirmation(request, f"Supprimer « {devoir.titre} » ?", "Cette action est définitive.", "/formateur/evaluations/")


# ------------------------------------------------------------------ corrections
@formateur_requis
def corrections(request):
    remises = Remise.objects.filter(devoir__module__formation__formateur=request.user).select_related("devoir", "apprenant", "devoir__module__formation").order_by("date_remise")
    filtre = request.GET.get("statut", "a_corriger")
    if filtre == "a_corriger":
        remises = remises.filter(note__isnull=True)
    elif filtre == "corrigees":
        remises = remises.filter(note__isnull=False)
    return render(request, "formateur/corrections.html", {"remises": remises, "filtre": filtre})


@formateur_requis
def correction(request, pk):
    remise = get_object_or_404(Remise.objects.select_related("devoir__module__formation", "apprenant"), pk=pk, devoir__module__formation__formateur=request.user)
    form = CorrectionForm(request.POST or None, instance=remise)
    if request.method == "POST" and form.is_valid():
        form.save()
        Notification.creer(remise.apprenant, TypeNotification.DEVOIR_NOTE, f"Votre devoir « {remise.devoir.titre} » a été noté")
        messages.success(request, "Correction enregistrée : l'apprenant est prévenu.")
        return redirect("formateur:corrections")
    return render(request, "formateur/correction.html", {"remise": remise, "form": form})


# ------------------------------------------------------------------ suivi des apprenants
@formateur_requis
def suivi(request):
    inscriptions = Inscription.objects.filter(formation__formateur=request.user).select_related("apprenant", "formation")
    formation_id, q = request.GET.get("formation", ""), request.GET.get("q", "").strip()
    if formation_id.isdigit():
        inscriptions = inscriptions.filter(formation_id=int(formation_id))
    if q:
        inscriptions = inscriptions.filter(Q(apprenant__nom__icontains=q) | Q(apprenant__prenom__icontains=q))
    lignes = []
    for i in inscriptions:
        moyenne = ResultatQuiz.objects.filter(apprenant=i.apprenant, quiz__formation=i.formation).aggregate(m=Avg("note"))["m"]
        lignes.append({"inscription": i, "moyenne": moyenne})
    stats = {
        "total": len(lignes),
        "progression_moyenne": sum(float(l["inscription"].progression) for l in lignes) / len(lignes) if lignes else 0,
        "termines": sum(1 for l in lignes if l["inscription"].statut == "TERMINEE"),
    }
    return render(request, "formateur/suivi.html", {"lignes": lignes, "stats": stats, "formations": request.user.formations.all(), "formation_choisie": formation_id, "q": q})


@formateur_requis
def suivi_detail(request, pk):
    inscription = get_object_or_404(Inscription.objects.select_related("apprenant", "formation"), pk=pk, formation__formateur=request.user)
    resultats = ResultatQuiz.objects.filter(apprenant=inscription.apprenant, quiz__formation=inscription.formation).select_related("quiz").order_by("-date")
    remises = Remise.objects.filter(apprenant=inscription.apprenant, devoir__module__formation=inscription.formation).select_related("devoir")
    notes = [float(r.note) for r in resultats] + [float(r.note) for r in remises if r.note is not None]
    return render(request, "formateur/suivi_detail.html", {
        "inscription": inscription, "resultats": resultats, "remises": remises,
        "moyenne": sum(notes) / len(notes) if notes else None,
        "nb_devoirs": remises.count(),
    })
