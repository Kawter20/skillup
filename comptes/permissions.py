from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.urls import reverse

from .models import Role

ESPACES = {
    Role.APPRENANT: "tableau_bord:apprenant",
    Role.FORMATEUR: "tableau_bord:formateur",
    Role.ADMINISTRATEUR: "tableau_bord:administrateur",
}


def url_espace(utilisateur):
    """Adresse du tableau de bord correspondant au rôle du compte."""
    return reverse(ESPACES[utilisateur.role])


def role_requis(*roles):
    """Réserve une vue à certains rôles : anonyme -> connexion, mauvais rôle -> page 403."""

    def decorateur(vue):
        @wraps(vue)
        @login_required
        def enveloppe(request, *args, **kwargs):
            if request.user.role not in roles:
                raise PermissionDenied
            return vue(request, *args, **kwargs)

        return enveloppe

    return decorateur
