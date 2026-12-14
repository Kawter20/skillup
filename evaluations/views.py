from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from certificats.services import conditions_manquantes, tenter_emission
from comptes.models import Role
from comptes.permissions import role_requis
from cours.models import Inscription, StatutInscription
from messagerie.models import Notification, TypeNotification

from .forms import RemiseForm
from .models import Devoir, Quiz, Remise, ResultatQuiz, StatutEvaluation, TypeQuiz


def _inscription_active(request, formation):
    """Inscription de l'apprenant à cette formation (ni abandonnée) : sinon 404."""
    inscription = Inscription.objects.filter(apprenant=request.user, formation=formation).exclude(statut=StatutInscription.ABANDONNEE).first()
    if inscription is None:
        raise Http404("Vous n'êtes pas inscrit à cette formation.")
    return inscription


# ------------------------------------------------------------------ quiz et examen
@role_requis(Role.APPRENANT)
def passer_quiz(request, quiz_id):
    quiz = get_object_or_404(Quiz.objects.select_related("formation", "module"), pk=quiz_id, statut=StatutEvaluation.PUBLIE)
    inscription = _inscription_active(request, quiz.formation)
    examen = quiz.type_quiz == TypeQuiz.EXAMEN_FINAL
    if examen:
        precedent = ResultatQuiz.objects.filter(apprenant=request.user, quiz=quiz).order_by("-date").first()
        if precedent is not None:
            messages.info(request, "L'examen final ne peut être passé qu'une seule fois.")
            return redirect("evaluations:resultat_quiz", pk=precedent.pk)
        if inscription.progression < 100:
            messages.warning(request, "L'examen final est disponible quand toutes les leçons sont terminées.")
            return redirect("cours:suivi", pk=inscription.pk)
    questions = list(quiz.questions.prefetch_related("reponses"))
    if request.method == "POST":
        choix = {}
        for question in questions:
            valeur = request.POST.get(f"q{question.id}")
            if valeur and valeur.isdigit():
                choix[question.id] = int(valeur)
        note = quiz.corriger(choix)
        resultat = ResultatQuiz.objects.create(apprenant=request.user, quiz=quiz, note=note, reussi=note >= quiz.note_minimale)
        request.session[f"choix_{resultat.pk}"] = {str(k): v for k, v in choix.items()}
        tenter_emission(inscription)
        return redirect("evaluations:resultat_quiz", pk=resultat.pk)
    return render(request, "evaluations/quiz.html", {"quiz": quiz, "questions": questions, "inscription": inscription, "examen": examen})


@role_requis(Role.APPRENANT)
def resultat_quiz(request, pk):
    resultat = get_object_or_404(ResultatQuiz.objects.select_related("quiz", "quiz__formation"), pk=pk, apprenant=request.user)
    choix = request.session.get(f"choix_{resultat.pk}", {})
    correction = []
    for question in resultat.quiz.questions.prefetch_related("reponses"):
        reponses = list(question.reponses.all())
        choisie = next((r for r in reponses if str(question.id) in choix and r.id == choix[str(question.id)]), None)
        bonne = next((r for r in reponses if r.est_correcte), None)
        correction.append({"question": question, "choisie": choisie, "bonne": bonne, "juste": choisie is not None and choisie.est_correcte})
    inscription = Inscription.objects.filter(apprenant=request.user, formation=resultat.quiz.formation).first()
    return render(request, "evaluations/resultat_quiz.html", {
        "resultat": resultat, "correction": correction, "inscription": inscription,
        "examen": resultat.quiz.type_quiz == TypeQuiz.EXAMEN_FINAL,
        "manquantes": conditions_manquantes(inscription) if inscription and inscription.statut == StatutInscription.EN_COURS else [],
        "certificat": getattr(inscription, "certificat", None) if inscription else None,
    })


# ------------------------------------------------------------------ devoirs
def _devoirs_de(utilisateur):
    formations = Inscription.objects.filter(apprenant=utilisateur).exclude(statut=StatutInscription.ABANDONNEE).values_list("formation_id", flat=True)
    return Devoir.objects.filter(module__formation_id__in=formations, statut=StatutEvaluation.PUBLIE).select_related("module", "module__formation").order_by("date_limite")


@role_requis(Role.APPRENANT)
def devoirs(request):
    remises = {r.devoir_id: r for r in Remise.objects.filter(apprenant=request.user)}
    lignes = [{"devoir": d, "remise": remises.get(d.id)} for d in _devoirs_de(request.user)]
    return render(request, "evaluations/devoirs.html", {"lignes": lignes})


@role_requis(Role.APPRENANT)
def devoir_detail(request, pk):
    devoir = get_object_or_404(_devoirs_de(request.user), pk=pk)
    remise = Remise.objects.filter(devoir=devoir, apprenant=request.user).first()
    modifiable = remise is None or remise.note is None
    form = None
    if modifiable:
        form = RemiseForm(request.POST or None, request.FILES or None, devoir=devoir)
        if request.method == "POST" and form.is_valid():
            nouvelle = remise or Remise(devoir=devoir, apprenant=request.user)
            nouvelle.fichier = form.cleaned_data["fichier"]
            nouvelle.date_remise = timezone.now()
            nouvelle.save()
            Notification.creer(devoir.module.formation.formateur, TypeNotification.DEVOIR_RENDU, f"{request.user.nom_complet} a rendu « {devoir.titre} »")
            inscription = Inscription.objects.filter(apprenant=request.user, formation=devoir.module.formation).first()
            if inscription:
                tenter_emission(inscription)
            messages.success(request, "Devoir déposé.")
            return redirect("evaluations:devoir_detail", pk=devoir.pk)
    return render(request, "evaluations/devoir_detail.html", {"devoir": devoir, "remise": remise, "form": form, "modifiable": modifiable})


@role_requis(Role.APPRENANT, Role.FORMATEUR, Role.ADMINISTRATEUR)
def telecharger_remise(request, pk):
    """Téléchargement protégé : l'apprenant concerné, le formateur de la formation ou un administrateur."""
    remise = get_object_or_404(Remise.objects.select_related("devoir__module__formation"), pk=pk)
    utilisateur = request.user
    autorise = (utilisateur.role == Role.ADMINISTRATEUR or remise.apprenant_id == utilisateur.id
                or remise.devoir.module.formation.formateur_id == utilisateur.id)
    if not autorise:
        raise PermissionDenied
    try:
        return FileResponse(remise.fichier.open("rb"), as_attachment=True, filename=remise.fichier.name.split("/")[-1])
    except (FileNotFoundError, ValueError):
        raise Http404("Fichier introuvable.")


@role_requis(Role.APPRENANT, Role.FORMATEUR, Role.ADMINISTRATEUR)
def telecharger_sujet(request, pk):
    """Sujet PDF d'un devoir : formateur de la formation, administrateur, ou apprenant inscrit (devoir publié)."""
    devoir = get_object_or_404(Devoir.objects.select_related("module__formation"), pk=pk)
    utilisateur = request.user
    if utilisateur.role == Role.APPRENANT:
        if not _devoirs_de(utilisateur).filter(pk=pk).exists():
            raise Http404
    elif utilisateur.role == Role.FORMATEUR and devoir.module.formation.formateur_id != utilisateur.id:
        raise PermissionDenied
    if not devoir.fichier_sujet:
        raise Http404("Ce devoir n'a pas de sujet en PDF.")
    try:
        return FileResponse(devoir.fichier_sujet.open("rb"), content_type="application/pdf", filename=f"sujet-{devoir.pk}.pdf")
    except (FileNotFoundError, ValueError):
        raise Http404("Fichier introuvable.")


# ------------------------------------------------------------------ résultats
@role_requis(Role.APPRENANT)
def resultats(request):
    resultats_quiz = ResultatQuiz.objects.filter(apprenant=request.user).select_related("quiz", "quiz__formation").order_by("-date")
    remises = Remise.objects.filter(apprenant=request.user).select_related("devoir", "devoir__module__formation").order_by("-date_remise")
    notes = [float(r.note) for r in resultats_quiz] + [float(r.note) for r in remises if r.note is not None]
    moyenne = sum(notes) / len(notes) if notes else None
    return render(request, "evaluations/resultats.html", {
        "resultats_quiz": resultats_quiz, "remises": remises, "moyenne": moyenne,
        "nb_reussis": resultats_quiz.filter(reussi=True).count(), "nb_notes": sum(1 for r in remises if r.note is not None),
    })
