from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from comptes.models import Role
from certificats.services import examen_final, tenter_emission
from comptes.permissions import role_requis
from evaluations.services import evaluations_formation

from .models import Inscription, Lecon, StatutInscription, SuiviLecon


def _inscription(request, pk):
    """Une inscription n'est visible que par l'apprenant concerné (sinon 404)."""
    return get_object_or_404(Inscription.objects.select_related("formation", "formation__categorie"), pk=pk, apprenant=request.user)


def _lecons(formation):
    """Leçons de la formation dans l'ordre : module puis leçon."""
    return list(Lecon.objects.filter(module__formation=formation).select_related("module").order_by("module__ordre", "ordre"))


def _faites(inscription):
    return set(inscription.suivis.filter(terminee=True).values_list("lecon_id", flat=True))


@role_requis(Role.APPRENANT)
def mes_formations(request):
    statut = request.GET.get("statut", "")
    inscriptions = request.user.inscriptions.select_related("formation", "formation__categorie")
    if statut in StatutInscription.values:
        inscriptions = inscriptions.filter(statut=statut)
    return render(request, "cours/mes_formations.html", {
        "inscriptions": inscriptions,
        "statut_choisi": statut,
        "statuts": StatutInscription.choices,
    })


@role_requis(Role.APPRENANT)
def suivi(request, pk):
    inscription = _inscription(request, pk)
    faites = _faites(inscription)
    lecons = _lecons(inscription.formation)
    prochaine = next((l for l in lecons if l.id not in faites), None)
    modules = []
    for module in inscription.formation.modules.prefetch_related("lecons"):
        elements = [{"lecon": l, "faite": l.id in faites, "prochaine": prochaine is not None and l.id == prochaine.id} for l in module.lecons.all()]
        modules.append({"module": module, "lecons": elements, "faites": sum(e["faite"] for e in elements)})
    return render(request, "cours/suivi.html", {
        "inscription": inscription, "modules": modules, "prochaine": prochaine,
        "nb_lecons": len(lecons), "nb_faites": len(faites),
        "evaluations": evaluations_formation(inscription),
    })


@role_requis(Role.APPRENANT)
def continuer(request, pk):
    """Ouvre la première leçon non terminée (ou la dernière si tout est terminé)."""
    inscription = _inscription(request, pk)
    lecons = _lecons(inscription.formation)
    if not lecons:
        messages.info(request, "Cette formation n'a pas encore de leçon.")
        return redirect("cours:suivi", pk=pk)
    faites = _faites(inscription)
    cible = next((l for l in lecons if l.id not in faites), lecons[-1])
    return redirect("cours:lecon", pk=pk, lecon_id=cible.id)


@role_requis(Role.APPRENANT)
def lecon(request, pk, lecon_id):
    inscription = _inscription(request, pk)
    if inscription.statut == StatutInscription.ABANDONNEE:
        messages.warning(request, "Vous avez abandonné cette formation. Réinscrivez-vous pour la reprendre.")
        return redirect("cours:suivi", pk=pk)
    lecons = _lecons(inscription.formation)
    courante = get_object_or_404(Lecon, pk=lecon_id, module__formation=inscription.formation)
    index = next(i for i, l in enumerate(lecons) if l.id == courante.id)
    faites = _faites(inscription)
    plan = []
    for module in inscription.formation.modules.prefetch_related("lecons"):
        plan.append({"module": module, "lecons": [{"lecon": l, "faite": l.id in faites, "courante": l.id == courante.id} for l in module.lecons.all()]})
    return render(request, "cours/lecon.html", {
        "inscription": inscription, "lecon": courante, "plan": plan,
        "precedente": lecons[index - 1] if index > 0 else None,
        "suivante": lecons[index + 1] if index + 1 < len(lecons) else None,
        "terminee": courante.id in faites, "numero": index + 1, "total": len(lecons),
    })


@role_requis(Role.APPRENANT)
@require_POST
def terminer_lecon(request, pk, lecon_id):
    inscription = _inscription(request, pk)
    if inscription.statut != StatutInscription.EN_COURS:
        messages.warning(request, "Cette inscription n'est plus en cours.")
        return redirect("cours:suivi", pk=pk)
    lecons = _lecons(inscription.formation)
    courante = get_object_or_404(Lecon, pk=lecon_id, module__formation=inscription.formation)
    SuiviLecon.objects.update_or_create(inscription=inscription, lecon=courante, defaults={"terminee": True, "date": timezone.now()})
    progression = inscription.recalculer_progression()
    index = next(i for i, l in enumerate(lecons) if l.id == courante.id)
    if progression >= 100:
        if tenter_emission(inscription):
            messages.success(request, "Félicitations : votre certificat est disponible !")
        elif examen_final(inscription.formation):
            messages.success(request, "Bravo : toutes les leçons sont terminées. L'examen final est maintenant disponible.")
        else:
            messages.success(request, "Bravo : toutes les leçons sont terminées. Il reste des évaluations à réussir pour obtenir le certificat.")
        return redirect("cours:suivi", pk=pk)
    messages.success(request, f"Leçon terminée. Progression : {progression:.0f} %.")
    if index + 1 < len(lecons):
        return redirect("cours:lecon", pk=pk, lecon_id=lecons[index + 1].id)
    return redirect("cours:suivi", pk=pk)


@role_requis(Role.APPRENANT)
def abandonner(request, pk):
    """GET : fenêtre de confirmation. POST : abandon (la progression est conservée)."""
    inscription = _inscription(request, pk)
    if request.method == "POST":
        try:
            inscription.abandonner()
        except ValueError as erreur:
            messages.error(request, str(erreur))
        else:
            messages.info(request, f"Formation abandonnée : « {inscription.formation.titre} ». Votre progression est conservée.")
        return redirect("cours:mes_formations")
    return render(request, "cours/abandon.html", {"inscription": inscription})


@role_requis(Role.APPRENANT)
@require_POST
def reinscrire(request, pk):
    inscription = _inscription(request, pk)
    try:
        inscription.reinscrire()
    except ValueError as erreur:
        messages.error(request, str(erreur))
    else:
        messages.success(request, "Vous êtes de nouveau inscrit : reprenez là où vous vous étiez arrêté.")
    return redirect("cours:suivi", pk=pk)
