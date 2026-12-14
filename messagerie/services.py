from django.contrib.auth import get_user_model
from django.db.models import Q

from comptes.models import Role, StatutUtilisateur

from .models import Message, Notification, TypeNotification


def destinataires_autorises(utilisateur):
    """Qui peut recevoir un message de cet utilisateur.
    Apprenant : ses formateurs et les administrateurs ; formateur : ses apprenants et les
    administrateurs ; administrateur : tout le monde."""
    Utilisateur = get_user_model()
    actifs = Utilisateur.objects.filter(statut=StatutUtilisateur.ACTIF).exclude(pk=utilisateur.pk)
    if utilisateur.role == Role.ADMINISTRATEUR:
        return actifs.order_by("nom", "prenom")
    if utilisateur.role == Role.APPRENANT:
        condition = Q(role=Role.ADMINISTRATEUR) | Q(role=Role.FORMATEUR, formations__inscriptions__apprenant=utilisateur)
    else:
        condition = Q(role=Role.ADMINISTRATEUR) | Q(role=Role.APPRENANT, inscriptions__formation__formateur=utilisateur)
    return actifs.filter(condition).distinct().order_by("nom", "prenom")


def envoyer(expediteur, destinataire, contenu, sujet=""):
    message = Message.objects.create(expediteur=expediteur, destinataire=destinataire, contenu=contenu, sujet=sujet or None)
    Notification.creer(destinataire, TypeNotification.NOUVEAU_MESSAGE, f"Nouveau message de {expediteur.nom_complet}")
    return message
