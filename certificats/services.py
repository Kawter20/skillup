"""Règles métier du certificat (vérifiées par l'application)."""
from cours.models import StatutInscription
from evaluations.models import Devoir, Quiz, Remise, ResultatQuiz, StatutEvaluation, TypeQuiz
from messagerie.models import Notification, TypeNotification

from .models import Certificat


def quiz_de_module(formation):
    return Quiz.objects.filter(formation=formation, type_quiz=TypeQuiz.MODULE, statut=StatutEvaluation.PUBLIE)


def examen_final(formation):
    return Quiz.objects.filter(formation=formation, type_quiz=TypeQuiz.EXAMEN_FINAL, statut=StatutEvaluation.PUBLIE).first()


def devoirs_publies(formation):
    return Devoir.objects.filter(module__formation=formation, statut=StatutEvaluation.PUBLIE)


def reussi(apprenant, quiz):
    return ResultatQuiz.objects.filter(apprenant=apprenant, quiz=quiz, reussi=True).exists()


def conditions_manquantes(inscription):
    """Liste (en français) de ce qui reste à faire pour obtenir le certificat."""
    manquantes = []
    a, f = inscription.apprenant, inscription.formation
    if inscription.progression < 100:
        manquantes.append("Terminer toutes les leçons")
    manquantes += [f"Réussir le quiz « {q.titre} »" for q in quiz_de_module(f) if not reussi(a, q)]
    manquantes += [f"Rendre le devoir « {d.titre} »" for d in devoirs_publies(f) if not Remise.objects.filter(devoir=d, apprenant=a).exists()]
    examen = examen_final(f)
    if examen and not reussi(a, examen):
        manquantes.append("Réussir l'examen final")
    return manquantes


def tenter_emission(inscription):
    """Émet le certificat dès que toutes les conditions sont remplies (une seule fois)."""
    if inscription.statut != StatutInscription.EN_COURS or conditions_manquantes(inscription):
        return None
    certificat = Certificat.emettre(inscription)
    Notification.creer(inscription.apprenant, TypeNotification.CERTIFICAT_DISPONIBLE,
                       f"Votre certificat « {inscription.formation.titre} » est disponible")
    return certificat
